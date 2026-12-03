#!/usr/bin/env python3
"""Recompile an AI Director project into the user's SoulInk natural timeline format."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from apply_layout_bindings_v2_26 import render_catalog
from cast_coverage import validate_cast_coverage
from humanoid_prompt_quality import (
    CATEGORY_PREFIX, STATION_FRAMING, VISUAL_TEXT_TOKEN, audit_position_lock,
    audit_shot, episode_scope, rewrite_visual_text, with_opening, without_literal_text,
)
from qa_cinematic_decision_contract_v2_21_1 import evaluate_project as evaluate_cinematic_decisions
from shot_timing import (
    MAXIMUM_SEGMENT_SECONDS,
    MINIMUM_SEGMENT_SECONDS,
    SHOT_SECONDS,
    decimal_json,
    format_seconds,
    project_segment_cap,
)


CARD_HEADER = re.compile(r"^# 第(\d+)集｜场(\d+-\d+)｜片段([^\n]+)$", re.MULTILINE)
DIRECT_MARKER = "【Seedance直接执行区｜整段复制】"
SHOT_BLOCK = re.compile(
    rf"(?ms)^时长：({SHOT_SECONDS})秒\s*\n^镜头(\d+)：(.*?)(?=^时长：{SHOT_SECONDS}秒\s*$|\Z)"
)
TAG = re.compile(r"@\[([^\[\]\r\n]+?)(SC|CH|PR|SE)\]")
LOCATOR = re.compile(r"\A\s*\d+-\d+[A-Z]+\s*\n")
SPOKEN_UNIT = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
TIME_RANGE = re.compile(rf"^({SHOT_SECONDS})-({SHOT_SECONDS})秒：$")
POST_ADDED_SUBTITLE = re.compile(r"\s*(?:【字幕：[^】]*】|\[字幕：[^\]]*\])\s*")
GENERIC_VFX_BOILERPLATE = "特效按源点→路径→接触→结果；交互光不遮脸。"
GENERIC_ACTION_CAMERA = "摄影机在行动轴同侧起幅，沿唯一动作方向跟拍，视线和呼吸随源事件变化，结果落定后落幅。"
GENERIC_SINGLE_ACTION_CAMERA = "摄影机在行动轴同侧起幅，视线和呼吸随源事件变化，结果后落幅。"
GENERIC_HANDOFF_CAMERA = "摄影机在行动轴同侧起幅，交接双方手部保持在动作通道内，沿唯一动作方向跟拍，结果后落幅。"
VISIBLE_PERFORMANCE_CHAIN = re.compile(r"\s*本卡表演状态链：.*\Z", re.DOTALL)
NON_DIALOGUE_INCOMPLETE_SUFFIXES = (
    "屏幕中浮现出",
    "面板中浮现出",
    "画面中浮现出",
)
ACTION_VERBS = (
    "走", "跑", "冲", "转身", "起身", "坐下", "站起", "抬手", "伸手", "递", "接",
    "拔", "挥", "砍", "刺", "射", "摔", "抱", "推", "拉", "跪", "下马", "上马",
    "开门", "关门", "拿出", "放下", "倒下", "坠", "落", "追", "挡", "看向", "回头",
)
COMPLEX_ACTION = ("打斗", "围攻", "爆炸", "坠崖", "骑马", "驾车", "摩托", "无人机", "电流", "烟雾弹")
GENERIC_LIGHTING = (
    "场景主光必须来自日光、窗光、烛火、月光或画内现代灯具，侧光与窄侧逆光塑造人物边界，"
    "现代器物只产生符合其功率的局部交互光。"
)
LIGHT_EVIDENCE_TERMS = (
    "落地窗", "水晶灯", "窗", "灯笼", "烛火", "蜡烛", "油灯", "篝火", "火把",
    "月光", "月色", "日光", "阳光", "霞光", "水汽", "烟雾", "薄雾",
)


def sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))


def chinese_number(value: int) -> str:
    digits = "零一二三四五六七八九"
    if value < 10:
        return digits[value]
    if value < 20:
        return "十" + (digits[value % 10] if value % 10 else "")
    if value < 100:
        return digits[value // 10] + "十" + (digits[value % 10] if value % 10 else "")
    raise ValueError(f"暂不支持集号：{value}")


def escape_name(value: str) -> str:
    return value.replace("\\", "\\\\").replace("、", "\\、")


def render_names(values: list[str]) -> str:
    return "、".join(escape_name(value) for value in values) if values else "无"


def visible_prefix(value: str) -> str:
    """Remove upstream planning prose from the user-visible prefix only."""
    return VISIBLE_PERFORMANCE_CHAIN.sub("", str(value or "")).rstrip()


def scene_display_alias(scene: dict) -> str:
    """Return the natural visible scene name while preserving the full SC handle."""
    explicit = str(
        scene.get("scene_display_name")
        or scene.get("location_display_name")
        or scene.get("display_name")
        or ""
    ).strip()
    if explicit:
        return explicit
    location = str(scene.get("location") or "待确认").strip().removeprefix("场景-")
    return location.removesuffix("状态") or location


def character_alias_map(scene: dict) -> dict[str, str]:
    """Map full character-state asset keys to source-grounded character names."""
    aliases: dict[str, str] = {}
    for item in scene.get("participant_registry", []):
        asset = str(item.get("asset_key") or "").strip()
        character = str(item.get("character_id") or "").strip()
        if asset and character:
            aliases.setdefault(asset, character)
    for character, asset in zip(scene.get("cast", []), scene.get("cast_assets", [])):
        character = str(character).strip()
        asset = str(asset).strip()
        if asset and character:
            aliases.setdefault(asset, character)
    for source_key in ("state_asset_map", "state_asset_map_all", "_asset_map"):
        for character, asset in (scene.get(source_key) or {}).items():
            character = str(character).strip()
            asset = str(asset).strip()
            if asset and character:
                aliases.setdefault(asset, character)
    return aliases


def state_qualified_alias(character: str, asset: str) -> str:
    """Disambiguate two states of one character without exposing the raw asset key."""
    qualifier = asset.removeprefix("角色-")
    if qualifier.startswith(character):
        qualifier = qualifier[len(character):]
    qualifier = qualifier.removesuffix("状态").strip(" _-—（）()") or "状态"
    return f"{character}（{qualifier}）"


def fragment_character_aliases(fragment: dict, scene: dict) -> dict[str, str]:
    """Resolve stable visible aliases for every CH handle used by one fragment."""
    people = fragment_binding_people(fragment)
    source_aliases = character_alias_map(scene)
    resolved = {asset: source_aliases.get(asset, asset.removeprefix("角色-")) for asset in people}
    by_alias: dict[str, list[str]] = defaultdict(list)
    for asset, alias in resolved.items():
        by_alias[alias].append(asset)
    for alias, assets in by_alias.items():
        if len(assets) > 1:
            for asset in assets:
                resolved[asset] = state_qualified_alias(alias, asset)
    return resolved


def render_visible_asset_mentions(text: str, aliases: dict[str, str]) -> str:
    """Change only text immediately before a matching CH tag; never edit tag internals."""
    result = str(text or "")
    for asset, alias in sorted(aliases.items(), key=lambda item: len(item[0]), reverse=True):
        result = rewrite_visual_text(
            result, lambda part: part.replace(f"{asset}@[{asset}CH]", f"{alias}@[{asset}CH]"),
            preserve_tags=False,
        )
    return result


def replace_outside_asset_tags(text: str, source: str, replacement: str) -> str:
    """Replace visible prose without changing literal text or asset handles."""
    if not source or source == replacement:
        return str(text or "")
    return rewrite_visual_text(str(text or ""), lambda part: part.replace(source, replacement))


def render_visible_scene_mentions(text: str, scene: dict) -> str:
    """Use the natural scene name in visible prose and keep the full SC handle intact."""
    location = str(scene.get("location") or "待确认")
    return replace_outside_asset_tags(text, location, scene_display_alias(scene))


def render_visible_prefix(prefix: str, scene: dict) -> str:
    """Hide planning prose and use the natural scene name in the lighting label."""
    result = visible_prefix(prefix)
    location = str(scene.get("location") or "待确认")
    alias = scene_display_alias(scene)
    return with_opening(result.replace(f"本场灯光锁定（{location}）", f"本场灯光锁定（{alias}）"))


def fragment_binding_people(fragment: dict) -> list[str]:
    """Return CH handles actually used by this fragment, in first-use order."""
    texts = [str(fragment.get("station") or "")]
    texts.extend(str(item.get("prompt") or "") for item in fragment.get("timeline", []))
    people: list[str] = []
    for text in texts:
        for name, suffix in TAG.findall(without_literal_text(text)):
            if suffix == "CH" and name not in people:
                people.append(name)
    return people


def render_fragment_binding_lines(fragment: dict, scene: dict) -> list[str]:
    """Render sentence-style CH/SC bindings after the fragment body label."""
    aliases = fragment_character_aliases(fragment, scene)
    lines = [f"{aliases[name]}是@[{name}CH]。\n" for name in fragment_binding_people(fragment)]
    location = str(scene.get("location") or "待确认")
    lines.append(f"{scene_display_alias(scene)}是@[{location}SC]。\n")
    return lines


def locked_card_location(scene: dict, direct: str) -> str:
    """Read the card's fixed-anchor or visible scene handles before falling back to the source scene."""
    names = unique([name.removeprefix("场景-")
                    for name, suffix in TAG.findall(without_literal_text(direct)) if suffix == "SC"])
    if len(names) > 1:
        raise ValueError(f"{scene['id']} 同一正式卡出现多个SC {names}，请核对卡内实际场景")
    return names[0] if names else str(scene.get("location") or "")


def fragment_scene(scene: dict, fragment: dict) -> dict:
    """Use the fragment's approved SC without changing its source scene ID."""
    locations = fragment.get("assets", {}).get("scenes")
    if locations is None:
        return scene  # Legacy single-location compiled record.
    if not isinstance(locations, list) or len(locations) != 1 or not isinstance(locations[0], str) or not locations[0].strip():
        raise ValueError(f"{scene['id']} 每个片段必须有一个已确认的场景SC")
    context = scene
    if locations[0] != scene.get("location"):
        # Names, set geometry and lighting of the source scene do not describe its cutaway.
        context = {k: v for k, v in scene.items() if k not in (
            "scene_display_name", "location_display_name", "display_name",
            "topology", "foreground", "background", "lighting_profile", "_lighting_profile", "atom_uids",
        )}
        context["location"] = locations[0]
    return {**context, **{k: fragment[k] for k in ("period", "interior", "atom_uids") if k in fragment}}


def project_display_title(project: Path, project_config: dict) -> str:
    """Return a clean screenplay title instead of a technical project slug."""
    raw = str(
        project_config.get("script_title")
        or project_config.get("title")
        or project_config.get("project")
        or project.name
    ).strip()
    raw = re.sub(r"[_｜|]?第\d+(?:-\d+)?集.*$", "", raw)
    raw = re.sub(
        r"[_｜|]?(?:9比16|16比9|9:16|16:9|Seedance\s*2(?:\.5)?|仿真人|真人|3D|V\d+(?:\.\d+)+).*$",
        "",
        raw,
        flags=re.IGNORECASE,
    )
    return raw.strip(" _｜|-") or "未命名剧本"


