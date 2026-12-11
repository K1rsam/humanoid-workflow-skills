#!/usr/bin/env python3
"""Validate the shape of a standalone standardized-script Markdown handoff.

With --source, also compare the delivered scene sequence to the original script.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from humanoid_prompt_quality import STATION_FRAMING, episode_scope, without_literal_text
from shot_authoring import find_placeholder, instruction_prose


SECTIONS = (
    "**【标准化剧本】**",
    "**【角色基础设定库】**",
    "**【场景基础设定库】**",
    "**【道具基础设定库】**",
)
CATALOG_FIELDS = (
    ("姓名", "角色定位", "性别", "年龄", "身份", "人物特征"),
    ("场景名", "场景特征"),
    ("道具名", "道具特征"),
)
REFERENCE_FIELDS = ("场景", "人物", "道具")
HEADING = re.compile(r"(\*\*【[^】\r\n]+】\*\*)\Z")
BARE_HEADING = re.compile(r"【[^】\r\n]+】\Z")
EPISODE = re.compile(r"第([0-9零〇一二两三四五六七八九十百千万]+)集\Z")
SHOT = re.compile(r"([0-9]+)-([0-9]+)\Z")
FRAGMENT = re.compile(r"片段([0-9]+)\Z")
INTERNAL_FRAGMENT_LOCATOR = re.compile(r"[0-9]+-[0-9]+[A-Z]+\Z")
TIME_RANGE = re.compile(r"([0-9]+(?:\.[0-9]+)?)-([0-9]+(?:\.[0-9]+)?)秒：\Z")
SHOT_DURATION = re.compile(r"时长：([0-9]+)秒\Z")
SHOT_PROMPT = re.compile(r"镜头([0-9]+)：(.+)\Z")
ASSET_BINDING = re.compile(r"(.+?)是@\[(.+?)(CH|SC)\]。\Z")
STORYBOARD_TITLE = re.compile(r"# (.+)｜分镜提示词\Z")
EPISODE_HEADING = re.compile(r"## 第([0-9]+)集\Z")
SCENE_HEADING = re.compile(r"### ([0-9]+)-([0-9]+) (.+)\Z")
STORYBOARD_SHOT = re.compile(r"镜头([0-9]+)\Z")
STORYBOARD_TIME_PROMPT = re.compile(r"([0-9]+)-([0-9]+)秒。(.+)\Z")
POST_ADDED_SUBTITLE = re.compile(r"(?:【字幕：[^】]*】|\[字幕：[^\]]*\])")
DURATION = re.compile(r"([0-9]+(?:\.[0-9]+)?)秒\Z")
DAY_INTERIOR = re.compile(
    r"(日|夜|晨|清晨|黎明|上午|中午|午后|下午|黄昏|昏|傍晚|日出|日落|凌晨|午夜|深夜|待确认) +"
    r"(内|外|待确认)\Z"
)
CHINESE_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2,
                  "三": 3, "四": 4, "五": 5, "六": 6, "七": 7,
                  "八": 8, "九": 9}
CHINESE_UNITS = {"十": 10, "百": 100, "千": 1000}


@dataclass(frozen=True)
class Line:
    number: int
    text: str


@dataclass(frozen=True)
class Diagnostic:
    line: int
    message: str

    def __str__(self) -> str:
        return f"第{self.line}行：{self.message}"


def _episode_number(label: str) -> int | None:
    match = EPISODE.fullmatch(label)
    if not match:
        return None
    raw = match.group(1)
    if raw.isascii() and raw.isdigit():
        return int(raw)
    if any(character.isascii() for character in raw):
        return None
    if all(character in CHINESE_DIGITS for character in raw):
        return int("".join(str(CHINESE_DIGITS[character]) for character in raw))
    total = section = digit = 0
    for character in raw:
        if character in CHINESE_DIGITS:
            digit = CHINESE_DIGITS[character]
        elif character in CHINESE_UNITS:
            section += (digit or 1) * CHINESE_UNITS[character]
            digit = 0
        elif character == "万":
            total += (section + digit or 1) * 10000
            section = digit = 0
        else:
            return None
    return total + section + digit


def _section_lines(lines: list[Line], errors: list[Diagnostic]) -> list[list[Line]] | None:
    headings: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = HEADING.fullmatch(line.text)
        if match:
            headings.append((index, match.group(1)))
        elif BARE_HEADING.fullmatch(line.text):
            errors.append(Diagnostic(line.number, "区块标题须写成加粗的 **【区块名】**"))
        elif line.text.startswith("```"):
            errors.append(Diagnostic(line.number, "不能使用 Markdown 代码围栏"))

    if not headings:
        errors.append(Diagnostic(1, "缺少四个规定区块标题"))
        return None
    titles = [title for _, title in headings]
    for title in SECTIONS:
        if title not in titles:
            errors.append(Diagnostic(lines[0].number, f"缺少区块 {title}"))
    seen: set[str] = set()
    for index, title in headings:
        if title not in SECTIONS:
            errors.append(Diagnostic(lines[index].number, f"不支持额外区块 {title}"))
        elif title in seen:
            errors.append(Diagnostic(lines[index].number, f"区块 {title} 重复"))
        seen.add(title)
    if set(titles) == set(SECTIONS) and len(titles) == len(SECTIONS) and tuple(titles) != SECTIONS:
        errors.append(Diagnostic(lines[headings[0][0]].number, "四个区块顺序不正确"))
    if headings[0][0] != 0:
        errors.append(Diagnostic(lines[0].number, "第一个区块标题前不能有正文或说明"))
    if errors:
        return None
    return [lines[headings[i][0] + 1: headings[i + 1][0] if i + 1 < 4 else len(lines)]
            for i in range(4)]


def _field(lines: list[Line], index: int, name: str,
           errors: list[Diagnostic], previous: Line) -> tuple[str, int] | None:
    if index >= len(lines):
        errors.append(Diagnostic(previous.number, f"缺少 {name}：字段"))
        return None
    line = lines[index]
    prefix = f"{name}："
    if not line.text.startswith(prefix):
        errors.append(Diagnostic(line.number, f"应为 {name}：字段，请检查字段顺序和全角冒号"))
        return None
    value = line.text[len(prefix):].strip()
    if not value:
        errors.append(Diagnostic(line.number, f"{name}：不能为空"))
        return None
    if value == "同上" or value in {"...", "…"} or (value.startswith("<") and value.endswith(">")):
        errors.append(Diagnostic(line.number, f"{name}：不能使用占位符或“同上”"))
    return value, index + 1


def _split_names(value: str, field: str, line: Line,
                 errors: list[Diagnostic], catalog_name: bool = False) -> list[str]:
    r"""Split names on unescaped 、 and decode literal \、 and \\ in names."""
    names: list[str] = []
    current: list[str] = []
    index = 0
    while index < len(value):
        character = value[index]
        if character == "\\":
            if index + 1 >= len(value) or value[index + 1] not in {"、", "\\"}:
                errors.append(Diagnostic(line.number,
                                         f"{field}：反斜杠只能转义顿号或反斜杠"))
                return []
            current.append(value[index + 1])
            index += 2
            continue
        if character == "、":
            names.append("".join(current).strip())
            current = []
        else:
            current.append(character)
        index += 1
    names.append("".join(current).strip())
    if catalog_name and len(names) != 1:
        errors.append(Diagnostic(line.number, f"{field}：名称中的顿号须写作“\\、”"))
        return []
    return names


def _references(value: str, field: str, line: Line,
                references: dict[str, dict[str, int]], errors: list[Diagnostic]) -> None:
    if value in {"无", "待确认"}:
        return
    names = _split_names(value, field, line, errors)
    if not names:
        return
    if any(not name or name in {"无", "待确认", "同上"} for name in names):
        errors.append(Diagnostic(line.number, f"{field}：名称无效；“无”或“待确认”只能单独填写"))
        return
    if len(names) != len(set(names)):
        errors.append(Diagnostic(line.number, f"{field}：同一分镜内名称重复"))
    if field == "人物" and any(name.endswith(("CH", "SC", "PR", "SE")) for name in names):
        errors.append(Diagnostic(line.number, "人物：清单名称禁止CH/SC/PR/SE类型后缀；后缀仅用于正文资产引用"))
    for name in names:
        references[field].setdefault(name, line.number)


def _validate_compact_body(body: list[Line], duration_value: str, allowed_people: list[str],
                           errors: list[Diagnostic], scene_name: str | None = None) -> str | None:
    if not body:
        return
    visual_lines = {line.number: without_literal_text(line.text) for line in body}
    for forbidden in ("开镜状态锚点：", "首帧参考", "本卡表演状态链", "固定场景锚点："):
        for line in body:
            if forbidden in visual_lines[line.number]:
                errors.append(Diagnostic(line.number, f"片段正文禁止出现“{forbidden}”"))
    for line in body:
        if line.text.startswith("引用："):
            errors.append(Diagnostic(line.number, "人物与场景资产须逐项独占一行，禁止增加“引用：”标签"))
    if sum(line.text.startswith("前缀：") for line in body) != 1:
        errors.append(Diagnostic(body[0].number, "片段正文必须且只能有一行“前缀：”"))
    if sum(line.text.startswith("站位锁定：") for line in body) != 1:
        errors.append(Diagnostic(body[0].number, "片段正文必须且只能有一行“站位锁定：”"))
    allowed = set(allowed_people)
    for line in body:
        visual = visual_lines[line.number]
        if line.text.startswith("前缀："):
            # v21 keeps the original prefix field, not legacy lighting parameter quotas.
            if not line.text.partition("：")[2].strip():
                errors.append(Diagnostic(line.number, "前缀内容不能为空"))
            if "场景主光必须来自日光、窗光、烛火、月光或画内现代灯具" in line.text:
                errors.append(Diagnostic(line.number, "前缀仍使用旧版泛化灯光模板"))
        if line.text.startswith("站位锁定："):
            if STATION_FRAMING.search(line.text):
                errors.append(Diagnostic(line.number, "站位锁定只能写物理状态，禁止混入景别或摄影机术语"))
            if re.search(r"CH\](?:（[^）]+）)?(?:os|vo)?：[^；]{4,}[，。！？!?]", line.text, re.IGNORECASE):
                errors.append(Diagnostic(line.number, "站位锁定禁止复制对白"))
            if line.text.count("CH]") != len(re.findall(r"@\[[^\]]+CH\]", line.text)):
                errors.append(Diagnostic(line.number, "站位锁定含截断或不完整的人物资产标签"))
            if line.text.count("@[") != len(re.findall(r"@\[[^\[\]\r\n]+(?:CH|SC|PR|SE)\]", line.text)):
                errors.append(Diagnostic(line.number, "站位锁定含截断或不完整的资产标签"))
            if re.search(r"交流区左侧|交流区右侧|本场既定区域", line.text):
                errors.append(Diagnostic(line.number, "站位锁定须使用可复现地标，禁止泛化交流区"))
            if re.search(r"中央行动带(?:左|右|前|后)|左前侧|右前侧|左后侧|右后侧|第\d+层位", line.text):
                errors.append(Diagnostic(line.number, "站位锁定禁止无剧本证据的自动左右槽位"))
            if re.search(r"参考图|首帧图|按图|依照图片|照着图片|图中站位", line.text):
                errors.append(Diagnostic(line.number, "未提供真实站位图时，站位锁定禁止依赖图片描述"))
            if "承接上一片段末段终态：" in line.text:
                errors.append(Diagnostic(line.number, "禁止截取上一镜正文冒充终态；须序列化人物位置、姿态、持物与接触"))
            if "开镜未入画" in line.text and not re.search(r"镜头\d+(?:按剧本)?从.+进入并落位于", line.text):
                errors.append(Diagnostic(line.number, "未入画人物必须写明首次入场镜号、入口和落点"))
        for name in re.findall(r"@\[([^\[\]\r\n]+)CH\]", visual):
            if name.removeprefix("角色-") not in allowed:
                errors.append(Diagnostic(line.number, f"人物标签“{name}CH”未使用人物行中的完整状态名"))
        if SHOT_DURATION.fullmatch(line.text):
            errors.append(Diagnostic(line.number, "逐镜正文禁止“时长：N秒”；须改为连续累计时间段，如“0-7秒：”"))
        if any(line.text.startswith(prefix) for prefix in ("内容：", "运镜：", "镜头光影：", "镜头衔接：")):
            errors.append(Diagnostic(line.number, "片段正文禁止拆分镜头字段；镜头提示词必须写在同一行"))
        if shot := SHOT_PROMPT.fullmatch(line.text):
            if unresolved := find_placeholder(shot[2]):
                errors.append(Diagnostic(line.number, f"AUTHOR_SHOT_REQUIRED 镜头{shot[1]}「{unresolved}」"))
            visual = instruction_prose(shot[2])
        if POST_ADDED_SUBTITLE.search(visual):
            errors.append(Diagnostic(line.number, "提示词禁止后期字幕或人物介绍条指令"))
        if "特效按源点→路径→接触→结果" in visual:
            errors.append(Diagnostic(line.number, "提示词禁止无对象的通用特效尾句"))
        if "源事件" in visual:
            errors.append(Diagnostic(line.number, "提示词禁止“源事件”等后台模板词，须改为当前事件的可执行描述"))
        if line.text.startswith("镜头") and re.search(r"关系单人近景|dirty\s*OTS|clean\s*single", visual, re.IGNORECASE):
            errors.append(Diagnostic(line.number, "镜头术语须统一为中文纯净单人近景或过肩近景"))
        if line.text.startswith("镜头") and re.search(r"摄影机[^。]{0,80}固定[^。]{0,80}(?:推进|横移|跟移|环绕)", visual):
            errors.append(Diagnostic(line.number, "同镜同时要求固定机位和移动摄影，须保留一条可执行路径"))
        if line.text.startswith("镜头") and visual.rstrip(" \t\r\n。！？!?；;，,").endswith(
            ("屏幕中浮现出", "面板中浮现出", "画面中浮现出")
        ):
            errors.append(Diagnostic(line.number, "非对白可见事件被截成半句；须与下一镜的直接宾语或结果合并"))

    first_range = next((index for index, line in enumerate(body)
                        if TIME_RANGE.fullmatch(line.text)), None)
    if first_range is None:
        errors.append(Diagnostic(body[0].number, "片段正文至少需要一组“0-N秒：”与“镜头1：完整提示词”"))
        return
    prefix_indexes = [index for index, line in enumerate(body[:first_range])
                      if line.text.startswith("前缀：")]
    station_indexes = [index for index, line in enumerate(body[:first_range])
                       if line.text.startswith("站位锁定：")]
    prefix_index = prefix_indexes[0] if prefix_indexes else first_range
    station_index = station_indexes[0] if station_indexes else first_range
    binding_lines = body[:prefix_index]
    binding_people: list[str] = []
    character_aliases: dict[str, str] = {}
    scene_bindings: list[str] = []
    scene_aliases: dict[str, str] = {}
    seen_scene_binding = False
    for line in binding_lines:
        match = ASSET_BINDING.fullmatch(line.text)
        if not match:
            errors.append(Diagnostic(
                line.number,
                "片段正文后、前缀前只允许以中文句号收尾的逐行人物/场景绑定，如“周成是@[周成默认状态CH]。”",
            ))
            continue
        display_name, handle_name, suffix = match.groups()
        if not display_name.strip():
            errors.append(Diagnostic(line.number, "资产绑定左侧自然显示名不能为空"))
        if suffix == "CH":
            if seen_scene_binding:
                errors.append(Diagnostic(line.number, "人物CH绑定必须全部位于场景SC绑定之前"))
            if handle_name in binding_people:
                errors.append(Diagnostic(line.number, f"人物资产绑定“{handle_name}CH”重复"))
            if display_name in character_aliases.values():
                errors.append(Diagnostic(line.number, f"人物自然显示名“{display_name}”在同一片段内重复，须用状态限定名消歧"))
            binding_people.append(handle_name)
            character_aliases[handle_name] = display_name
            if handle_name.removeprefix("角色-") not in allowed:
                errors.append(Diagnostic(line.number, f"人物绑定“{handle_name}CH”未使用人物行中的完整状态名"))
        else:
            seen_scene_binding = True
            scene_bindings.append(handle_name)
            scene_aliases[handle_name] = display_name
    if len(scene_bindings) != 1:
        where = binding_lines[-1] if binding_lines else body[0]
        errors.append(Diagnostic(where.number, "每个片段必须且只能有一行场景SC绑定"))
    elif scene_name is not None and scene_bindings[0].removeprefix("场景-") != scene_name:
        errors.append(Diagnostic(binding_lines[-1].number, "场景SC绑定必须与本场“场景：”完整状态名一致"))
    if binding_lines and scene_bindings and not binding_lines[-1].text.endswith("SC]。"):
        errors.append(Diagnostic(binding_lines[-1].number, "场景SC绑定必须是前缀前的最后一条资产绑定"))

    used_people: list[str] = []
    for line in body[prefix_index:first_range]:
        if not (line.text.startswith("站位锁定：") or line.text.startswith("镜头")):
            continue
        for name in re.findall(r"@\[([^\[\]\r\n]+)CH\]", visual_lines[line.number]):
            if name not in used_people:
                used_people.append(name)
    for line in body[first_range:]:
        if not line.text.startswith("镜头"):
            continue
        for name in re.findall(r"@\[([^\[\]\r\n]+)CH\]", visual_lines[line.number]):
            if name not in used_people:
                used_people.append(name)
    if binding_people != used_people:
        errors.append(Diagnostic(
            binding_lines[0].number if binding_lines else body[0].number,
            "人物CH绑定须与本片段站位锁定及镜头中实际使用人物按首见顺序完全一致",
        ))

    for line in body[prefix_index:]:
        controls = visual_lines[line.number]
        visible_text = re.sub(r"@\[[^\[\]\r\n]+(?:CH|SC|PR|SE)\]", "", controls)
        for handle_name, alias in character_aliases.items():
            if handle_name != alias and handle_name in visible_text:
                errors.append(Diagnostic(
                    line.number,
                    f"人物完整状态名“{handle_name}”不得出现在可见正文；此片段应使用自然显示名“{alias}”",
                ))
        for handle_name, alias in scene_aliases.items():
            if handle_name != alias and handle_name in visible_text:
                errors.append(Diagnostic(
                    line.number,
                    f"场景完整状态名“{handle_name}”不得出现在可见正文；此片段应使用自然显示名“{alias}”",
                ))
        for tag_match in re.finditer(r"@\[([^\[\]\r\n]+)(CH|SC)\]", controls):
            handle_name, suffix = tag_match.groups()
            alias = (character_aliases if suffix == "CH" else scene_aliases).get(handle_name)
            if alias is None:
                if suffix == "SC":
                    errors.append(Diagnostic(line.number, f"此片段使用了绑定行以外的场景 {handle_name}SC"))
                continue
            visible_start = tag_match.start() - len(alias)
            if visible_start < 0 or controls[visible_start:tag_match.start()] != alias:
                errors.append(Diagnostic(
                    line.number,
                    f"资产标签“{handle_name}{suffix}”前必须使用本片段绑定的自然显示名“{alias}”，禁止混用完整状态名或截断名",
                ))

    if prefix_index + 1 != station_index or station_index + 1 != first_range:
        errors.append(Diagnostic(
            body[min(prefix_index, len(body) - 1)].number,
            "资产绑定后必须依次紧跟一行“前缀：”和一行“站位锁定：”，再开始时间段",
        ))

    shot_lines = body[first_range:]
    if len(shot_lines) % 2:
        errors.append(Diagnostic(shot_lines[-1].number, "每行时间段后必须紧跟一行镜头提示词"))
    expected_number = 1
    expected_start = 0
    for index in range(0, len(shot_lines), 2):
        range_line = shot_lines[index]
        range_match = TIME_RANGE.fullmatch(range_line.text)
        if not range_match:
            errors.append(Diagnostic(range_line.number, "这里应是连续累计时间段，如“0-7秒：”"))
            continue
        start, end = map(Decimal, range_match.groups())
        if start != expected_start:
            errors.append(Diagnostic(range_line.number, f"时间段必须无断档承接；此处应从{expected_start}秒开始"))
        if end <= start:
            errors.append(Diagnostic(range_line.number, "时间段结束秒必须大于开始秒"))
        value = end - start
        expected_start = end
        if index + 1 >= len(shot_lines):
            continue
        prompt_line = shot_lines[index + 1]
        prompt_match = SHOT_PROMPT.fullmatch(prompt_line.text)
        if not prompt_match:
            errors.append(Diagnostic(prompt_line.number, "时间段后须写“镜头N：完整提示词”"))
            continue
        if int(prompt_match.group(1)) != expected_number:
            errors.append(Diagnostic(prompt_line.number, f"镜头须从1连续编号，此处应为镜头{expected_number}"))
        prompt = prompt_match.group(2)
        semantic_length = len(re.sub(r"@\[[^\]]+\]", "", prompt))
        budget = 100 if value <= 2 else 160 if value <= 5 else 220
        if semantic_length > budget:
            errors.append(Diagnostic(prompt_line.number, f"镜头语义正文{semantic_length}字，超过{value}秒档预算{budget}字"))
        first_sentence, separator, rest = prompt.partition("。")
        story = rest if separator and re.search(r"摄影机|固定机位|轴侧|中景|近景", first_sentence) else prompt
        event_verbs = len(re.findall(
            r"走出|走进|走了进来|走来|走到|来到|冲出|冲进|转身|起身|站起|站定|坐下|下马|上马|递过|接过|"
            r"盯着|看向|看着|扫视|偏头|伸长|竖起|竖了|跟在|登上|跪拜|行礼|打开|踹开|闪到|上前|蔓延|出现|弹开|倒退|"
            r"搜寻|拉起|使个眼色|掩护|穿行|叹气|闭嘴|挺直|停住|包围|拔剑|对准|皱眉|咬|招手|策马|露出|"
            r"挥|砍|刺|射|摔|抱|推|拉|放下|倒下|坠|跳|追|挡",
            story,
        ))
        actors = len(set(re.findall(r"@\[([^\]]+)CH\]", story)))
        visible_part = story.split("：", 1)[0]
        sentence_stages = len(re.findall(r"[。！？!?]", visible_part))
        vfx_stages = len(re.findall(r"蓝光|光纹|电流|火光|爆炸|烟雾|面板|屏幕|图标|弹开", story))
        if value < 3 and (
            event_verbs >= 3
            or sentence_stages >= 3
            or (sentence_stages >= 2 and actors >= 2 and event_verbs >= 2)
            or (actors >= 3 and event_verbs >= 2)
            or vfx_stages >= 3
        ):
            errors.append(Diagnostic(prompt_line.number, "1–2秒镜头包含多阶段可见事件，须按自然完成时间延长"))
        expected_number += 1
    if duration_value != "待确认":
        match = DURATION.fullmatch(duration_value)
        if match and Decimal(match.group(1)) != expected_start:
            errors.append(Diagnostic(shot_lines[-1].number, "最后一个时间段终点必须等于片段总时长"))
    if len(scene_bindings) == 1:
        return scene_bindings[0].removeprefix("场景-")
    return None


def _script(lines: list[Line], errors: list[Diagnostic], *, allow_repeated_scenes: bool = False) -> dict[str, dict[str, int]]:
    references: dict[str, dict[str, int]] = {name: {} for name in REFERENCE_FIELDS}
    if not lines:
        errors.append(Diagnostic(1, "标准化剧本区块为空"))
        return references
    index = 0
    episodes: set[int] = set()
    shots: set[str] = set()
    while index < len(lines):
        episode_line = lines[index]
        episode = _episode_number(episode_line.text)
        if episode is None or episode < 1:
            errors.append(Diagnostic(episode_line.number, "这里应是“第一集”这样的集标题"))
            return references
        if episode in episodes:
            errors.append(Diagnostic(episode_line.number, "集标题重复"))
        episodes.add(episode)
        index += 1
        shot_count = 0
        while index < len(lines) and _episode_number(lines[index].text) is None:
            shot_line = lines[index]
            shot_match = SHOT.fullmatch(shot_line.text)
            if not shot_match:
                errors.append(Diagnostic(shot_line.number, "集标题后应是“1-1”这样的分镜编号"))
                return references
            shot_episode, shot_index = map(int, shot_match.groups())
            if shot_episode != episode or shot_index < 1:
                errors.append(Diagnostic(shot_line.number, "分镜编号应与当前集一致，且从正整数开始"))
            if shot_line.text in shots and not allow_repeated_scenes:
                errors.append(Diagnostic(shot_line.number, "场号重复；若正本确实复用该号，请传入 --source 按原剧本场序核验，禁止改号过审"))
            shots.add(shot_line.text)
            shot_count += 1
            index += 1
            allowed_people: list[str] = []
            scene_names: list[str] = []
            used_scenes: list[str] = []
            for field in REFERENCE_FIELDS:
                result = _field(lines, index, field, errors, lines[index - 1])
                if result is None:
                    return references
                value, index = result
                _references(value, field, lines[index - 1], references, errors)
                if field == "人物":
                    allowed_people = [name.removeprefix("角色-") for name in _split_names(value, field, lines[index - 1], errors)]
                elif field == "场景":
                    scene_line = lines[index - 1]
                    names = _split_names(value, field, scene_line, errors)
                    if len(names) > 1 and any(not name.startswith("场景-") for name in names):
                        errors.append(Diagnostic(scene_line.number, "多项场景清单须逐项带“场景-”并以顿号分隔"))
                    scene_names = [name.removeprefix("场景-") for name in names]
            fragment_count = 0
            while (index < len(lines) and _episode_number(lines[index].text) is None
                   and SHOT.fullmatch(lines[index].text) is None):
                fragment_line = lines[index]
                fragment_match = FRAGMENT.fullmatch(fragment_line.text)
                if not fragment_match:
                    errors.append(Diagnostic(fragment_line.number, "分镜下应从“片段1”开始列出片段"))
                    return references
                fragment_count += 1
                if int(fragment_match.group(1)) != fragment_count:
                    errors.append(Diagnostic(fragment_line.number,
                                             f"片段须在每个分镜内从 1 连续编号，此处应为片段{fragment_count}"))
                index += 1
                duration = _field(lines, index, "时长", errors, fragment_line)
                if duration is None:
                    return references
                duration_value, index = duration
                if duration_value != "待确认":
                    match = DURATION.fullmatch(duration_value)
                    if not match or not re.fullmatch(r"[1-9][0-9]*秒", duration_value):
                        errors.append(Diagnostic(lines[index - 1].number,
                                                 "片段时长只能是正整数秒数（如 20秒）或“待确认”"))
                if index >= len(lines):
                    errors.append(Diagnostic(lines[index - 1].number, "缺少日夜内外行"))
                    return references
                if not DAY_INTERIOR.fullmatch(lines[index].text):
                    errors.append(Diagnostic(lines[index].number,
                                             "日夜内外行应如“日 内”“夜 外”或“待确认 内”"))
                    return references
                index += 1
                if index >= len(lines) or lines[index].text != "片段正文：":
                    where = lines[index] if index < len(lines) else lines[index - 1]
                    errors.append(Diagnostic(where.number,
                                             "日夜内外行后须写“片段正文：”独占一行，正文从下一行开始"))
                    return references
                body_header = lines[index]
                index += 1
                body_start = index
                while (index < len(lines) and _episode_number(lines[index].text) is None
                       and SHOT.fullmatch(lines[index].text) is None
                       and FRAGMENT.fullmatch(lines[index].text) is None):
                    if INTERNAL_FRAGMENT_LOCATOR.fullmatch(lines[index].text):
                        errors.append(Diagnostic(
                            lines[index].number,
                            "片段正文不得包含上游内部定位码（如1-1A）；删除该独立行并保留后续正文",
                        ))
                    _check_body_escape(lines[index], errors)
                    index += 1
                if index == body_start:
                    errors.append(Diagnostic(body_header.number, "“片段正文：”后至少需要正文"))
                else:
                    bound = _validate_compact_body(lines[body_start:index], duration_value, allowed_people, errors)
                    if bound is not None and bound not in used_scenes:
                        used_scenes.append(bound)
                        if bound not in scene_names:
                            errors.append(Diagnostic(body_header.number, f"本片段SC未列入本场“场景：”清单 {bound}"))
            if fragment_count == 0:
                errors.append(Diagnostic(shot_line.number, "每个分镜至少需要一个片段"))
            elif used_scenes != scene_names:
                unused = [name for name in scene_names if name not in used_scenes]
                detail = f"；无片段使用 {unused}" if unused else ""
                errors.append(Diagnostic(shot_line.number, f"本场“场景：”须按各片段SC首见顺序去重列全{detail}"))
        if shot_count == 0:
            errors.append(Diagnostic(episode_line.number, "每集至少需要一个分镜"))
    return references


def _catalog(lines: list[Line], fields: tuple[str, ...], section: str,
             errors: list[Diagnostic], heading_line: int) -> dict[str, int]:
    if not lines:
        errors.append(Diagnostic(heading_line, f"{section}为空；确无资源时填写“无”"))
        return {}
    if len(lines) == 1 and lines[0].text == "无":
        return {}
    entries: dict[str, int] = {}
    index = 0
    while index < len(lines):
        values: list[str] = []
        for field in fields:
            result = _field(lines, index, field, errors, lines[index - 1] if index else lines[0])
            if result is None:
                return entries
            value, index = result
            values.append(value)
        name_field = fields[0]
        name_line = lines[index - len(fields)]
        names = _split_names(values[0], name_field, name_line, errors, catalog_name=True)
        if not names:
            continue
        name = names[0]
        if name in {"无", "待确认"}:
            errors.append(Diagnostic(lines[index - len(fields)].number,
                                     f"{fields[0]}：不能把“{name}”作为设定库名称"))
        elif name in entries:
            errors.append(Diagnostic(lines[index - len(fields)].number,
                                     f"{fields[0]}：名称“{name}”重复建档"))
        else:
            entries[name] = lines[index - len(fields)].number
    return entries


def _check_body_escape(line: Line, errors: list[Diagnostic]) -> None:
    if not line.text.startswith("\\") or line.text.startswith("\\\\"):
        return
    original = line.text[1:]
    if (HEADING.fullmatch(original) or BARE_HEADING.fullmatch(original)
            or EPISODE.fullmatch(original)
            or SHOT.fullmatch(original) or FRAGMENT.fullmatch(original)):
        return
    errors.append(Diagnostic(line.number,
                             "正文原行若以反斜杠开头，须额外加一层反斜杠转义"))


def _validate_storyboard_prompt_line(line: Line, seconds: int, errors: list[Diagnostic]) -> None:
    prompt = STORYBOARD_TIME_PROMPT.fullmatch(line.text)
    if not prompt:
        errors.append(Diagnostic(line.number, "镜头标题后须写“0-4秒。完整提示词”且正文与时间段同一行"))
        return
    raw = prompt.group(3)
    if unresolved := find_placeholder(raw):
        errors.append(Diagnostic(line.number, f"AUTHOR_SHOT_REQUIRED「{unresolved}」"))
    text = instruction_prose(raw)
    if POST_ADDED_SUBTITLE.search(text):
        errors.append(Diagnostic(line.number, "提示词禁止后期字幕或人物介绍条指令"))
    if "特效按源点→路径→接触→结果" in text:
        errors.append(Diagnostic(line.number, "提示词禁止无对象的通用特效尾句"))
    if "源事件" in text:
        errors.append(Diagnostic(line.number, "提示词禁止“源事件”等后台模板词"))
    if re.search(r"关系单人近景|dirty\s*OTS|clean\s*single", text, re.IGNORECASE):
        errors.append(Diagnostic(line.number, "镜头术语须统一为中文纯净单人近景或过肩近景"))
    if re.search(r"摄影机[^。]{0,80}固定[^。]{0,80}(?:推进|横移|跟移|环绕)", text):
        errors.append(Diagnostic(line.number, "同镜同时要求固定机位和移动摄影，须保留一条可执行路径"))
    if text.rstrip(" \t\r\n。！？!?；;，,").endswith(("屏幕中浮现出", "面板中浮现出", "画面中浮现出")):
        errors.append(Diagnostic(line.number, "非对白可见事件被截成半句"))
    semantic_length = len(re.sub(r"@\[[^\]]+\]", "", raw))
    budget = 100 if seconds <= 2 else 160 if seconds <= 5 else 220
    if semantic_length > budget:
        errors.append(Diagnostic(line.number, f"镜头语义正文{semantic_length}字，超过{seconds}秒档预算{budget}字"))


def _validate_storyboard_station(line: Line, errors: list[Diagnostic]) -> None:
    if not line.text.startswith("站位锁定：") or not line.text.removeprefix("站位锁定：").strip():
        errors.append(Diagnostic(line.number, "每个片段必须有非空的“站位锁定：”"))
        return
    if re.search(r"摄影机|dirty\s*OTS|clean\s*single|关系单人近景|过肩关系近景|中景|近景|全景", line.text, re.IGNORECASE):
        errors.append(Diagnostic(line.number, "站位锁定只能写物理状态，禁止混入景别或摄影机术语"))
    if re.search(r"交流区左侧|交流区右侧|本场既定区域|中央行动带(?:左|右|前|后)|左前侧|右前侧|左后侧|右后侧|第\d+层位", line.text):
        errors.append(Diagnostic(line.number, "站位锁定禁止泛化交流区或无剧本证据的自动槽位"))
    if re.search(r"参考图|首帧图|按图|依照图片|照着图片|图中站位", line.text):
        errors.append(Diagnostic(line.number, "未提供真实站位图时，站位锁定禁止依赖图片描述"))
    if "承接上一片段末段终态：" in line.text:
        errors.append(Diagnostic(line.number, "须序列化人物完成态，禁止截取上一镜正文冒充终态"))
    if line.text.count("CH]") != len(re.findall(r"@\[[^\]]+CH\]", line.text)):
        errors.append(Diagnostic(line.number, "站位锁定含截断或不完整的人物资产标签"))
    if "开镜未入画" in line.text and not re.search(r"镜头\d+(?:按剧本)?从.+进入并落位于", line.text):
        errors.append(Diagnostic(line.number, "未入画人物必须写明首次入场镜号、入口和落点"))


def _validate_storyboard(lines: list[Line], errors: list[Diagnostic]) -> None:
    if not STORYBOARD_TITLE.fullmatch(lines[0].text):
        errors.append(Diagnostic(lines[0].number, "首行须为“# 剧本名称｜分镜提示词”"))
        return
    for line in lines:
        if line.text.startswith("```"):
            errors.append(Diagnostic(line.number, "不能使用 Markdown 代码围栏"))
        if line.text in SECTIONS or FRAGMENT.fullmatch(line.text) or line.text == "片段正文：" or DAY_INTERIOR.fullmatch(line.text):
            errors.append(Diagnostic(line.number, "主分镜仍含旧版四区块、片段编号、日内外或片段正文字段"))
        if INTERNAL_FRAGMENT_LOCATOR.fullmatch(line.text):
            errors.append(Diagnostic(line.number, "不得输出上游内部定位码"))
        if "开镜状态锚点：" in line.text or "首帧参考" in line.text:
            errors.append(Diagnostic(line.number, "片段提示词禁止开镜状态锚点或首帧参考"))

    index = 1
    episodes: set[int] = set()
    scene_ids: set[str] = set()
    scene_count = fragment_count = 0
    while index < len(lines):
        episode_match = EPISODE_HEADING.fullmatch(lines[index].text)
        if not episode_match:
            errors.append(Diagnostic(lines[index].number, "剧名后或上一集结束后须写“## 第1集”"))
            return
        episode = int(episode_match.group(1))
        if episode in episodes:
            errors.append(Diagnostic(lines[index].number, "集标题重复"))
        episodes.add(episode)
        index += 1
        episode_scenes = 0
        while index < len(lines) and not EPISODE_HEADING.fullmatch(lines[index].text):
            scene_match = SCENE_HEADING.fullmatch(lines[index].text)
            if not scene_match:
                errors.append(Diagnostic(lines[index].number, "集标题后须写“### 1-1 场景名称”"))
                return
            if int(scene_match.group(1)) != episode:
                errors.append(Diagnostic(lines[index].number, "场次编号必须与当前集号一致"))
            scene_id = f"{scene_match.group(1)}-{scene_match.group(2)}"
            if scene_id in scene_ids:
                errors.append(Diagnostic(lines[index].number, "场次编号重复"))
            scene_ids.add(scene_id)
            if not scene_match.group(3).strip():
                errors.append(Diagnostic(lines[index].number, "场景名称不能为空"))
            scene_count += 1
            episode_scenes += 1
            index += 1
            scene_fragments = 0
            while index < len(lines) and not EPISODE_HEADING.fullmatch(lines[index].text) and not SCENE_HEADING.fullmatch(lines[index].text):
                if lines[index].text == "*****":
                    errors.append(Diagnostic(lines[index].number, "五颗星只能分隔两个完整片段，不能出现在片段前或场次末尾"))
                    return
                duration_match = SHOT_DURATION.fullmatch(lines[index].text)
                if not duration_match or int(duration_match.group(1)) <= 0:
                    errors.append(Diagnostic(lines[index].number, "每个片段须以“时长：N秒”开始"))
                    return
                duration = int(duration_match.group(1))
                scene_fragments += 1
                fragment_count += 1
                index += 1
                if index >= len(lines) or not lines[index].text.startswith("前缀：") or not lines[index].text.removeprefix("前缀：").strip():
                    where = lines[index] if index < len(lines) else lines[index - 1]
                    errors.append(Diagnostic(where.number, "时长后须写非空的“前缀：”"))
                    return
                # v21: original prefix format stays; fixed light-parameter quotas are disabled.
                index += 1
                if index < len(lines) and lines[index].text.startswith("固定场景锚点："):
                    if not lines[index].text.removeprefix("固定场景锚点：").strip():
                        errors.append(Diagnostic(lines[index].number, "固定场景锚点不能为空"))
                    index += 1
                if index >= len(lines):
                    errors.append(Diagnostic(lines[-1].number, "片段缺少站位锁定和镜头"))
                    return
                _validate_storyboard_station(lines[index], errors)
                index += 1
                expected_shot = 1
                expected_start = 0
                while index < len(lines):
                    if (lines[index].text == "*****" or SHOT_DURATION.fullmatch(lines[index].text)
                            or EPISODE_HEADING.fullmatch(lines[index].text)
                            or SCENE_HEADING.fullmatch(lines[index].text)):
                        break
                    shot_match = STORYBOARD_SHOT.fullmatch(lines[index].text)
                    if not shot_match:
                        errors.append(Diagnostic(lines[index].number, "这里应是独占一行的“镜头N”"))
                        return
                    if int(shot_match.group(1)) != expected_shot:
                        errors.append(Diagnostic(lines[index].number, f"镜头须从1连续编号，此处应为镜头{expected_shot}"))
                    index += 1
                    if index >= len(lines):
                        errors.append(Diagnostic(lines[-1].number, "镜头标题后缺少时间段和提示词"))
                        return
                    time_match = STORYBOARD_TIME_PROMPT.fullmatch(lines[index].text)
                    if not time_match:
                        errors.append(Diagnostic(lines[index].number, "镜头标题后须写“0-4秒。完整提示词”"))
                        return
                    start, end = int(time_match.group(1)), int(time_match.group(2))
                    if start != expected_start:
                        errors.append(Diagnostic(lines[index].number, f"时间段必须无断档承接；此处应从{expected_start}秒开始"))
                    if end <= start:
                        errors.append(Diagnostic(lines[index].number, "时间段结束秒必须大于开始秒"))
                    _validate_storyboard_prompt_line(lines[index], end - start, errors)
                    expected_start = end
                    expected_shot += 1
                    index += 1
                if expected_shot == 1:
                    errors.append(Diagnostic(lines[index - 1].number, "每个片段至少需要一个镜头"))
                if expected_start != duration:
                    errors.append(Diagnostic(lines[index - 1].number, "最后一个时间段终点必须等于片段总时长"))
                if index < len(lines) and lines[index].text == "*****":
                    index += 1
                    if index >= len(lines) or not SHOT_DURATION.fullmatch(lines[index].text):
                        where = lines[index] if index < len(lines) else lines[-1]
                        errors.append(Diagnostic(where.number, "五颗星后必须紧接下一片段的“时长：N秒”"))
                        return
                elif index < len(lines) and SHOT_DURATION.fullmatch(lines[index].text):
                    errors.append(Diagnostic(lines[index].number, "同场相邻片段之间必须用独占一行的五颗星分隔"))
                    return
            if scene_fragments == 0:
                errors.append(Diagnostic(lines[index - 1].number, "每个场次至少需要一个片段"))
        if episode_scenes == 0:
            errors.append(Diagnostic(lines[index - 1].number, "每集至少需要一个场次"))
    if not episodes or scene_count == 0 or fragment_count == 0:
        errors.append(Diagnostic(lines[0].number, "主分镜必须至少包含一集、一场和一个片段"))


def validate_text(text: str, *, allow_repeated_scenes: bool = False) -> list[Diagnostic]:
    """Return format diagnostics; source completeness must be checked separately."""
    lines = [Line(number, raw) for number, raw in enumerate(text.splitlines(), 1)
             if raw.strip()]
    errors: list[Diagnostic] = []
    if not lines:
        return [Diagnostic(1, "文件为空")]
    if lines[0].text != SECTIONS[0]:
        return [Diagnostic(lines[0].number, "首行须为“**【标准化剧本】**”")]
    for line in lines[1:]:
        if line.text == SECTIONS[0]:
            errors.append(Diagnostic(line.number, "【标准化剧本】标题只能出现一次"))
        if line.text in SECTIONS[1:]:
            errors.append(Diagnostic(line.number, "主分镜只保留【标准化剧本】单区；基础设定库继续使用两份独立资产文档"))
        if (STORYBOARD_TITLE.fullmatch(line.text) or EPISODE_HEADING.fullmatch(line.text)
                or SCENE_HEADING.fullmatch(line.text) or line.text == "*****"):
            errors.append(Diagnostic(line.number, "主分镜不得混入剧名—集—场次紧凑版标题或五颗星分隔线"))
        if line.text.startswith("```"):
            errors.append(Diagnostic(line.number, "不能使用 Markdown 代码围栏"))
    if errors:
        return errors
    _script(lines[1:], errors, allow_repeated_scenes=allow_repeated_scenes)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验SoulInk单区标准化剧本 Markdown 格式")
    parser.add_argument("file", type=Path, help="要校验的 UTF-8 Markdown 文件")
    parser.add_argument("--source", type=Path, help="原剧本 DOCX 或 UTF-8 TXT/MD，核对源场号和顺序")
    parser.add_argument("--episodes", type=episode_scope, help="已确认范围，如 51 或 1-150；默认取正本全部集数")
    args = parser.parse_args(argv)
    if args.episodes and not args.source:
        parser.error("--episodes 需配合 --source 指定正本")
    try:
        content = args.file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        print(f"无法读取 Markdown 文件：{exc}", file=sys.stderr)
        return 2
    errors = validate_text(content, allow_repeated_scenes=bool(args.source))
    if args.source:
        from source_scene_order import check_against_source
        try:
            errors.extend(Diagnostic(1, issue) for issue in check_against_source(args.source, content, args.episodes))
        except (OSError, ValueError) as exc:
            print(f"原剧本场序核对失败：{exc}", file=sys.stderr)
            return 1
    if errors:
        for error in errors[:20]:
            print(error, file=sys.stderr)
        if len(errors) > 20:
            print(f"另有 {len(errors) - 20} 处错误", file=sys.stderr)
        return 1
    print("格式及原剧本场序校验通过。" if args.source else "格式校验通过。正式验收须以 --source 核对原剧本场序。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