def render_storyboard_document(compiled_scenes: list[dict], title: str, *, humanoid: bool = False) -> tuple[str, int, int]:
    """Render the standardized-script shell without changing compiled content."""
    del title  # Kept in the public signature for compatibility with existing callers.
    parts = ["**【标准化剧本】**\n"]
    previous_episode: int | None = None
    fragment_count = 0
    timeline_count = 0
    for compiled in compiled_scenes:
        scene = compiled["scene"]
        contexts = [fragment_scene(scene, fragment) for fragment in compiled["fragments"]]
        locations = unique([str(context.get("location") or "待确认") for context in contexts])
        if len(locations) > 1:
            locations = ["场景-" + name.removeprefix("场景-") for name in locations]
        episode = int(scene["episode"])
        if episode != previous_episode:
            parts.append(f"第{episode}集\n")
            previous_episode = episode
        parts.extend([
            f"{scene['id']}\n",
            f"场景：{render_names(locations)}\n",
            f"人物：{render_names(list(compiled.get('people') or []))}\n",
            f"道具：{render_names(unique(list(scene.get('props') or [])))}\n",
        ])
        for fragment_index, (fragment, context) in enumerate(zip(compiled["fragments"], contexts), 1):
            period = str(context.get("period") or "待确认")
            interior = str(context.get("interior") or "待确认")
            aliases = fragment_character_aliases(fragment, context)
            parts.extend([
                f"片段{fragment_index}\n",
                f"时长：{fragment['duration']}秒\n",
                f"{period} {interior}\n",
                "片段正文：\n",
            ])
            parts.extend(render_fragment_binding_lines(fragment, context))
            parts.append(f"前缀：{render_visible_prefix(fragment['prefix'], context)}\n")
            station = render_visible_asset_mentions(fragment["station"], aliases)
            parts.append(f"站位锁定：{render_visible_scene_mentions(station, context)}\n")
            for shot_number, item in enumerate(fragment["timeline"], 1):
                prompt = render_visible_asset_mentions(item["prompt"], aliases)
                parts.extend([
                    f"{format_seconds(item['start'])}-{format_seconds(item['end'])}秒：\n",
                    f"镜头{shot_number}：{render_visible_scene_mentions(prompt, context)}\n",
                ])
                timeline_count += 1
            fragment_count += 1
    if humanoid:
        def clean_tag(match: re.Match) -> str:
            if match["name"] is None:
                return match[0]
            return "@[" + CATEGORY_PREFIX.sub("", match["name"]) + match["kind"] + "]"
        parts = [render_catalog(line, []) if line.startswith(("场景：", "人物：", "道具："))
                 else VISUAL_TEXT_TOKEN.sub(clean_tag, line) for line in parts]
    return "".join(parts).rstrip() + "\n", fragment_count, timeline_count


def asset_prompt_output_path(output: Path) -> Path:
    return output.with_name(f"{output.stem}_人物场景道具资产生成提示词.md")


def asset_episode_index_output_path(output: Path) -> Path:
    return output.with_name(f"{output.stem}_人物场景道具集数索引.md")


def clean_asset_evidence(text: str) -> str:
    """Keep source visual facts while dropping subtitles and formatting noise."""
    text = POST_ADDED_SUBTITLE.sub("", str(text or ""))
    text = re.sub(r"【(?:字幕|画面快闪)[^】]*】", "", text)
    text = re.sub(r"^[▲△]+", "", text.strip())
    return re.sub(r"\s+", "", text).strip("，。；：")


def evidence_excerpt(values: list[str], keywords: list[str], limit: int = 220) -> str:
    scored: list[tuple[int, int, str]] = []
    for order, raw in enumerate(values):
        text = clean_asset_evidence(raw)
        if not text:
            continue
        score = sum(3 for keyword in keywords if keyword and keyword in text)
        score += sum(
            1 for term in ("身着", "穿着", "一袭", "发髻", "长裙", "长袍", "劲装", "铠甲", "蒙面", "手持", "握", "坐落", "门窗", "山林", "水汽")
            if term in text
        )
        scored.append((-score, order, text))
    selected: list[str] = []
    size = 0
    for _score, _order, text in sorted(scored):
        if text in selected:
            continue
        allowance = limit - size
        if allowance <= 0:
            break
        clipped = text[:allowance]
        selected.append(clipped)
        size += len(clipped)
        if len(selected) >= 2:
            break
    return "；".join(selected) if selected else "剧本未明示更多外观细节，以资产名称和首次出场连续状态为准"


def asset_style_prefix(visual_bible: dict, project_config: dict, category: str) -> str:
    """Prefer approved asset wording; conservative v21 fallback has no project identities."""
    prefixes = visual_bible.get("asset_style_prefixes") or {}
    if isinstance(prefixes, dict) and str(prefixes.get(category) or "").strip():
        return str(prefixes[category])
    mode = " ".join(str(value or "") for value in (
        visual_bible.get("mode"), visual_bible.get("style"),
        project_config.get("visual_style"), project_config.get("genre")
    )).lower()
    if "3d" in mode or "cg" in mode or "animation" in mode:
        if "bjd" in mode or "厚涂" in mode:
            base = "3D漫剧写实厚涂风"
            if category == "人物":
                base += "，BJD人偶式立体塑形"
            return base + "，沿已定设计保留三维体积、连续明暗与材质色层"
        return "3D风格，CG渲染，沿已定设计保留模型比例、清楚三维体积与统一材质响应"
    if "live" in mode or "真人" in mode or "实拍" in mode:
        if category == "人物":
            return "真人实拍电影质感，真实人物比例，自然肤色与适度皮肤纹理，真实发丝和织物细节，可信的材质层次"
        return "真人实拍电影质感，可信的空间尺度与自然光影，真实材质层次"
    return "沿已定媒介与本剧画风，保持主体结构、比例、固有色及材质层次"


def director_character_rows(state: Path, cast: dict, config: dict) -> list[dict]:
    """Resolve Stage 03 design and use the same dispatch checks as the receiving computer."""
    if not any(person.get("refs") for person in cast["identities"]):
        return []
    skills = Path(__file__).resolve().parents[5]
    sys.path.insert(0, str(skills / "humanoid-one-click" / "scripts"))
    sys.path.insert(0, str(skills / "gpt-image25-asset-workflow" / "scripts"))
    try:
        from character_design import resolve_character_designs
        from check_base_image_prompts import check_batch
    except ModuleNotFoundError as exc:
        if exc.name not in {"character_design", "check_base_image_prompts"}:
            raise
        raise ValueError("当前导演缺同版人物文字校验器。请就地补全同一 Release 的三个 Skill，再继续文字编译。") from exc
    finally:
        del sys.path[:2]
    registry_path = state / "asset_context.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8-sig")) if registry_path.is_file() else None
    batch_path = state / "base_image_prompt_batch.json"
    if batch_path.is_file():
        batch = json.loads(batch_path.read_text(encoding="utf-8-sig"))
        if not isinstance(batch, list) or not all(isinstance(row, dict) for row in batch):
            raise ValueError("生图队列必须是资产行列表，请复核 03 的实际送模批次")
        rows = [row for row in batch if str(row.get("reference", "")).endswith("CH")]
    elif registry is not None:
        rows = [{**row, "reference": row["reference_tag"]} for row in registry["assets"]
                if str(row.get("reference_tag", "")).endswith("CH")]
    else:
        raise ValueError("缺少 03 的人物造型登记或送模批次，请补当前状态的人物卡")
    if registry is not None:
        authored = {row["reference_tag"]: row for row in registry["assets"] if "reference_tag" in row}
        for row in rows:
            original = authored.get(row["reference"])
            if not original or (original.get("prompt") and original["prompt"] != row.get("prompt")):
                raise ValueError(f"{row['reference']} 的 03 登记与待送模提示词不符，请同步实际审核文本")
            for key in ("asset_kind", "board_layout", "state_reason"):
                if key in original:
                    row.setdefault(key, original[key])
    references = [row["reference"] for row in rows]
    if len(set(references)) != len(references):
        raise ValueError("同一 CH 在本次送模队列出现多次，请分别核对状态和提示词")
    rows = resolve_character_designs(rows, registry=registry, cast=cast)
    check = check_batch(rows, aesthetic_profile=config.get("image_aesthetic_profile", "project"))
    if check["status"] != "PASS":
        raise ValueError("03 人物送模提示词待返修：" + json.dumps(check["issues"][:8], ensure_ascii=False))
    return rows


def build_asset_generation_prompts(
    compiled_scenes: list[dict],
    atoms_by_uid: dict[str, dict],
    visual_bible: dict,
    project_config: dict,
    director_characters: dict[str, str] | None = None,
) -> dict[str, dict[str, str]]:
    """Create one evidence-led generation prompt for every authoritative asset."""
    prompts: dict[str, dict[str, str]] = {"人物": {}, "场景": {}, "道具": {}}
    character_style = asset_style_prefix(visual_bible, project_config, "人物")
    scene_style = asset_style_prefix(visual_bible, project_config, "场景")
    prop_style = asset_style_prefix(visual_bible, project_config, "道具")
    character_scenes: dict[str, list[tuple[dict, str]]] = defaultdict(list)
    scene_rows: dict[str, list[dict]] = defaultdict(list)
    prop_scenes: dict[str, list[dict]] = defaultdict(list)
    for compiled in compiled_scenes:
        scene = compiled["scene"]
        for fragment in compiled.get("fragments") or [{}]:
            context = fragment_scene(scene, fragment)
            scene_rows[str(context.get("location") or "")].append(context)
        for base, asset in zip(scene.get("cast", []), scene.get("cast_assets", [])):
            character_scenes[str(asset)].append((scene, str(base)))
        for asset in compiled.get("people", []):
            if asset not in character_scenes:
                character_scenes[str(asset)].append((scene, str(asset).removesuffix("默认状态")))
        for prop in scene.get("props", []):
            prop_scenes[str(prop)].append(scene)

    def scene_action_texts(scene: dict) -> list[str]:
        return [
            str(atoms_by_uid.get(uid, {}).get("text") or "")
            for uid in scene.get("atom_uids", [])
            if str(atoms_by_uid.get(uid, {}).get("kind") or "") == "action"
        ]

    for asset, rows in character_scenes.items():
        if director_characters is not None:
            ref = asset.removeprefix("角色-") + "CH"
            if ref not in director_characters:
                raise ValueError(f"{ref} 缺少导演已审人物设计，请核对状态和实际送模队列")
            prompts["人物"][asset] = director_characters[ref]
            continue
        bases = unique([base for _scene, base in rows])
        all_texts = [text for scene, _base in rows for text in scene_action_texts(scene)]
        texts = [text for text in all_texts if any(base and base in text for base in bases)] or all_texts
        evidence = evidence_excerpt(texts, bases + [asset])
        group_asset = bool(re.search(r"群像|众|们$|军队$|百官$|士兵队列", asset))
        nonhuman_asset = any(term in asset for term in ("机器人", "无人机", "系统提示音"))
        if group_asset:
            capture = (
                "群像全身设定图，3至8名具有统一身份但面貌、年龄和细部服饰可区分的成员自然站列，"
                "每人头脚完整，队形不遮挡，不复制同一张脸；服装、装备和阶层关系清晰。"
            )
            exclusion = "禁止单人替代群像、人物相互穿插、肢体畸形或服装状态串用。"
        elif nonhuman_asset:
            capture = (
                "单一非人主体完整设定图，正面三分之四角度，结构、尺度、外壳材质、功能部件与使用痕迹清楚；"
                "不得生成真人脸、人体服装或无关角色。"
            )
            exclusion = "禁止结构畸变、悬浮、部件增生和状态混用。"
        else:
            capture = (
                "单人全身设定图，正面自然站姿，头脚完整，五官、脸型、发型、年龄感、服装层次、伤势与随身持物清晰可辨；"
                "沿用同名人物既定身份与脸部，不把动作过程或其他角色画进资产图。"
            )
            exclusion = "禁止多人、截肢、肢体畸形和服装状态串用。"
        prompts["人物"][asset] = (
            f"{character_style}。人物资产：{asset}。剧情造型依据：{evidence}。{capture}"
            f"中性灰无缝背景，均匀柔光，清晰轮廓，禁止文字、字幕、标识、水印和拼图；{exclusion}"
        )

    for asset, rows in scene_rows.items():
        row = rows[0]
        texts = [text for scene in rows for text in scene_action_texts(scene)]
        evidence = evidence_excerpt(texts, [asset, str(row.get("location") or "")])
        lighting = str((row.get("_lighting_profile") or {}).get("prompt") or "")
        topology = str(row.get("topology") or "").strip()
        foreground = str(row.get("foreground") or "").strip()
        background = str(row.get("background") or "").strip()
        spatial = "；".join(filter(None, (
            f"空间结构：{topology}" if topology else "",
            f"前景：{foreground}" if foreground else "",
            f"背景：{background}" if background else "",
        ))) or "空间关系按剧本首次建立的真实拍摄空间保持稳定"
        prompts["场景"][asset] = (
            f"{scene_style}。场景资产：{asset}，{row.get('period', '')}{row.get('interior', '')}。"
            f"剧情空间依据：{evidence}。{spatial}。{lighting}"
            "场景建立镜头，空间通道、出入口、主要承托面和可见地标完整，纵深清楚；空景，不出现人物或叙事动作，"
            "禁止文字、字幕、标识、水印、拼图、无来源强光和与时代不符的随机物件。"
        )

    for asset, rows in prop_scenes.items():
        base = re.sub(r"(?:默认|完整|驻立|垂钓|出鞘|收鞘|打开|关闭|点燃|熄灭|持握|使用中)?状态$", "", asset)
        texts = [text for scene in rows for text in scene_action_texts(scene)]
        evidence = evidence_excerpt(texts, [asset, base])
        prompts["道具"][asset] = (
            f"{prop_style}。道具资产：{asset}。剧情状态依据：{evidence}。"
            "单一主体完整展示，结构、材质、年代、磨损程度、开合或持用状态与资产名称一致，关键接触部位清楚；"
            "中性无缝背景，柔和棚拍光，不出现人物、手部或额外道具，禁止文字、字幕、标识、水印、拼图、悬浮和状态混用。"
        )
    return prompts


def render_asset_prompt_document(prompts: dict[str, dict[str, str]]) -> str:
    lines = [
        "# 人物、场景、道具资产生成提示词",
        "",
        "以下提示词按最终主分镜的权威资产名称去重生成；外观与状态依据剧本真源、场景空间及灯光设计，不以片段重复抄录。",
        "",
    ]
    for category in ("人物", "场景", "道具"):
        lines.extend([f"## {category}", ""])
        entries = prompts[category]
        if not entries:
            lines.extend(["无", ""])
            continue
        for name, prompt in entries.items():
            lines.extend([f"### {escape_name(name)}", f"提示词：{prompt}", ""])
    return "\n".join(lines).rstrip() + "\n"


def build_asset_episode_index(compiled_scenes: list[dict]) -> dict[str, dict[str, list[int]]]:
    index: dict[str, dict[str, list[int]]] = {
        "人物": {},
        "场景": {},
        "道具": {},
    }
    key_map = {"人物": "characters", "场景": "scenes", "道具": "props"}
    for compiled in compiled_scenes:
        episode = int(compiled["scene"]["episode"])
        for fragment in compiled["fragments"]:
            assets = fragment["assets"]
            for category, asset_key in key_map.items():
                for name in assets[asset_key]:
                    episodes = index[category].setdefault(name, [])
                    if episode not in episodes:
                        episodes.append(episode)
    return index


def render_asset_episode_index_document(index: dict[str, dict[str, list[int]]]) -> str:
    lines = [
        "# 人物、场景、道具出现集数索引",
        "",
        "统计口径：同一资产在同一集出现多次只计1集；“共N集”是去重后的集数，不是出场次数。",
        "",
    ]
    for category in ("人物", "场景", "道具"):
        lines.extend([f"## {category}", ""])
        entries = index[category]
        if not entries:
            lines.extend(["无", ""])
            continue
        for name, episodes in entries.items():
            episode_text = "、".join(f"第{episode}集" for episode in episodes)
            lines.extend([
                f"### {escape_name(name)}",
                f"出现集数：{episode_text}",
                f"共出现：{len(episodes)}集",
                "",
            ])
    return "\n".join(lines).rstrip() + "\n"


def read_prompt_blocks(text: str) -> dict[str, dict]:
    matches = list(CARD_HEADER.finditer(text))
    result: dict[str, dict] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        section = text[match.end():end]
        marker = section.find(DIRECT_MARKER)
        if marker < 0:
            raise ValueError(f"{match[3]} 缺少直接执行区")
        direct = section[marker + len(DIRECT_MARKER):].strip("\n")
        result[match[3]] = {
            "episode": int(match[1]),
            "scene_id": match[2],
            "card_id": match[3],
            "direct": direct,
            "audit": section[:marker],
        }
    return result


def field(direct: str, name: str) -> str:
    match = re.search(rf"(?m)^{re.escape(name)}：(.*)$", direct)
    return match.group(1).strip() if match else ""


def locked_station(direct: str) -> str:
    """Use the approved card's opening blocking before any shot takes place."""
    opening = SHOT_BLOCK.split(direct, maxsplit=1)[0]
    rows = re.findall(r"(?m)^站位锁定[：:]([^\r\n]*)", opening)
    if len(rows) != 1 or audit_position_lock("站位锁定：" + rows[0]):
        raise ValueError("正式卡缺少唯一可用的文字站位，返回09/14补齐本卡实写锚点")
    return rows[0].strip()


def replace_state_handles(text: str, scene: dict) -> str:
    mapping = scene.get("_asset_map") or dict(zip(scene.get("cast", []), scene.get("cast_assets", [])))
    result = re.sub(r"(【字幕：[^】]*?)@\[[^\]]+\](】)", r"\1\2", text)
    result = result.replace("系统提示音@[系统提示音CH]", "系统提示音@[系统SE]")
    for base, state in sorted(mapping.items(), key=lambda item: len(item[0]), reverse=True):
        result = result.replace(f"{base}@[{base}CH]", f"{state}@[{state}CH]")
    return result


def conditional_prefix(prefix: str, episode_has_system: bool) -> str:
    if episode_has_system:
        result = prefix.replace("系统@[系统SE]", "系统提示音@[系统SE]")
        replacement = "只保留原文明示的系统界面；禁止生成字幕、标题、角标或解释文字，禁止新增旁白或配乐。"
        result = re.sub(r"只保留原文明示的字幕.*?解释文字。", replacement, result)
        return result
    result = prefix.replace("、系统@[系统SE]声", "").replace("、系统提示音@[系统SE]声", "")
    result = result.replace("与系统@[系统SE]界面", "").replace("与系统提示音@[系统SE]界面", "")
    result = result.replace("系统@[系统SE]声、", "").replace("系统提示音@[系统SE]声、", "")
    result = re.sub(
        r"只保留原文明示的字幕.*?解释文字。",
        "禁止生成字幕、标题、角标或解释文字，禁止新增旁白或配乐。",
        result,
    )
    if "系统" in result:
        raise ValueError("无系统集的前缀仍含系统字样")
    return result


def scene_lighting_profile(scene: dict, source_evidence: str = "") -> dict:
    """Copy only supplied upstream scene lighting; never infer it from a location."""
    supplied = scene.get("_lighting_profile") or scene.get("lighting_profile") or {}
    if not isinstance(supplied, dict):
        raise ValueError("上游场景照明记录格式无效；返回04/12")
    return {
        **supplied,
        "location": str(scene.get("location") or ""),
        "period": str(scene.get("period") or ""),
        "interior": str(scene.get("interior") or ""),
        "family": str(supplied.get("family") or "upstream_shot_local"),
        "evidence_terms": list(supplied.get("evidence_terms") or []),
        "prompt": str(supplied.get("prompt") or ""),
    }


def apply_scene_lighting(prefix: str, lighting: dict) -> str:
    """Compatibility entry point: approved lighting remains exactly upstream-owned."""
    if not prefix.strip():
        raise ValueError("缺少上游已批准前缀；返回03/14")
    if GENERIC_LIGHTING in prefix:
        raise ValueError("旧版泛化灯光模板已停用；返回12/14按v21重编译")
    return prefix


def fragment_source_prefix(beats: list[dict]) -> str:
    """Refuse lossy prefix merging rather than silently applying the first look."""
    prefixes = [str(beat.get("source_prefix") or "") for beat in beats]
    if not prefixes or any(not value.strip() for value in prefixes):
        raise ValueError("缺少正式卡前缀；返回03/14")
    if len({visible_prefix(value) for value in prefixes}) != 1:
        raise ValueError("同片段正式卡光影/质感前缀不同；返回12/14落实逐镜承接，导出不得覆盖")
    return prefixes[0]


def remove_post_added_subtitles(text: str) -> str:
    return rewrite_visual_text(text, lambda part: POST_ADDED_SUBTITLE.sub("", part)).strip()


def refine_generic_shot_controls(text: str, shot: dict) -> tuple[str, dict]:
    """Remove non-executable boilerplate and replace generic action camera wording."""
    source = str((shot.get("atom") or {}).get("text") or "")
    removed_vfx = GENERIC_VFX_BOILERPLATE in text
    replaced_camera = any(template in text for template in (
        GENERIC_ACTION_CAMERA, GENERIC_SINGLE_ACTION_CAMERA, GENERIC_HANDOFF_CAMERA,
    ))
    result = rewrite_visual_text(text, lambda part: part.replace(GENERIC_VFX_BOILERPLATE, ""))
    if GENERIC_ACTION_CAMERA in result:
        if any(token in source for token in ("系统", "面板", "屏幕", "图标", "红点", "扫描")):
            camera = "摄影机在人物同侧小幅推进，人物反应与界面依次入焦，界面稳定后收镜。"
            family = "ui_or_visual_information"
        elif any(token in source for token in (
            "开火", "枪响", "射中", "爆炸", "轰然", "撞", "击中", "砍", "刺", "挥刀", "扣动扳机", "按压", "推开", "甩开",
        )):
            camera = "摄影机固定在行动轴同侧，以中景完整呈现起势、接触和结果，在接触结果处收镜。"
            family = "contact_or_impact"
        elif any(token in source for token in (
            "走进", "走出", "走去", "离开", "冲出", "冲来", "冲向", "跑", "追", "骑马", "策马", "驾", "驶来", "驶入", "漂移", "飞来", "飞向", "跃下", "坠", "摔落", "退开", "靠近", "登上", "下马", "上马",
        )):
            camera = "摄影机位于行动轴同侧，与移动主体平行跟移，保持屏幕运动方向，主体到达落点收镜。"
            family = "moving_subject"
        elif source.startswith("▲") and any(token in source for token in (
            "日光", "皓月", "江边", "岸边", "山林", "营地", "城门", "大殿", "街道", "卧室", "房间", "餐桌", "演武场", "高台",
        )):
            camera = "摄影机从既定轴侧的环境中景缓慢推进至主体，空间关系清楚后收镜。"
            family = "environment_reveal"
        else:
            if any(token in source for token in (
                "起身", "站起", "坐下", "走到", "走向", "上前", "后退", "退后", "靠近", "转身", "弯腰", "蹲下",
            )):
                camera = "摄影机位于行动轴同侧，随主体动作小幅摇移，动作落点收镜。"
                family = "contained_pose_or_position_change"
            else:
                camera = "行动轴同侧固定中景，保持主体和动作结果清楚，动作落点收镜。"
                family = "contained_action"
        result = rewrite_visual_text(result, lambda part: part.replace(GENERIC_ACTION_CAMERA, camera))
    elif GENERIC_SINGLE_ACTION_CAMERA in result:
        camera = "行动轴同侧固定单人近景，保持面部和当前动作清楚，反应落定收镜。"
        family = "single_reaction_or_action"
        result = rewrite_visual_text(result, lambda part: part.replace(GENERIC_SINGLE_ACTION_CAMERA, camera))
    elif GENERIC_HANDOFF_CAMERA in result:
        camera = "摄影机保持在行动轴同侧，仅沿道具从原持有者到接收者的路径短距横移，道具落手收镜。"
        family = "prop_handoff"
        result = rewrite_visual_text(result, lambda part: part.replace(GENERIC_HANDOFF_CAMERA, camera))
    else:
        family = "upstream_specific"
    result = compact_prompt_language(result)
    result = rewrite_visual_text(
        result, lambda part: re.sub(r"[ \t]{2,}", " ", re.sub(r"[ \t]+([。；，])", r"\1", part)),
    ).strip()
    return result, {
        "generic_vfx_removed": removed_vfx,
        "generic_camera_replaced": replaced_camera,
        "camera_family": family,
    }


def compact_prompt_language(text: str) -> str:
    """Remove repeated camera jargon without changing source action or dialogue."""
    return rewrite_visual_text(text, compact_visible_camera_prose, preserve_tags=False)


def compact_visible_camera_prose(result: str) -> str:
    result = re.sub(
        r"(纯净单人近景|单人反应近景|单人近景)，固定clean single；",
        r"\1；",
        result,
    )
    result = result.replace("关系单人近景", "过肩关系近景")
    result = result.replace("dirty OTS", "过肩构图").replace("dirtyOTS", "过肩构图")
    result = result.replace(
        "摄影机在交流轴同侧起幅，口型与视线清楚，发言落点后落幅。",
        "同轴侧固定机位，落句收镜。",
    )
    result = result.replace(
        "摄影机固定起幅，视线和口型清楚，发言落点后落幅。",
        "同轴侧固定机位，落句收镜。",
    )
    result = result.replace(
        "摄影机同侧固定起幅，画外信息落点后落幅。",
        "同轴侧固定机位，画外信息结束收镜。",
    )
    result = result.replace(
        "摄影机同侧起幅，视线与呼吸承接语义，落点后落幅。",
        "摄影机同侧固定，画外台词结束收镜。",
    )
    result = re.sub(
        r"(?P<subject>[^；。]+?)过肩关系近景，当前交流轴为[^；。]+?的视线连线；"
        r"交流轴同侧机位过肩构图，(?P<shoulder>[^；。]+?)虚焦肩背作前景；"
        r"同轴侧固定机位，落句收镜。",
        r"\g<subject>过肩近景，\g<shoulder>虚焦肩背前景；同轴侧固定机位，落句收镜。",
        result,
    )
    return result


def spoken_units(text: str) -> int:
    return len(SPOKEN_UNIT.findall(text or ""))


def estimate_duration(shot: dict) -> tuple[int, dict]:
    raise ValueError("AUTHOR_TIMING_REQUIRED: 导出层禁止按词数、标点或动作词估时；返回05/11/14")


def approved_shot_duration(shot: dict, formal_seconds: int | Decimal) -> tuple[int | Decimal, dict]:
    if (isinstance(formal_seconds, bool) or not isinstance(formal_seconds, (int, Decimal))
            or not Decimal(formal_seconds).is_finite() or formal_seconds <= 0):
        raise ValueError("FORMAL_SHOT_DURATION_INVALID")
    for name in ("shot_duration_seconds", "duration_seconds", "duration"):
        if name not in shot:
            continue
        value = shot[name]
        if (isinstance(value, bool) or not isinstance(value, (int, float, Decimal))
                or Decimal(str(value)) != formal_seconds):
            raise ValueError("AUTHOR_FORMAL_TIMING_MISMATCH")
    atom = shot.get("atom") or {}
    return formal_seconds, {
        "source_uid": shot.get("source_uid"),
        "kind": str(atom.get("kind") or ""),
        "spoken_units": spoken_units(str(shot.get("spoken") or atom.get("spoken") or "")),
        "duration_seconds": formal_seconds,
        "basis": "已批准正式卡逐镜时长，只读累计；不是导出层试读或媒体实测",
    }


def locked_export_groups(beats: list[dict], scene_cards: list[dict], blocks: dict, cap: int) -> list[tuple[int, int]]:
    groups = []
    cursor = 0
    for card in scene_cards:
        start = cursor
        while cursor < len(beats) and beats[cursor]["source_card"] == card["id"]:
            cursor += 1
        if cursor - start != len(card["shots"]):
            raise ValueError("LOCKED_SHOT_COVERAGE_CHANGED")
        duration = sum(beat["duration"] for beat in beats[start:cursor])
        declared = re.search(r"抽卡时长[：:]\s*(\d+)秒", blocks[card["id"]].get("audit", ""))
        if not declared or int(declared[1]) != duration:
            raise ValueError("FORMAL_CARD_DURATION_MISMATCH")
        if duration < MINIMUM_SEGMENT_SECONDS:
            raise ValueError(
                f"SEGMENT_DURATION_BELOW_MINIMUM: {card['id']} "
                f"{format_seconds(duration)}s < {MINIMUM_SEGMENT_SECONDS}s"
            )
        if duration > cap:
            raise ValueError(f"DRAW_DURATION_EXCEEDS_EFFECTIVE_CAP: {card['id']} {format_seconds(duration)}s > {cap}s")
        groups.append((start, cursor))
    if cursor != len(beats):
        raise ValueError("LOCKED_CARD_COVERAGE_CHANGED")
    return groups


def split_camera(text: str) -> tuple[str, str, str]:
    clean = " ".join(text.strip().splitlines())
    first, separator, rest = clean.partition("。")
    if "；摄影机" in first:
        framing, camera_tail = first.split("；摄影机", 1)
        content = framing + ("。" + rest if separator else "")
        camera = "摄影机" + camera_tail
        reconstructed = framing + "；" + camera + ("。" + rest if separator else "")
        if reconstructed != clean:
            raise ValueError("镜头正文拆分无法无损重建")
        return content, camera, clean
    return clean, "固定在既定轴线同侧，以当前主体动作或对白落点收镜", clean


def prompt_story(text: str) -> str:
    first, separator, rest = text.partition("。")
    if separator and "摄影机" in first:
        return rest.strip()
    return text.strip()


def visual_actor_tags(text: str) -> list[str]:
    """Return actors that the prompt actually places in the image, excluding pure OS owners."""
    first_sentence = text.partition("。")[0]
    story = prompt_story(text)
    visible = [name for name, suffix in TAG.findall(first_sentence) if suffix == "CH" and "系统" not in name]
    action_text = story.split("：", 1)[0]
    visible.extend(name for name, suffix in TAG.findall(action_text) if suffix == "CH" and "系统" not in name)
    for owner in re.findall(r"音频归属([^；。]+?@\[[^\]]+CH\])以OS", text, re.IGNORECASE):
        owner_name = TAG.search(owner)
        if owner_name and f"画内{owner_name.group(1)}@[" not in text:
            visible = [name for name in visible if name != owner_name.group(1)]
    return unique(visible)


def scene_entry_landmark(scene: dict) -> str:
    location = str(scene.get("location") or "")
    interior = str(scene.get("interior") or "")
    if "车厢" in location or "马车" in location:
        return "车帘入口"
    if any(token in location for token in ("山林", "树林", "断崖")):
        return "后方山林来路"
    if any(token in location for token in ("街", "城门", "城墙")):
        return "街道或城门来路"
    if interior == "内":
        return "房门或殿门内侧"
    return "场景后方来路"


def default_landmark(scene: dict, index: int) -> str:
    """Return only an upstream position that carries source evidence.

    Older releases assigned actors to synthetic left/right slots.  With no
    blocking reference image those slots are not facts, so an unsupported
    position stays empty until the screenplay action establishes it.
    """
    cast = list(scene.get("cast", []))
    if index >= len(cast):
        return ""
    initial = (scene.get("initial_states") or {}).get(cast[index], {})
    evidence = initial.get("source_evidence") or []
    zone = str(initial.get("zone") or "").strip()
    if not evidence or not zone or re.search(r"交流区|行动带|左前侧|右前侧|左后侧|右后侧|层位", zone):
        return ""
    return zone


def scene_anchor(scene: dict) -> str:
    topology = re.sub(r"\s+", "", str(scene.get("topology") or ""))
    if topology:
        return re.split(r"[；;]", topology, 1)[0].rstrip("。；; ")
    return f"{scene.get('location', '本场')}的固定入口、中央行动带、主要家具与后方来路"


def actor_local_text(asset: str, text: str) -> str:
    tag = f"{asset}@[{asset}CH]"
    selected = []
    for match in re.finditer(re.escape(tag), text):
        end_match = re.search(r"[。！？!?；]", text[match.end():])
        punctuation_end = match.end() + end_match.end() if end_match else len(text)
        next_tag = re.search(r"[^，。；！？!?]{1,24}?@\[[^\]]+CH\]", text[match.end():])
        next_tag_end = match.end() + next_tag.end() if next_tag else len(text)
        end = min(punctuation_end, next_tag_end)
        selected.append(text[match.start():end])
    return "".join(selected)


def landmark_from_text(text: str, fallback: str) -> str:
    landmarks = (
        "后方山林小路", "断崖前", "断崖边", "江边", "河边", "街道中央", "城门外",
        "城墙上", "栅栏后", "高台上", "高台下", "殿门前", "大殿中央", "餐桌旁",
        "餐桌边", "主桌旁", "沙发上", "沙发旁", "床榻上", "榻上", "床上", "窗边",
        "门口", "门外", "房门内侧", "殿门内侧", "马背上", "车夫位", "车厢内", "车厢里",
        "地面上", "树林中", "山林中", "院中", "院内", "院门前", "厅中", "厅内",
        "书房中", "书房内", "客厅中", "客厅内", "舞台上", "擂台上", "军帐内", "营帐内",
    )
    for landmark in landmarks:
        if landmark in text:
            return landmark
    relation = re.search(r"(?:走到|来到|站在|坐在|跪在|靠在)([^，。；]{1,18}?)(?:身旁|面前|旁边|怀中)", text)
    if relation:
        suffix = "身旁" if "身旁" in relation.group(0) or "旁边" in relation.group(0) else "面前"
        if "怀中" in relation.group(0):
            suffix = "怀中"
        return relation.group(1) + suffix
    return fallback


def relation_landmark_from_text(asset: str, text: str) -> str:
    """Translate only screenplay-stated person-to-person spatial relations."""
    tag = f"{asset}@[{asset}CH]"
    sentence = ""
    sentence_start = 0
    for match in re.finditer(r"[^。！？!?；]*(?:[。！？!?；]|$)", text):
        if tag in match.group(0):
            sentence = match.group(0)
            sentence_start = match.start()
            break
    if not sentence:
        return ""
    pronoun_relation = re.search(r"(?:他|她|其)(面前|身旁|旁边|身后|怀中)", sentence)
    if pronoun_relation:
        preceding = [name for name, suffix in TAG.findall(text[:sentence_start]) if suffix == "CH" and name != asset]
        if preceding:
            target = preceding[-1]
            suffix = pronoun_relation.group(1)
            return f"{target}@[{target}CH]{suffix}"
    others = unique(name for name, suffix in TAG.findall(sentence) if suffix == "CH" and name != asset)
    direct = re.search(r"(?:来到|走到|站到|坐到)([^，。；]{1,28}?@\[[^\]]+CH\])(?:面前|身旁|旁边|身后)", sentence)
    if direct:
        target = TAG.search(direct.group(1))
        suffix = next((word for word in ("面前", "身旁", "旁边", "身后") if word in direct.group(0)), "身旁")
        if target:
            return f"{target.group(1)}@[{target.group(1)}CH]{suffix}"
    local = actor_local_text(asset, sentence)
    if others and re.search(r"紧紧跟随|跟在|随在", local):
        target = others[0]
        return f"{target}@[{target}CH]后方近处"
    if others and re.search(r"守在|侍立在|陪在|站在其|坐在其|身旁|旁边", sentence):
        target = others[0]
        return f"{target}@[{target}CH]身旁"
    return ""


def make_scene_state(scene: dict) -> dict[str, dict]:
    return {
        asset: {
            "present": False,
            "landmark": default_landmark(scene, index),
            "pose": "保持已建立姿态",
            "facing": "面向当前动作目标",
            "hand_prop": "",
            "contact": "",
            "entry_path": "",
            "entry_endpoint": "",
            "source_evidence": [],
        }
        for index, asset in enumerate(scene.get("cast_assets", []))
    }


def apply_group_pose(state: dict, text: str, scene: dict) -> None:
    """Apply a shared pose only to explicitly coordinated subjects in one clause."""
    for sentence in re.split(r"(?<=[。！？!?；])", text):
        actors = unique(name for name, suffix in TAG.findall(sentence) if suffix == "CH" and "系统" not in name)
        if len(actors) < 2:
            continue
        first = sentence.find(f"{actors[0]}@[{actors[0]}CH]")
        last_tag = f"{actors[-1]}@[{actors[-1]}CH]"
        last = sentence.find(last_tag)
        if first < 0 or last < 0:
            continue
        coordinated = sentence[first:last]
        tail = sentence[last + len(last_tag):]
        if not re.search(r"、|和|与", coordinated):
            continue
        pose = contact = ""
        if re.search(r"围着[^，。；]{0,12}坐|坐好|并排坐|一同坐", tail):
            pose, contact = "坐姿", "由座位或明确承托物支撑"
        elif re.search(r"守在|并排站|一同站|站成", tail):
            pose, contact = "站立", "双脚支撑地面"
        elif re.search(r"一同跪|纷纷跪|跪成", tail):
            pose, contact = "跪姿", "膝部接触地面"
        elif re.search(r"一同骑|骑马|策马", tail):
            pose, contact = "骑乘姿态", "保持与各自坐骑的骑乘接触"
        if not pose:
            continue
        for asset in actors:
            current = state.setdefault(asset, {
                "present": True,
                "landmark": default_landmark(scene, len(state)),
                "pose": pose,
                "facing": "面向当前动作目标",
                "hand_prop": "",
                "contact": contact,
            })
            current["present"] = True
            current["pose"] = pose
            current["contact"] = contact


def infer_actor_state(state: dict, asset: str, text: str, scene: dict) -> None:
    local = actor_local_text(asset, text)
    if not local:
        return
    audio_only = bool(re.search(rf"{re.escape(asset)}@\[{re.escape(asset)}CH\].{{0,12}}(?:os|vo|声音)", local, re.IGNORECASE))
    has_body_action = bool(re.search(r"走|跑|冲|站|坐|跪|躺|骑|驾|抬|伸|拿|握|抱|扶|看|转|倒|摔|跃|退", local))
    if audio_only and not has_body_action:
        return
    current = state.setdefault(asset, {
        "present": False,
        "landmark": default_landmark(scene, len(state)),
        "pose": "保持已建立姿态",
        "facing": "面向当前动作目标",
        "hand_prop": "",
        "contact": "",
        "entry_path": "",
        "entry_endpoint": "",
        "source_evidence": [],
    })
    current["present"] = True
    explicit_landmark = landmark_from_text(local, "")
    relation_landmark = relation_landmark_from_text(asset, text)
    if explicit_landmark or relation_landmark:
        current["landmark"] = explicit_landmark or relation_landmark
    clean_local = re.sub(r"\s+", "", local).strip("，。；")
    if clean_local and clean_local not in current["source_evidence"]:
        current["source_evidence"].append(clean_local)

    if "机器人" in asset and re.search(r"地上|地面|转来转去|移动|停", local):
        if not current.get("landmark"):
            current["landmark"] = "地面上"
        current["pose"] = "落地运行状态"
        current["contact"] = "底部接触地面"

    pose_events: list[tuple[int, str, str]] = []
    pose_patterns = (
        (r"摔落下马|倒在|倒地|躺在|卧在|放在地面", "倒卧或躺卧", "身体由地面或明确承托物支撑"),
        (r"跪坐|跪下|跪在", "跪姿", "膝部接触地面"),
        (r"坐在|坐下|靠坐|坐好|坐于", "坐姿", "由座位或明确承托物支撑"),
        (r"支撑起身子|靠在榻边|靠在床边", "半坐靠姿", "由床榻或座位支撑"),
        (r"骑马|马背|驾着一匹|策马", "骑乘姿态", "保持与坐骑的骑乘接触"),
        (r"驾着马车|驾车", "驾车坐姿", "位于车夫位并控制缰绳"),
        (r"下马", "站立", "双脚落地并位于坐骑旁"),
        (r"站起|起身|站在|站着|站立|守在", "站立", "双脚支撑地面"),
        (r"怀里|怀中|搂抱", "被抱持姿态", "身体由抱持者支撑"),
    )
    for pattern, pose, contact in pose_patterns:
        for match in re.finditer(pattern, local):
            pose_events.append((match.start(), pose, contact))
    if pose_events:
        _, current["pose"], current["contact"] = max(pose_events, key=lambda item: item[0])
        if current["pose"] == "骑乘姿态":
            current["landmark"] = landmark_from_text(local, "马背上")
        elif current["pose"] == "被抱持姿态":
            holders = [name for name, suffix in TAG.findall(text) if suffix == "CH" and name != asset]
            holder = next((name for name in holders if state.get(name, {}).get("present")), None)
            if holder:
                current["landmark"] = state[holder].get("landmark") or current["landmark"]
                current["contact"] = f"由{holder}@[{holder}CH]抱持"

    for occurrence in re.finditer(re.escape(f"{asset}@[{asset}CH]"), text):
        before = text[max(0, occurrence.start() - 24):occurrence.start()]
        if re.search(r"骑着(?:黑马|白马|马)|一人一马", before):
            current["pose"] = "骑乘姿态"
            current["contact"] = "保持与坐骑的骑乘接触"
            if current["landmark"] == "离场路径外" or "马背" not in current["landmark"]:
                current["landmark"] = landmark_from_text(text, "马背上")

    exit_matches = list(re.finditer(r"跃下悬崖|坠下|坠入|离开画面|走出|退出|离去|远去|消失在", local))
    entry_matches = list(re.finditer(r"走进|冲进|驶入|进入|赶来|出现", local))
    last_exit = exit_matches[-1].start() if exit_matches else -1
    last_entry = entry_matches[-1].start() if entry_matches else -1
    if last_exit > last_entry:
        current["present"] = False
        current["landmark"] = "离场路径外"

    prop_match = re.search(
        rf"{re.escape(asset)}@\[{re.escape(asset)}CH\].{{0,28}}?(?:手握|握住|拿着|端着|接过|捧着|攥着|抱着)([^，。；]{{1,16}})",
        local,
    )
    if prop_match:
        captured = prop_match.group(1).strip()
        prop_tag = next(((name, suffix) for name, suffix in TAG.findall(captured) if suffix == "PR"), None)
        if prop_tag:
            current["hand_prop"] = f"{prop_tag[0]}@[{prop_tag[0]}PR]"
        elif not re.search(r"@|\[|\]|状态|CH|SC|SE", captured):
            prop = re.split(r"灌|喝|查看|翻看|递|放|挥|砍|刺|射|垂钓|站|看|盯|望", captured, 1)[0]
            prop = prop.strip("的 了")
            if prop:
                current["hand_prop"] = prop
    if re.search(r"放下|交给|递给|扔下", local):
        current["hand_prop"] = ""

    gaze_match = re.search(r"(?:看向|盯着|瞪着|望向|面向|朝)([^，。；]{1,20}?@\[[^\]]+CH\])", local)
    if gaze_match:
        target = TAG.search(gaze_match.group(1))
        if target and target.group(1) != asset:
            current["facing"] = f"面向{target.group(1)}@[{target.group(1)}CH]"
    contact_match = re.search(r"(?:抱住|搂抱|扶住|依偎在)([^，。；]{1,20}?@\[[^\]]+CH\])", local)
    if contact_match:
        target = TAG.search(contact_match.group(1))
        if target:
            current["contact"] = f"与{target.group(1)}@[{target.group(1)}CH]保持剧情明确的身体接触"
    subject_contact = re.search(
        rf"{re.escape(asset)}@\[{re.escape(asset)}CH\].{{0,60}}?(?:抱住|搂抱|扶住)([^，。；]{{1,24}}?@\[[^\]]+CH\])",
        text,
    )
    if subject_contact:
        target = TAG.search(subject_contact.group(1))
        if target:
            current["contact"] = f"正抱持或扶住{target.group(1)}@[{target.group(1)}CH]"
            current["hand_prop"] = ""


def seed_opening_state(state: dict, scene: dict, beat: dict) -> None:
    story = prompt_story(beat["source_prompt"])
    entry_tokens = ("走进", "走来", "冲出", "冲进", "驶入", "驶来", "进入", "赶来", "出现", "骑马冲出", "紧紧跟随", "跟在")
    for asset in beat.get("visual_actors", []):
        infer_actor_state(state, asset, story, scene)
        local = actor_local_text(asset, story)
        if any(token in local for token in entry_tokens):
            relation_endpoint = relation_landmark_from_text(asset, story)
            physical_endpoint = state[asset].get("landmark") or ""
            if physical_endpoint in {"马背上", "车厢内", "车厢里"}:
                physical_endpoint = ""
            endpoint = relation_endpoint or physical_endpoint
            state[asset]["entry_path"] = scene_entry_landmark(scene)
            state[asset]["entry_endpoint"] = endpoint
            state[asset]["present"] = False
            state[asset]["landmark"] = ""
    apply_group_pose(state, story, scene)


def serialize_station(scene: dict, state: dict[str, dict], beats: list[dict], continuation: bool) -> tuple[str, dict]:
    first_appearance: dict[str, int] = {}
    for shot_number, beat in enumerate(beats, 1):
        for asset in beat.get("visual_actors", []):
            first_appearance.setdefault(asset, shot_number)
    relevant = list(first_appearance)
    if not relevant:
        station = "剧本此处为空镜，无人物入画"
        return station, {"duplicate_landmarks": 0, "entry_without_endpoint": 0}

    clauses = []
    entry_without_endpoint = 0
    for asset in relevant:
        current = state.setdefault(asset, {
            "present": False,
            "landmark": default_landmark(scene, len(state)),
            "pose": "保持已建立姿态",
            "facing": "面向当前动作目标",
            "hand_prop": "",
            "contact": "",
            "entry_path": "",
            "entry_endpoint": "",
            "source_evidence": [],
        })
        landmark = current.get("landmark") or ""
        if current.get("present"):
            if not landmark:
                landmark = relation_landmark_from_text(asset, "".join(beat.get("source_prompt", "") for beat in beats))
            if not landmark:
                landmark = f"{scene.get('location', '本场')}内首个剧本动作位置（剧本未指定左右）"
            current["landmark"] = landmark
            if current.get("pose") == "保持已建立姿态":
                if "车厢" in str(scene.get("location") or ""):
                    current["pose"] = "坐姿"
                    current["contact"] = "由固定座位支撑"
                else:
                    current["pose"] = "站立"
                    current["contact"] = "双脚支撑地面"
            if current.get("facing") == "面向当前动作目标":
                other = next((name for name in relevant if name != asset and state.get(name, {}).get("present")), None)
                if other:
                    current["facing"] = f"面向{other}@[{other}CH]"
            # Visible station text is positional. Pose, facing, hand props and
            # contact remain in the state ledger and the authored shot prompts.
            clauses.append(f"{asset}@[{asset}CH]在{landmark}")
        else:
            first_beat = beats[first_appearance[asset] - 1]
            first_story = prompt_story(first_beat.get("source_prompt", ""))
            first_local = actor_local_text(asset, first_story)
            endpoint = (
                current.get("entry_endpoint")
                or landmark_from_text(first_local, "")
                or relation_landmark_from_text(asset, first_story)
            )
            entry = current.get("entry_path") or scene_entry_landmark(scene)
            if not endpoint:
                endpoint = f"{scene.get('location', '本场')}内首个动作对象附近（剧本未指定左右）"
            explicit_entry = any(
                token in first_local
                for token in ("走进", "走来", "冲出", "冲进", "驶入", "驶来", "进入", "赶来", "出现", "跟随", "跟在")
            )
            if explicit_entry:
                if not entry or not endpoint:
                    entry_without_endpoint += 1
                clauses.append(f"{asset}@[{asset}CH]在{entry}（尚未入场）")
            else:
                clauses.append(f"{asset}@[{asset}CH]尚未入画（开镜位置待确认）")
    duplicate_landmarks = 0
    return "；".join(clauses), {
        "duplicate_landmarks": duplicate_landmarks,
        "entry_without_endpoint": entry_without_endpoint,
    }


def merge_non_dialogue_continuations(beats: list[dict], cap: int = 10) -> tuple[list[dict], int]:
    """Merge only a visibly incomplete non-dialogue action with its direct completion.

    Dialogue clauses ending in punctuation remain separate; this gate is deliberately
    narrow so ordinary multi-shot dialogue is never collapsed mechanically.
    """
    merged: list[dict] = []
    merged_count = 0
    index = 0
    while index < len(beats):
        current = beats[index]
        source = str(current.get("atom_text") or "").rstrip(" \t\r\n。！？!?；;，,")
        suffix = next((item for item in NON_DIALOGUE_INCOMPLETE_SUFFIXES if source.endswith(item)), None)
        if (
            suffix
            and index + 1 < len(beats)
            and visible_prefix(str(current.get("source_prefix") or "")) == visible_prefix(str(beats[index + 1].get("source_prefix") or ""))
            and current.get("atom_kind") == "action"
            and int(current["evidence"].get("spoken_units") or 0) == 0
            and current["duration"] + beats[index + 1]["duration"] <= cap
        ):
            following = beats[index + 1]
            first_sentence, separator, story_tail = following["source_prompt"].partition("。")
            # Generated prompts put framing/camera in the first sentence. Only the
            # following source story completes the unfinished visible action.
            if separator and ("摄影机" in first_sentence or "固定机位" in first_sentence) and story_tail.strip():
                combined_prompt = current["source_prompt"].rstrip() + story_tail.strip()
                content, camera, reconstructed = split_camera(combined_prompt)
                combined = dict(current)
                combined.update({
                    "source_prompt": reconstructed,
                    "content": content,
                    "camera": camera,
                    "duration": current["duration"] + following["duration"],
                    "actors": unique(current["actors"] + following["actors"]),
                    "visual_actors": unique(current.get("visual_actors", []) + following.get("visual_actors", [])),
                    "merged_sources": [
                        (current["source_card"], current["source_shot"]),
                        (following["source_card"], following["source_shot"]),
                    ],
                })
                combined["evidence"] = dict(current["evidence"])
                combined["evidence"].update({
                    "duration_seconds": combined["duration"],
                    "basis": "同一非对白可见事件被上游断成半句，合并直接宾语与结果",
                    "syntactic_continuation_merged": True,
                    "merged_source_uid": following["evidence"].get("source_uid"),
                })
                merged.append(combined)
                merged_count += 1
                index += 2
                continue
        merged.append(current)
        index += 1
    return merged, merged_count


def light_for(scene: dict) -> str:
    """Read an optional upstream scene record, without adding lights or weather."""
    return str((scene.get("_lighting_profile") or {}).get("prompt") or "")


def partition_minimal(durations: list[int], cap: int) -> list[tuple[int, int]]:
    if not durations:
        return []
    if max(durations) > cap:
        raise ValueError("存在单一时间段超过容器上限")
    total = sum(durations)
    # Ordered shot boundaries can require more groups than ceil(total/cap).
    # Greedily filling each group to the cap is optimal for positive ordered items.
    minimum = 0
    cursor = 0
    while cursor < len(durations):
        running = 0
        while cursor < len(durations) and running + durations[cursor] <= cap:
            running += durations[cursor]
            cursor += 1
        minimum += 1
    prefix = [0]
    for value in durations:
        prefix.append(prefix[-1] + value)
    target = total / minimum

    @lru_cache(maxsize=None)
    def solve(start: int, groups: int):
        if groups == 0:
            return (0.0, ()) if start == len(durations) else None
        best = None
        latest = len(durations) - groups + 1
        for end in range(start + 1, latest + 1):
            value = prefix[end] - prefix[start]
            if value > cap:
                break
            tail = solve(end, groups - 1)
            if tail is None:
                continue
            cost = (value - target) ** 2 + tail[0]
            candidate = (cost, ((start, end),) + tail[1])
            if best is None or candidate[0] < best[0]:
                best = candidate
        return best

    solved = solve(0, minimum)
    if solved is None:
        raise ValueError("无法按镜头边界完成30秒最少片段分组")
    return list(solved[1])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qa", type=Path, required=True)
    parser.add_argument("--runtime-manifest", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="原剧本，默认读取项目已锁定的 source_file")
    parser.add_argument("--episodes", type=episode_scope, help="已确认的单集或范围，如 51 或 1-150")
    parser.add_argument(
        "--asset-prompts", "--fragment-assets",
        dest="asset_prompts",
        type=Path,
        help="人物/场景/道具资产生成提示词库；默认写在主输出同目录（旧参数名仍兼容）",
    )
    parser.add_argument(
        "--asset-episode-index",
        type=Path,
        help="人物/场景/道具对应集数索引；默认写在主输出同目录",
    )
    parser.add_argument("--cap", type=int, default=MAXIMUM_SEGMENT_SECONDS)
    args = parser.parse_args()
    if not MINIMUM_SEGMENT_SECONDS <= args.cap <= MAXIMUM_SEGMENT_SECONDS:
        parser.error(f"--cap 必须在 {MINIMUM_SEGMENT_SECONDS}–{MAXIMUM_SEGMENT_SECONDS} 秒")
    asset_prompts_path = args.asset_prompts or asset_prompt_output_path(args.output)
    asset_episode_index_path = args.asset_episode_index or asset_episode_index_output_path(args.output)
    for target in (args.output, asset_prompts_path, asset_episode_index_path):
        if target.exists():
            raise FileExistsError(f"拒绝覆盖既有输出：{target}")
    state = args.project / "state"
    project_config_path = state / "project_config.json"
    project_config = json.loads(project_config_path.read_text(encoding="utf-8")) if project_config_path.exists() else {}
    source = args.source
    if source is None:
        configured_source = project_config.get("source_file")
        if not configured_source:
            raise ValueError("正式编译须提供原剧本 --source 或项目的 source_file")
        source = args.project / configured_source
    if not source.is_file():
        raise ValueError(f"无法读取用于核场序的原剧本：{source}")
    cap = min(args.cap, project_segment_cap(project_config))
    prompt_path = args.project / "07_最终Seedance中文导演提示词_整本.md"
    prompt_blocks = read_prompt_blocks(prompt_path.read_text(encoding="utf-8"))
    plan = json.loads((state / "production_plan.json").read_text(encoding="utf-8"))
    cards = plan["cards"]
    if project_config.get("humanoid_shot_binding_required") and project_config.get("cinematic_decision_contract_required"):
        production_shot_uids = [shot.get("shot_uid") for card in cards for shot in card["shots"]]
        decisions = evaluate_cinematic_decisions(args.project, production_shot_uids=production_shot_uids)
        if decisions["status"] != "PASS":
            raise ValueError("导演镜头决策尚未通过 " + json.dumps(decisions["issues"], ensure_ascii=False))
    scenes = json.loads((state / "source_scenes.json").read_text(encoding="utf-8"))
    ids = [item["id"] for item in scenes]
    if len(ids) != len(set(ids)):
        raise ValueError("V28片段键无法区分同集多处同号场头。保留原场号、源行和出现顺序，返回导演复核。")
    blocking_payload = json.loads((state / "blocking_plan.json").read_text(encoding="utf-8"))
    blocking_by_scene = {item["id"]: item for item in blocking_payload.get("scenes", [])}
    for item in scenes:
        blocking = blocking_by_scene.get(item["id"], {})
        for key in ("topology", "camera_side", "foreground", "background", "initial_states"):
            if key in blocking:
                item[key] = blocking[key]
    atom_payload = json.loads((state / "script_atoms.json").read_text(encoding="utf-8"))
    atoms_by_uid = {item["atom_uid"]: item for item in atom_payload["atoms"]}
    atom_text_by_uid = {uid: str(item.get("text") or "") for uid, item in atoms_by_uid.items()}
    lighting_profiles: dict[str, dict] = {}
    for item in scenes:
        # Scene ID, not location name: returning to a room must not reset its state.
        profile = scene_lighting_profile(item)
        lighting_profiles[str(item["id"])] = profile
        item["_lighting_profile"] = profile
    global_votes: dict[str, Counter] = defaultdict(Counter)
    episode_votes: dict[int, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    for item in scenes:
        for base, asset in zip(item.get("cast", []), item.get("cast_assets", [])):
            global_votes[base][asset] += 1
            episode_votes[int(item["episode"])][base][asset] += 1
    for item in scenes:
        resolved = {base: asset for base, asset in zip(item.get("cast", []), item.get("cast_assets", []))}
        for base, votes in global_votes.items():
            if base in resolved:
                continue
            local_votes = episode_votes[int(item["episode"])].get(base)
            resolved[base] = (local_votes or votes).most_common(1)[0][0]
        item["_asset_map"] = resolved
    cards_by_scene: dict[str, list[dict]] = defaultdict(list)
    episode_has_system: dict[int, bool] = defaultdict(bool)
    for card in cards:
        block = prompt_blocks[card["id"]]
        if block["scene_id"] != card["scene_id"] or block["episode"] != int(card["episode"]):
            raise ValueError(f"{card['id']} 正式卡的集场与生产计划不一致，须沿用原剧本编号")
        if card.get("origin_scene_id", card["scene_id"]) != card["scene_id"]:
            raise ValueError(f"{card['id']} 不能因更换场景资产另编源场号")
        cards_by_scene[card["scene_id"]].append(card)
        for shot in card["shots"]:
            atom = shot.get("atom") or {}
            if "系统" in str(atom.get("text") or "") or "系统" in str(shot.get("spoken") or ""):
                episode_has_system[int(card["episode"])] = True
    if [ident for ident, _ in groupby(cards, key=lambda card: card["scene_id"])] != ids:
        raise ValueError("正式卡与源场清单顺序或场数不一致，核对正本和原卡序")

    runtime_records = []
    compiled_scenes = []
    source_shots_total = 0
    emitted_source_shots = 0
    subtitle_only_shots_removed = 0
    generic_vfx_boilerplates_removed = 0
    generic_action_cameras_replaced = 0
    syntactic_continuation_shots_merged = 0
    station_handoff_mismatches = 0
    station_duplicate_landmark_count = 0
    station_entry_without_endpoint_count = 0
    for scene in scenes:
        scene_cards = cards_by_scene.get(scene["id"], [])
        if not scene_cards:
            raise ValueError(f"场次无生产卡：{scene['id']}")
        beats = []
        for card in scene_cards:
            block = prompt_blocks[card["id"]]["direct"]
            source_prefix = apply_scene_lighting(
                conditional_prefix(field(block, "前缀"), episode_has_system[int(scene["episode"])]),
                scene["_lighting_profile"],
            )
            parsed = list(SHOT_BLOCK.finditer(block))
            if len(parsed) != len(card["shots"]):
                raise ValueError(f"{card['id']} 镜头正文与生产计划数量不一致")
            for match, shot in zip(parsed, card["shots"]):
                source_shots_total += 1
                source_atom_text = str((shot.get("atom") or {}).get("text") or "").strip()
                if POST_ADDED_SUBTITLE.fullmatch(source_atom_text):
                    subtitle_only_shots_removed += 1
                    continue
                source_prompt = remove_post_added_subtitles(
                    replace_state_handles(match.group(3).strip(), scene)
                )
                if not source_prompt:
                    subtitle_only_shots_removed += 1
                    continue
                source_prompt, prompt_audit = refine_generic_shot_controls(source_prompt, shot)
                generic_vfx_boilerplates_removed += int(prompt_audit["generic_vfx_removed"])
                generic_action_cameras_replaced += int(prompt_audit["generic_camera_replaced"])
                content, camera, reconstructed = split_camera(source_prompt)
                issues = audit_shot(reconstructed, shot.get("visible_asset_refs"))
                if issues:
                    raise ValueError(f"{card['id']} 镜头{match.group(2)} "
                                     + json.dumps(issues, ensure_ascii=False))
                duration, evidence = approved_shot_duration(shot, Decimal(match.group(1)))
                evidence.update(prompt_audit)
                actor_tags = [
                    name for name, suffix in TAG.findall(without_literal_text(source_prompt))
                    if suffix == "CH" and "系统" not in name
                ]
                beats.append({
                    "source_card": card["id"],
                    "source_prefix": source_prefix,
                    "source_shot": int(match.group(2)),
                    "source_prompt": reconstructed,
                    "content": content,
                    "camera": camera,
                    "duration": duration,
                    "actors": actor_tags,
                    "visual_actors": visual_actor_tags(source_prompt),
                    "evidence": evidence,
                    "atom_text": source_atom_text,
                    "atom_kind": str((shot.get("atom") or {}).get("kind") or ""),
                })
                emitted_source_shots += 1
        if not beats:
            raise ValueError(f"场次删除后无叙事镜头：{scene['id']}")
        groups = locked_export_groups(beats, scene_cards, prompt_blocks, cap)
        fragments = []
        scene_state = make_scene_state(scene)
        seed_opening_state(scene_state, scene, beats[0])
        for fragment_index, ((start, end), card) in enumerate(zip(groups, scene_cards), 1):
            fragment_beats = beats[start:end]
            prefix = fragment_source_prefix(fragment_beats)
            actors = unique([name for beat in fragment_beats for name in beat["actors"]])
            source_block = prompt_blocks[fragment_beats[0]["source_card"]]["direct"]
            location = locked_card_location(scene, source_block)
            fixed_anchor = replace_state_handles(field(source_block, "固定场景锚点"), scene)
            if project_config.get("humanoid_shot_binding_required") or field(source_block, "站位锁定"):
                station = locked_station(source_block)
            else:
                station, station_audit = serialize_station(
                    scene, scene_state, fragment_beats, continuation=fragment_index > 1
                )
                station_duplicate_landmark_count += station_audit["duplicate_landmarks"]
                station_entry_without_endpoint_count += station_audit["entry_without_endpoint"]
            # locked_export_groups already checked the exact sum against the integer card duration.
            total = int(sum(beat["duration"] for beat in fragment_beats))
            cursor = 0
            timeline = []
            for local_index, beat in enumerate(fragment_beats):
                next_cursor = cursor + beat["duration"]
                if local_index == 0:
                    transition = "从站位锁定直接起镜，动作与视线从未完成处开始"
                elif local_index == len(fragment_beats) - 1:
                    transition = "承接上一时段动作落点，保持轴线与屏幕方向；结果落定后形成片段终态"
                else:
                    transition = "承接上一时段动作或视线落点，人物位置与持物状态不重置"
                timeline.append({
                    "start": cursor,
                    "end": next_cursor,
                    "content": beat["content"],
                    "camera": beat["camera"],
                    "light": light_for(scene),
                    "transition": transition,
                    "prompt": beat["source_prompt"],
                    "source_card": beat["source_card"],
                    "source_shot": beat["source_shot"],
                })
                cursor = next_cursor
            for beat in fragment_beats:
                story = prompt_story(beat["source_prompt"])
                for asset in beat.get("visual_actors", []):
                    infer_actor_state(scene_state, asset, story, scene)
                apply_group_pose(scene_state, story, scene)
            fragments.append({
                "number": fragment_index,
                "duration": total,
                "prefix": prefix,
                "fixed_anchor": fixed_anchor,
                "assets": {"scenes": [location] if location else []},
                "atom_uids": unique([uid for shot in card["shots"] for uid in
                                     (shot.get("source_atom_uids") or [shot.get("source_uid")])]),
                **{key: card[key] for key in ("period", "interior") if card.get(key)},
                "station": station,
                "actors": actors or list(scene.get("cast_assets", [])),
                "timeline": timeline,
                "terminal_state": json.loads(json.dumps(scene_state, ensure_ascii=False)),
            })
        scene_people = unique(list(scene.get("cast_assets", [])) + [name for beat in beats for name in beat["actors"]])
        for fragment in fragments:
            fragment["assets"].update(characters=list(scene_people), props=unique(list(scene.get("props", []))))
            if not fragment["atom_uids"]:
                del fragment["atom_uids"]
        compiled_scenes.append({"scene": scene, "fragments": fragments, "people": scene_people})
        runtime_records.append({
            "episode": scene["episode"],
            "scene_id": scene["id"],
            "natural_total_seconds": sum(beat["duration"] for beat in beats),
            "theoretical_duration_lower_bound": math.ceil(sum(beat["duration"] for beat in beats) / cap),
            "minimum_fragment_count": len(groups),
            "emitted_fragment_count": len(fragments),
            "fragment_durations": [fragment["duration"] for fragment in fragments],
            "fragments": [
                {
                    "number": fragment["number"],
                    "duration": fragment["duration"],
                    "assets": fragment["assets"],
                }
                for fragment in fragments
            ],
            "source_card_count": len(scene_cards),
            "beats": [beat["evidence"] for beat in beats],
        })

    characters = unique([name for item in compiled_scenes for name in item["people"]])
    locations = unique([name for item in compiled_scenes for fragment in item["fragments"]
                        for name in fragment["assets"]["scenes"]])
    props = unique([name for scene in scenes for name in scene.get("props", [])])
    visual_bible_path = state / "visual_bible.json"
    visual_bible = json.loads(visual_bible_path.read_text(encoding="utf-8")) if visual_bible_path.exists() else {}
    output_text, fragment_count, timeline_count = render_storyboard_document(
        compiled_scenes,
        project_display_title(args.project, project_config),
        humanoid=bool(project_config.get("humanoid_shot_binding_required")),
    )
    director_characters = None
    from source_scene_order import check_against_source
    scope = args.episodes or project_config.get("episodes")
    if isinstance(scope, str):
        scope = episode_scope(scope)
    issues = check_against_source(source, output_text, scope)
    if issues:
        raise ValueError("原剧本场序核对失败：" + "；".join(issues[:10]))
    if project_config.get("humanoid_shot_binding_required"):
        ledger_path = state / "cast_coverage.json"
        if not ledger_path.is_file():
            raise ValueError("缺少 state/cast_coverage.json。回到 01/03/11 按原稿与选镜计划登记人物，再输出三份文字。")
        ledger = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
        rows = director_character_rows(state, ledger, project_config)
        validate_cast_coverage(ledger, output_text, rows, ledger.get("source_sha256"), source_path=source)
        director_characters = {row["reference"]: row["prompt"] for row in rows}
    asset_generation_prompts = build_asset_generation_prompts(
        compiled_scenes, atoms_by_uid, visual_bible, project_config, director_characters
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output_text, encoding="utf-8", newline="\n")

    asset_prompt_text = render_asset_prompt_document(asset_generation_prompts)
    asset_prompts_path.parent.mkdir(parents=True, exist_ok=True)
    asset_prompts_path.write_text(asset_prompt_text, encoding="utf-8", newline="\n")

    asset_episode_index = build_asset_episode_index(compiled_scenes)
    asset_episode_index_text = render_asset_episode_index_document(asset_episode_index)
    asset_episode_index_path.parent.mkdir(parents=True, exist_ok=True)
    asset_episode_index_path.write_text(asset_episode_index_text, encoding="utf-8", newline="\n")

    runtime_manifest = {
        "schema_version": "2.25.0-v21-lighting-original-template",
        "duration_policy": "v21_approved_card_boundaries_and_exact_shot_durations_read_only",
        "minimum_segment_seconds": MINIMUM_SEGMENT_SECONDS,
        "container_cap_seconds": cap,
        "lighting_policy": "v21_upstream_prefix_and_shot_passthrough",
        "lighting_profiles": list(lighting_profiles.values()),
        "scenes": runtime_records,
    }
    args.runtime_manifest.parent.mkdir(parents=True, exist_ok=True)
    args.runtime_manifest.write_text(
        json.dumps(runtime_manifest, ensure_ascii=False, indent=2, default=decimal_json) + "\n",
        encoding="utf-8", newline="\n"
    )

    body_text = output_text
    emitted_durations = [fragment["duration"] for item in compiled_scenes for fragment in item["fragments"]]
    all_timeline_items = [
        timeline
        for item in compiled_scenes
        for fragment in item["fragments"]
        for timeline in fragment["timeline"]
    ]
    station_lines = [line for line in body_text.splitlines() if line.startswith("站位锁定：")]
    expected_character_binding_count = sum(
        len(fragment_binding_people(fragment))
        for item in compiled_scenes for fragment in item["fragments"]
    )
    def prompt_budget_limit(seconds: int) -> int:
        if seconds <= 2:
            return 100
        if seconds <= 5:
            return 160
        return 220

    def semantic_prompt_length(prompt: str) -> int:
        return len(re.sub(r"@\[[^\]]+\]", "", prompt))

    qa = {
        "status": "TEXT_STRUCTURAL_PASS",
        "source_scene_order": "VERIFIED_AGAINST_SOURCE",
        "media_validation_status": "MEDIA_CONTINUITY_UNVERIFIED",
        "release_status": "TEXT_READY",
        "image_status": "PENDING",
        "continuity_claim": "TEXT_STATE_AND_EDIT_INTERFACE_VALIDATED_MEDIA_UNVERIFIED",
        "episodes": len({scene["episode"] for scene in scenes}),
        "scenes": len(scenes),
        "source_cards": len(cards),
        "natural_fragments": fragment_count,
        "fragments_removed_by_minimal_packing": len(cards) - fragment_count,
        "source_shots_total": source_shots_total,
        "subtitle_only_shots_removed": subtitle_only_shots_removed,
        "generic_vfx_boilerplates_removed": generic_vfx_boilerplates_removed,
        "generic_action_cameras_replaced": generic_action_cameras_replaced,
        "narrative_source_shots": emitted_source_shots,
        "syntactic_continuation_shots_merged": syntactic_continuation_shots_merged,
        "compact_shots": timeline_count,
        "natural_total_seconds": sum(emitted_durations),
        "allocated_text_units_per_second_max": max((
            beat["spoken_units"] / beat["duration_seconds"]
            for record in runtime_records for beat in record["beats"] if beat["spoken_units"]
        ), default=0),  # Text allocation statistic, never observed speech speed.
        "fragment_duration_min": min(emitted_durations),
        "fragment_duration_max": max(emitted_durations),
        "over_cap_count": sum(value > cap for value in emitted_durations),
        "internal_fragment_locator_count": len(re.findall(r"(?m)^\d+-\d+[A-Z]+$", body_text)),
        "fragment_duration_line_count": len(re.findall(r"(?m)^时长：\d+秒$", body_text)),
        "shot_duration_line_count": max(
            0, len(re.findall(r"(?m)^时长：\d+秒$", body_text)) - fragment_count
        ),
        "standardized_script_section_count": body_text.count("**【标准化剧本】**"),
        "embedded_catalog_section_count": sum(body_text.count(title) for title in (
            "**【角色基础设定库】**", "**【场景基础设定库】**", "**【道具基础设定库】**",
        )),
        "episode_label_count": len(re.findall(r"(?m)^第\d+集$", body_text)),
        "scene_label_count": len(re.findall(r"(?m)^\d+-\d+$", body_text)),
        "scene_field_count": len(re.findall(r"(?m)^场景：.+$", body_text)),
        "people_field_count": len(re.findall(r"(?m)^人物：.+$", body_text)),
        "prop_field_count": len(re.findall(r"(?m)^道具：.+$", body_text)),
        "fragment_label_count": len(re.findall(r"(?m)^片段\d+$", body_text)),
        "script_body_label_count": body_text.count("片段正文："),
        "character_binding_line_count": len(re.findall(
            r"(?m)^.+是@\[[^\[\]\r\n]+CH\]。$", body_text
        )),
        "expected_character_binding_line_count": expected_character_binding_count,
        "scene_binding_line_count": len(re.findall(
            r"(?m)^.+是@\[[^\[\]\r\n]+SC\]。$", body_text
        )),
        "visible_performance_state_chain_count": body_text.count("本卡表演状态链"),
        "visible_fixed_scene_anchor_count": len(re.findall(r"(?m)^固定场景锚点：", body_text)),
        "empty_visible_prefix_count": len(re.findall(r"(?m)^前缀：\s*$", body_text)),
        "period_interior_line_count": len(re.findall(
            r"(?m)^(?:日|夜|晨|清晨|黎明|上午|中午|午后|下午|黄昏|昏|傍晚|日出|日落|凌晨|午夜|深夜|待确认) (?:内|外|待确认)$",
            body_text,
        )),
        "compact_title_or_heading_count": len(re.findall(
            r"(?m)^(?:# .+｜分镜提示词|## 第\d+集|### \d+-\d+ .+|\*\*\*\*\*)$", body_text
        )),
        "shot_label_count": len(re.findall(r"(?m)^镜头\d+：.+$", body_text)),
        "time_range_line_count": sum(bool(TIME_RANGE.fullmatch(line)) for line in body_text.splitlines()),
        "split_shot_field_count": len(re.findall(r"(?m)^(内容|运镜|镜头光影|镜头衔接)：", body_text)),
        "post_added_subtitle_directive_count": len(POST_ADDED_SUBTITLE.findall(body_text)),
        "generic_vfx_boilerplate_count": body_text.count(GENERIC_VFX_BOILERPLATE),
        "generic_action_camera_template_count": body_text.count(GENERIC_ACTION_CAMERA),
        "generic_single_action_camera_template_count": body_text.count(GENERIC_SINGLE_ACTION_CAMERA),
        "generic_handoff_camera_template_count": body_text.count(GENERIC_HANDOFF_CAMERA),
        "source_event_jargon_count": body_text.count("源事件"),
        "time_segment_station_jargon_count": body_text.count("逐时间段继承"),
        "first_appearance_time_segment_jargon_count": body_text.count("首个出场时段"),
        "unique_action_direction_jargon_count": body_text.count("唯一动作方向"),
        "non_dialogue_incomplete_shot_count": sum(
            item["prompt"].rstrip(" \t\r\n。！？!?；;，,").endswith(NON_DIALOGUE_INCOMPLETE_SUFFIXES)
            for item in all_timeline_items
        ),
        "scene_lighting_prefix_count": body_text.count("本场灯光锁定（"),
        "lighting_location_count": len(lighting_profiles),
        "lighting_family_count": len({profile["family"] for profile in lighting_profiles.values()}),
        "lighting_profiles_with_source_evidence": sum(
            bool(profile["evidence_terms"]) for profile in lighting_profiles.values()
        ),
        "lighting_review_scope": "upstream_semantic_review_required_export_preserves_content",
        "generic_lighting_template_count": body_text.count(GENERIC_LIGHTING),
        "open_state_anchor_count": body_text.count("开镜状态锚点："),
        "first_frame_reference_count": body_text.count("首帧参考"),
        "state_handle_mismatch_count": sum(
            body_text.count(f"{base}@[{base}CH]")
            for base, votes in global_votes.items()
            if any(asset != base for asset in votes)
        ),
        "system_free_episode_prefix_violations": sum(
            1 for item in compiled_scenes
            if not episode_has_system[int(item["scene"]["episode"])]
            for fragment in item["fragments"]
            if "系统" in fragment["prefix"]
        ),
        "minimal_fragment_count_mismatches": sum(
            record["minimum_fragment_count"] != record["emitted_fragment_count"] for record in runtime_records
        ),
        "adjacent_pairs_fitting_cap_arithmetically_only": sum(
            left + right <= cap
            for record in runtime_records
            for left, right in zip(record["fragment_durations"], record["fragment_durations"][1:])
        ),
        "station_handoff_mismatch_count": station_handoff_mismatches,
        "station_duplicate_landmark_count": station_duplicate_landmark_count,
        "station_entry_without_endpoint_count": station_entry_without_endpoint_count,
        "station_camera_or_framing_count": sum(
            bool(STATION_FRAMING.search(line))
            for line in station_lines
        ),
        "station_dialogue_residue_count": sum(
            bool(re.search(r"CH\](?:（[^）]+）)?(?:os|vo)?：[^；]{4,}[，。！？!?]", line, re.IGNORECASE))
            for line in station_lines
        ),
        "broken_station_character_tag_count": sum(
            max(0, line.count("CH]") - len(re.findall(r"@\[[^\]]+CH\]", line)))
            for line in station_lines
        ),
        "broken_station_asset_tag_count": sum(
            max(0, line.count("@[") - len(TAG.findall(line)))
            for line in station_lines
        ),
        "station_generic_exchange_zone_count": sum(
            bool(re.search(r"交流区左侧|交流区右侧|本场既定区域", line)) for line in station_lines
        ),
        "station_synthetic_slot_count": sum(
            bool(re.search(r"中央行动带(?:左|右|前|后)|左前侧|右前侧|左后侧|右后侧|第\d+层位", line))
            for line in station_lines
        ),
        "station_reference_dependency_count": sum(
            bool(re.search(r"参考图|首帧图|按图|依照图片|照着图片|图中站位", line))
            for line in station_lines
        ),
        "old_tail_continuation_count": body_text.count("承接上一片段末段终态："),
        "camera_motion_conflict_count": sum(
            bool(re.search(r"摄影机[^。]{0,80}固定[^。]{0,80}(?:推进|横移|跟移|环绕)", item["prompt"]))
            for item in all_timeline_items
        ),
        "relation_single_close_term_count": body_text.count("关系单人近景"),
        "mixed_english_camera_term_count": len(re.findall(r"clean\s*single|dirty\s*OTS", body_text, re.IGNORECASE)),
        "semantic_prompt_budget_over_count": sum(
            semantic_prompt_length(item["prompt"]) > prompt_budget_limit(item["end"] - item["start"])
            for item in all_timeline_items
        ),
        "raw_prompt_budget_over_count": sum(
            len(item["prompt"]) > prompt_budget_limit(item["end"] - item["start"])
            for item in all_timeline_items
        ),
        "fragment_asset_record_count": sum(
            1 for item in compiled_scenes for _fragment in item["fragments"]
        ),
        "fragment_asset_missing_scene_count": sum(
            not fragment["assets"]["scenes"]
            for item in compiled_scenes for fragment in item["fragments"]
        ),
        "character_episode_index_count": len(asset_episode_index["人物"]),
        "scene_episode_index_count": len(asset_episode_index["场景"]),
        "prop_episode_index_count": len(asset_episode_index["道具"]),
        "asset_prompt_character_count": len(asset_generation_prompts["人物"]),
        "asset_prompt_scene_count": len(asset_generation_prompts["场景"]),
        "asset_prompt_prop_count": len(asset_generation_prompts["道具"]),
        "asset_prompt_empty_count": sum(
            not prompt.strip()
            for entries in asset_generation_prompts.values()
            for prompt in entries.values()
        ),
        "asset_prompt_document": str(asset_prompts_path),
        "asset_prompt_document_sha256": sha256_bytes(asset_prompts_path),
        "asset_episode_index_document": str(asset_episode_index_path),
        "asset_episode_index_document_sha256": sha256_bytes(asset_episode_index_path),
        "output_sha256": sha256_bytes(args.output),
        "runtime_manifest": str(args.runtime_manifest),
    }
    hard_fail_keys = (
        "over_cap_count", "internal_fragment_locator_count", "shot_duration_line_count",
        "split_shot_field_count", "post_added_subtitle_directive_count",
        "generic_vfx_boilerplate_count", "generic_action_camera_template_count",
        "generic_single_action_camera_template_count", "source_event_jargon_count",
        "generic_handoff_camera_template_count", "time_segment_station_jargon_count",
        "first_appearance_time_segment_jargon_count", "unique_action_direction_jargon_count",
        "non_dialogue_incomplete_shot_count",
        "generic_lighting_template_count",
        "open_state_anchor_count", "first_frame_reference_count",
        "state_handle_mismatch_count", "system_free_episode_prefix_violations",
        "minimal_fragment_count_mismatches",
        "station_handoff_mismatch_count",
        "station_duplicate_landmark_count", "station_entry_without_endpoint_count",
        "station_camera_or_framing_count", "station_dialogue_residue_count",
        "broken_station_character_tag_count", "broken_station_asset_tag_count", "station_generic_exchange_zone_count",
        "station_synthetic_slot_count", "station_reference_dependency_count",
        "old_tail_continuation_count", "camera_motion_conflict_count",
        "relation_single_close_term_count", "mixed_english_camera_term_count",
        "semantic_prompt_budget_over_count",
        "fragment_asset_missing_scene_count",
        "asset_prompt_empty_count", "embedded_catalog_section_count",
        "compact_title_or_heading_count", "visible_performance_state_chain_count",
        "visible_fixed_scene_anchor_count", "empty_visible_prefix_count",
    )
    if (any(qa[key] != 0 for key in hard_fail_keys)
            or timeline_count != emitted_source_shots - syntactic_continuation_shots_merged
            or source_shots_total - subtitle_only_shots_removed != emitted_source_shots
            or qa["time_range_line_count"] != timeline_count
            or qa["shot_label_count"] != timeline_count
            or qa["fragment_duration_line_count"] != fragment_count
            or qa["standardized_script_section_count"] != 1
            or qa["episode_label_count"] != len({scene["episode"] for scene in scenes})
            or qa["scene_label_count"] != len(scenes)
            or qa["scene_field_count"] != len(scenes)
            or qa["people_field_count"] != len(scenes)
            or qa["prop_field_count"] != len(scenes)
            or qa["fragment_label_count"] != fragment_count
            or qa["script_body_label_count"] != fragment_count
            or qa["character_binding_line_count"] != qa["expected_character_binding_line_count"]
            or qa["scene_binding_line_count"] != fragment_count
            or qa["period_interior_line_count"] != fragment_count
            or qa["fragment_asset_record_count"] != fragment_count
            or qa["asset_prompt_character_count"] != len(characters)
            or qa["asset_prompt_scene_count"] != len(locations)
            or qa["asset_prompt_prop_count"] != len(props)):
        qa["status"] = "FAIL"
        qa["release_status"] = "NOT_READY"
    args.qa.parent.mkdir(parents=True, exist_ok=True)
    rendered_qa = json.dumps(qa, ensure_ascii=False, indent=2, default=decimal_json)
    args.qa.write_text(rendered_qa + "\n", encoding="utf-8", newline="\n")
    print(rendered_qa)
    if qa["status"] == "FAIL":
        raise SystemExit(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
