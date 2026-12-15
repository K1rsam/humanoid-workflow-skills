"""Freeze the director's text and an executable, relocatable image queue."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import sys
from delivery_transaction import locked, plain, write_json
from direction_review import direction_findings, index_direction_reports, reviewed_choices
from character_design import DESIGN_FIELDS, resolve_character_designs

SCRIPTS = Path(__file__).resolve().parent
SKILLS = SCRIPTS.parents[1]
sys.path.insert(0, str(SKILLS / "ai-director-workflow" / "scripts"))
sys.path.insert(0, str(SKILLS / "gpt-image25-asset-workflow" / "scripts"))
import apply_layout_bindings_v2_26 as layout
import check_base_image_prompts as prompts
import humanoid_prompt_quality as quality
from cast_coverage import validate_cast_coverage
from source_asset_bindings import validate_action_bindings
from source_scene_order import build_source_scene_order, check_source_scene_order
from shot_timing import project_segment_cap
from batch_review_evidence import AwaitingIndependentReview, attach_cut_evidence
from featured_casting import check_all_identity_masters, validate_featured_casting
from legacy_v5 import asset_plan_review as v5_asset_plan
from legacy_v5.shot_evidence import inspect_shot_evidence as inspect_v5_shots

LEGACY_SCHEMA = "humanoid-text-handoff/v1"
CAST_SCHEMA = "humanoid-text-handoff/v2"
DESIGN_SCHEMA = "humanoid-text-handoff/v3"
ACTION_SCHEMA = "humanoid-text-handoff/v4"
SHOT_SCHEMA = "humanoid-text-handoff/v5"
EXTENDED_SCHEMA = "humanoid-text-handoff/v6"
FEATURED_SCHEMA = "humanoid-text-handoff/v7"
SCENE_SCHEMA = "humanoid-text-handoff/v8"
CUT_REVIEW_SCHEMA = "humanoid-text-handoff/v9"
IDENTITY_SCHEMA = "humanoid-text-handoff/v10"
ROUTING_SCHEMA = "humanoid-text-handoff/v11"
SCHEMA = "humanoid-text-handoff/v12"
ISSUE_SCHEMA = SCHEMA
COLOR_POLICY = "name-prompt/v1"
ROUTING_SCHEMAS = (ROUTING_SCHEMA, SCHEMA)
IDENTITY_SCHEMAS = (IDENTITY_SCHEMA, *ROUTING_SCHEMAS)
CUT_REVIEW_SCHEMAS = (CUT_REVIEW_SCHEMA, *IDENTITY_SCHEMAS)
SCENE_SCHEMAS = (SCENE_SCHEMA, *CUT_REVIEW_SCHEMAS)
FEATURED_SCHEMAS = (FEATURED_SCHEMA, *SCENE_SCHEMAS)
EXTENDED_SCHEMAS = (EXTENDED_SCHEMA, *FEATURED_SCHEMAS)
SHOT_SCHEMAS = (SHOT_SCHEMA, *EXTENDED_SCHEMAS)
ACTION_SCHEMAS = (ACTION_SCHEMA, *SHOT_SCHEMAS)
CAST = "state/cast_coverage.json"
MD, PROMPTS, INDEX = "分镜.md", "三库生图提示词.md", "资产集数索引.md"
QUEUE, CONFIG, PLAN = "state/base_image_prompt_batch.json", "state/project_config.json", "state/layout_plan.json"
MANIFEST = "handoff.json"
TYPES = {"CH": "角色", "SC": "场景", "PR": "道具"}
HANDLE = re.compile(r"([^@\[\]<>:\"/\\|?*\x00-\x1f]+?)(CH|SC|PR)")
SHA = re.compile(r"[0-9a-f]{64}")
EP = re.compile(r"(?m)^第(\d+)集[ \t]*\r?$")
PRODUCTION_OPTIONS = (
    "project_title", "asset_medium", "aspect_ratio", "asset_aspect_ratio", "model", "layout_workflow",
    "image_route", "image_aesthetic_profile", "aesthetic_direction", "reference_purpose",
    "reuse_scope", "reference_assets", "image_settings", "effective_card_cap", "source_sha256",
    "director_container_ceiling_seconds", "episodes", "dialogue_cps", "dialogue_cps_range", "featured_casting",
    "handoff_version", "pilot", "no_lead_reason", "color_policy",
)
QUEUE_FIELDS = ("state_reason", "bundle_ok", "bundle_reason", "asset_kind", "board_layout", "age_stage", "story_character_id",
                "sub_type", "identity_id", "originalName", "role_tier", "reference_assets", "design_constraints", "review_focus")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def packed(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def parse_json(data):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, f"重复 JSON 字段 {key}")
            out[key] = value
        return out
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)


def load(path):
    return parse_json(path.read_bytes())


def portable(value):
    if isinstance(value, dict):
        for key, item in value.items():
            require(not re.search("api_key|access_token|password|authorization_header", key, re.I),
                    f"文字包不能包含凭据字段 {key}")
            portable(item)
    elif isinstance(value, list):
        for item in value:
            portable(item)
    elif isinstance(value, str):
        require(not re.search(r"(?:[A-Za-z]:[\\/]|\\\\[^\\\s]+\\)", value) and not value.startswith(("/", "file://", "data:")),
                f"使用逻辑引用和哈希代替本机路径或媒体数据 {value[:65]}")


def episodes(value):
    if isinstance(value, str):
        found = re.fullmatch(r"第?(\d+)集?\s*(?:[-—~至]\s*第?(\d+)集?)?", value.strip())
        require(found, f"无效集数范围 {value}")
        value = list(range(int(found[1]), int(found[2] or found[1])+1))
    require(isinstance(value, list) and value and all(type(n) is int and n > 0 for n in value)
            and len(set(value)) == len(value), "集数须为不重复的正整数列表或起止集数")
    return sorted(value)


def episode_parts(script):
    starts = list(EP.finditer(script))
    parts = {}
    for i, match in enumerate(starts):
        no = int(match[1])
        require(no not in parts and no > 0, f"集号重复或无效 {no}")
        end = starts[i+1].start() if i+1 < len(starts) else len(script)
        parts[no] = script[match.start():end].replace("\r\n", "\n").strip() + "\n"
    require(parts, "分镜缺少第N集标题")
    return parts


def scope_hash(parts, scope):
    return digest("".join(parts[n] for n in scope).encode())


def cast_scope_hash(cast, scope):
    """Sign the reviewed shots, identities and their sources for this episode range."""
    scope = set(scope)
    cards = [c for c in cast["cards"] if int(c["scene"].split("-")[0]) in scope]
    used = {(r["id"], n) for c in cards for r in c["cast"] for n in r["lines"]}
    ids = {r["id"] for c in cards for r in [*c["cast"], *c.get("nonvisual", [])]}
    # Some source-only exemptions never appear in any shot. Keep them reviewable,
    # including in ledgers that carry only a source line and no episode locator.
    sources = [r for r in cast["sources"] if (r["id"], r["line"]) in used or r["kind"] != "visible"]
    ids.update(r["id"] for r in sources)
    people = [r for r in cast["identities"] if r["id"] in ids]
    common = {key: value for key, value in cast.items() if key not in ("identities", "sources", "cards")}
    if "action_bindings" in cast:
        common["action_bindings"] = [r for r in cast["action_bindings"] if r["episode"] in scope]
    return digest(packed({**common, "identities": people, "sources": sources, "cards": cards}))


def check_external_refs(config, queue):
    allowed={}
    refs=config.get("reference_assets",[])
    require(isinstance(refs,list), "reference_assets 须按外部参考逐项登记")
    for ref in refs:
        ident=ref.get("id")
        require(isinstance(ident,str) and ident.strip() and ident not in allowed
                and isinstance(ref.get("sha256"),str) and SHA.fullmatch(ref["sha256"])
                and isinstance(ref.get("purpose"),str) and ref["purpose"].strip(),"外部参考缺少唯一 ID、用途或哈希")
        allowed[ident]=ref
    for row in queue:
        uses=row.get("reference_assets",[])
        require(isinstance(uses,list) and all(isinstance(v,str) and v in allowed for v in uses),
                f"{row['reference']} 的指定实图依赖缺少来源哈希")


def checked_reviews(records, parts, md_hash, src_hash, cast=None, *, direction_text=None, schema=SCHEMA,
                    inspections=None, original=None, issuing=False, queue=None):
    direction = None
    if direction_text is not None:
        if schema in EXTENDED_SCHEMAS:
            reports = inspections if inspections is not None else quality.inspect_review_sources(
                direction_text, v240=(schema in IDENTITY_SCHEMAS)
            )
            direction = index_direction_reports(direction_text, reports.values())
        else:
            def original_dialogue(text):
                return quality.inspect_dialogue_direction(text, extended=False)
            inspectors = (original_dialogue, inspect_v5_shots) if schema == SHOT_SCHEMA else (original_dialogue,)
            direction = direction_findings(direction_text, *inspectors)
    require(isinstance(records, list) and records, "缺少实际的导演独审结果")
    covered = set()
    clean = []
    for row in records:
        if schema in CUT_REVIEW_SCHEMAS and row.get("status") in ("SELF_REVIEW", "CANDIDATE"):
            raise AwaitingIndependentReview("工作稿仅完成自检，保留为候选并交独立人员接审")
        require(row.get("status") == "PASS" and row.get("findings") == [], "独审尚有未解决问题")
        scope = episodes(row["episodes"])
        require(set(scope) <= parts.keys() and not covered.intersection(scope), "审阅集数重复或超出分镜")
        accepted = {scope_hash(parts, scope)}
        if set(scope) == parts.keys():
            accepted.add(md_hash)
        require(row["source_sha256"] == src_hash and row["storyboard_sha256"] in accepted, "独审对应的剧本或分镜已变化")
        covered.update(scope)
        signed = {k: row[k] for k in ("status", "findings", "episodes", "storyboard_sha256", "source_sha256")}
        if cast is not None:
            require(row.get("cast_sha256") == cast_scope_hash(cast, scope),
                    f"人物出镜记录缺少同版独审或已变动，请复审第 {scope[0]} 至 {scope[-1]} 集并签 cast_sha256")
            signed["cast_sha256"] = row["cast_sha256"]
        if direction is not None:
            choices = reviewed_choices(row, scope, direction, strict=schema != ACTION_SCHEMA)
            if choices:
                signed["direction_review"] = choices
        clean.append(signed)
    require(covered == parts.keys(), f"缺少独审集数 {sorted(parts.keys()-covered)}")
    if schema in CUT_REVIEW_SCHEMAS:
        attach_cut_evidence(records, clean, direction_text, src_hash, original=original, issuing=issuing,
                            v12=(schema == SCHEMA), queue=queue)
    return clean


def lock_config(director, choices, source_hash, parts):
    require(director.get("locked") is True, "需要实际已确认的导演配置 locked=true")
    merged = {**director, **choices}
    for key in ("model", "layout_workflow", "aspect_ratio", "featured_casting", "pilot", "handoff_version"):
        if key in choices and key in director:
            require(choices[key] == director[key], f"开工选项与导演配置冲突 {key}")
    config = {k: merged[k] for k in PRODUCTION_OPTIONS if k in merged}
    for key in ("asset_medium", "project_title", "aesthetic_direction", "reference_purpose"):
        require(isinstance(config.get(key), str) and config[key].strip(), f"从已确认的开工记录补入 {key}")
    require(config["asset_medium"] in ("live_action","3d","2d"), "未知媒介")
    if "video_aspect_ratio" in merged:
        require(merged["video_aspect_ratio"] == config.get("aspect_ratio"), "成片画幅有冲突")
    require(config.get("aspect_ratio") in ("16:9","9:16") and config.get("asset_aspect_ratio") == "16:9",
            "缺少开工时确认的成片/基础图画幅")
    require(config.get("model") in ("Seedance 2.0","Seedance 2.5") and
            config.get("layout_workflow") in ("TEXT_ANCHOR","MD_FIRST_DEMAND_BASED"), "模型或站位模式无效")
    require(merged.get("source_sha256", source_hash) == source_hash, "剧本与开工锁定的哈希不符")
    scope = episodes(merged.get("episodes", merged.get("episodes_range")))
    require(scope == sorted(parts), "分镜集数与开工范围不一致")
    cap = project_segment_cap(director)
    require(all(merged.get(key, cap) == cap for key in ("effective_card_cap","director_container_ceiling_seconds")),
            "开工选项与导演锁定片长有冲突")
    config.update(locked=True, episodes=scope, source_sha256=source_hash, effective_card_cap=cap)
    if "effective_card_cap_seconds" in choices:
        require(choices["effective_card_cap_seconds"] == config["effective_card_cap"], "片长上限有冲突")
    config["director_container_ceiling_seconds"] = config["effective_card_cap"]
    config.setdefault("image_route", "DEFERRED")
    config.setdefault("image_aesthetic_profile", "project")
    require(config["image_aesthetic_profile"] in ("period_idol", "project"), "图片审美配置无效")
    config.setdefault("reuse_scope", "优先复用符合本次选项的已审资产")
    return config


def issue_config(director, choices, source_hash, parts):
    config = lock_config(director, choices, source_hash, parts)
    if ISSUE_SCHEMA == SCHEMA:
        require(config.get("handoff_version", 12) == 12, "新版冻结须按 V12 升级工作稿。已有包直接 verify。")
        require(config.get("color_policy", COLOR_POLICY) == COLOR_POLICY, "新签文字包不得关闭名实色彩核对")
        config["handoff_version"] = 12
        config["color_policy"] = COLOR_POLICY
    return config


def validate_production(config, queue, cast, *, legacy_color_warnings=None):
    """The alternative is also a production request, even if A is eventually chosen."""
    from casting_pilot import validate_plan, alternate_queue
    from featured_casting import validate_casting_v12
    require(config.get("handoff_version") == 12, "V12 缺少版本标识")
    validate_casting_v12(config, queue, cast)
    validate_plan(queue, config, legacy_color_warnings=legacy_color_warnings)
    if (config.get("pilot") or {}).get("samples"):
        alternate = alternate_queue(queue, config)
        check_external_refs(config, alternate)
        check_prompt_batch(alternate, config, legacy_color_warnings=legacy_color_warnings)
        validate_casting_v12(config, alternate, cast)


def collect_usage(parts):
    uses = defaultdict(set)
    for no, part in parts.items():
        for line in part.splitlines():
            if not (line.startswith(("站位锁定：","前缀：","镜头")) or "是@[" in line):
                continue
            visual = quality.without_literal_text(line)
            for token in re.finditer(r"([@＠]*)\[([^\[\]\r\n]+?(?:CH|SC|PR|SE))\]", visual):
                mark, ref = token.groups()
                require(mark == "@" and not ref.startswith(("角色-", "场景-", "道具-")), f"引用须为 @[完整逻辑键]：{token[0]}")
                if not ref.endswith("SE"):
                    uses[ref].add(no)
    return uses


def queue_rows(batch, registry, uses, *, cast=None, resolve_design=True):
    require(isinstance(batch, list) and batch and all(isinstance(row, dict) for row in batch), "生图批次为空或格式错误")
    records = {}
    if registry is not None:
        for row in registry["assets"]:
            ref = row["reference_tag"]
            require(ref not in records, f"资产登记重复 {ref}")
            records[ref] = row
    if resolve_design:
        batch = resolve_character_designs(batch, registry, cast)
    ordered = {}
    ids = {}
    for row in batch:
        ref = row["reference"]
        parsed = HANDLE.fullmatch(ref)
        require(parsed and not ref.startswith(("角色-", "道具-", "场景-")), f"资产逻辑键无效 {ref}")
        stem, typ = parsed.groups()
        meta = records.get(ref, {})
        if registry is not None:
            require(meta, f"资产登记缺少 {ref}")
        ident = row.get("asset_id", meta.get("asset_id", ref))
        require(isinstance(ident,str) and ident.strip() and ident not in ids and ref not in ordered,
                f"重复或空的资产ID/逻辑键 {ref}")
        require(meta.get("asset_id", ident) == ident, f"登记与队列 asset_id 不符 {ref}")
        filename = f"{TYPES[typ]}-{stem}.png"
        require(row.get("filename",filename)==filename and
                meta.get("export_name",filename)==filename, f"图片名称与逻辑键不符 {ref}")
        prompt = row["prompt"]
        require(isinstance(prompt,str) and prompt.strip(), f"提示词为空 {ref}")
        data = {**meta, **row}
        for field in ("originalName", "parent_asset_id", "sub_type"):
            if meta.get(field):
                require(not row.get(field) or row[field] == meta[field], f"{ref} 的 {field} 与登记冲突")
                data[field] = meta[field]
        if meta.get("depends_on"):
            require(isinstance(data.get("depends_on"), list)
                    and all(parent in data["depends_on"] for parent in meta["depends_on"]),
                    f"{ref} 的队列漏掉了登记的父依赖")
        require(not any(item.get("textOnlyFromParentReason") for item in (meta, row)),
                f"PARENT_REFERENCE_BYPASS_FORBIDDEN: {ref} 不能以文字替换已登记的母图")
        legacy_independent = meta.get("asset_kind") == "prop" and meta.get("mode") == "t2i"
        require("depends_on" in data or "parent_asset_id" in data or legacy_independent,
                f"{ref} 缺少依赖记录，独立母版填 depends_on: []")
        portable_fields = (*QUEUE_FIELDS, *DESIGN_FIELDS) if resolve_design else QUEUE_FIELDS
        ordered[ref] = {k: data[k] for k in portable_fields if k in data}
        ordered[ref].update(reference=ref, filename=filename, asset_id=ident, prompt=prompt,
                            depends_on=data.get("depends_on", []), parent=data.get("parent_asset_id"))
        ids[ident] = ref
    require(len({r["filename"].casefold() for r in ordered.values()}) == len(ordered), "图片文件名大小写碰撞")
    missing = uses.keys()-ordered.keys()
    require(not missing, f"分镜引用缺少提示词 {sorted(missing)[:8]}")
    for ref,row in ordered.items():
        deps = row["depends_on"]
        require(isinstance(deps,list) and all(isinstance(v,str) for v in deps) and len(set(deps))==len(deps),
                f"依赖列表格式错误 {ref}")
        parent = row.pop("parent")
        if parent:
            require(parent in ids, f"{ref} 缺少身份/场景母版 {parent}")
            deps = list(dict.fromkeys([ids[parent],*deps]))
        require(set(deps)<=ordered.keys(),f"{ref} 的父依赖不在包内 {list(set(deps)-ordered.keys())}")
        row["depends_on"] = deps
        row["episodes"] = sorted(uses.get(ref, set()))
    # Parent-only masters are real generation tasks. Keep their direct appearances distinct
    # from the episodes which require them as identity/geometry references.
    from graphlib import TopologicalSorter
    order = tuple(TopologicalSorter({ref: r["depends_on"] for ref,r in ordered.items()}).static_order())
    needed = {ref:set(r["episodes"]) for ref,r in ordered.items()}
    for ref in reversed(order):
        for dep in ordered[ref]["depends_on"]:
            needed[dep].update(needed[ref])
    unused = [ref for ref in order if not needed[ref]]
    require(not unused, f"本次范围未使用且没有依赖方的资产 {unused[:8]}")
    for ref,row in ordered.items():
        row["required_for_episodes"] = sorted(needed[ref])
    for row in batch:
        if "episodes" in row:
            actual = ordered[row["reference"]]["episodes"]
            require(isinstance(row["episodes"],list) and row["episodes"]==actual,
                    f"队列记录的出现集数与分镜不符 {row['reference']}，实际为 {actual}")

    portable(list(ordered.values()))
    return [ordered[ref] for ref in order]


def describe(queue):
    assets = []
    prompts_md = ["# 三库生图提示词", ""]
    index = ["# 资产集数索引", ""]
    for category in TYPES:
        prompts_md.extend([f"## {TYPES[category]}", ""])
        index.extend([f"## {TYPES[category]}", ""])
        for row in queue:
            ref = row["reference"]
            if not ref.endswith(category):
                continue
            info = {k:row[k] for k in ("reference","filename","asset_id","depends_on","episodes","required_for_episodes")}
            info["prompt_sha256"] = digest(row["prompt"].encode())
            assets.append(info)
            prompts_md.extend([f"### {ref[:-2]}（{row['filename']}）", f"提示词：{row['prompt']}", ""])
            usage = "、".join(map(str,row["episodes"])) or "仅作为其他资产的母版"
            parents = "、".join(row["depends_on"]) or "独立母版"
            index.append(f"- {ref} ｜ {row['filename']} ｜ 出现集数 {usage}（共出现{len(row['episodes'])}集） ｜ 生图依赖 {parents}")
        index.append("")
    return assets, "\n".join(prompts_md).encode(), "\n".join(index).encode()


def check_prompt_batch(queue, config, *, current_casting=True, check_dependencies=True, legacy_color_warnings=None):
    for row in queue:
        ref = row["reference"]
        if not ref.endswith("CH") or not prompts.is_single_character(
                ref, kind=row.get("asset_kind"), board_layout=row.get("board_layout")):
            continue
        require(row.get("age") not in (None, "") or row.get("age_stage"),
                f"{ref} 缺当前状态的年龄或年龄阶段。查导演登记；原稿未明确可显式登记 age_stage=unknown。")
    report = prompts.check_batch(queue, aesthetic_profile=config["image_aesthetic_profile"],
                                 current_casting=current_casting, check_dependencies=check_dependencies,
                                 legacy_color_audit=legacy_color_warnings is not None)
    if report["status"] != "PASS":
        raise ValueError("生图提示词待定向返修，按行更新导演登记与送模稿后复检：" +
                         json.dumps(report["issues"], ensure_ascii=False))
    if legacy_color_warnings is not None:
        legacy_color_warnings.extend(w for w in report["warnings"] if w["code"] == "COLOR_NAME_PROMPT_CONFLICT")
    if check_dependencies and config.get("asset_medium"):
        from image_craft import compile_prompt, is_panel
        settings = config.get("image_settings") or {}
        require(isinstance(settings, dict), "image_settings 须为项目设置对象")
        purpose = settings.get("panel_transparency_purpose", "")
        require(isinstance(purpose, str), "面板透明用途须写成实际用途说明")
        for row in queue:
            if row["reference"].endswith(("SC", "PR")):
                try:
                    compile_prompt(row, medium=config["asset_medium"],
                                   transparent=bool(purpose.strip()) and is_panel(row))
                except ValueError as exc:
                    raise ValueError(f"{row['reference']} 送模预检失败：{exc}") from exc
    return report


def verify_scene_order(witness, storyboard, source_hash, scope):
    issues = check_source_scene_order(witness, storyboard, source_hash, scope)
    require(not issues, "源场序核验失败：" + "；".join(issues[:8]))


def scene_order_receipt(witness, status):
    rows = witness["episodes"]
    return {"status": status, "numbered_episodes": sum(bool(row["scenes"]) for row in rows),
            "unnumbered_episodes": [row["episode"] for row in rows if not row["scenes"]]}


def check_files(folder, expected_hash=None, *, allow_legacy=False, original=None, for_production=False):
    # Only follow the fixed package layout. The receiving computer never opens paths from project metadata.
    manifest = folder / MANIFEST
    require(folder.resolve()==folder.absolute() and not manifest.is_symlink(), "交接包根目录或清单不能重定向")
    raw = manifest.read_bytes()
    if expected_hash:
        require(digest(raw)==expected_hash.lower(), "文字包与交接回执的 SHA-256 不符")
    info=parse_json(raw)
    legacy = info["schema"] == LEGACY_SCHEMA
    require(not legacy or allow_legacy, "旧文字包缺少原剧本逐镜人物核对。请从原稿补齐 cast_coverage.json，复审后以原包回执重新冻结。")
    previous = info["schema"] == CAST_SCHEMA
    require(info["schema"] in (*ACTION_SCHEMAS, DESIGN_SCHEMA, CAST_SCHEMA, LEGACY_SCHEMA) and info["state"]=="TEXT_READY" and info["image_status"]=="PENDING",
            "不是可接续的文字包")
    base={MD,PROMPTS,INDEX,QUEUE,CONFIG}
    if not legacy:
        base.add(CAST)
    files=info["files"]
    require(isinstance(files,dict) and set(files) in (base,base|{PLAN}),"包文件清单缺项或包含非合同路径")
    actual=set()
    for path in folder.rglob("*"):
        require(not path.is_symlink() and path.resolve()==path.absolute(), "交接目录包含重定向")
        rel=path.relative_to(folder).as_posix()
        if path.is_dir():
            require(rel=="state", f"文字包内出现未知目录 {rel}")
        else:
            actual.add(rel)
    require(actual==set(files)|{MANIFEST}, "包内实际文件与清单不符")
    for path,sha in files.items():
        require(digest((folder/path).read_bytes())==sha, f"文件校验失败 {path}")
    queue=load(folder/QUEUE)
    config=load(folder/CONFIG)
    # Only a read of an older, hash-checked package can report colour conflicts as warnings.
    # Drafts, fresh issuance and production rechecks always use the current blocking policy.
    has_policy = "color_policy" in config
    require(has_policy == ("color_name_prompt" in info["checks"]) and
            (not has_policy or (info["schema"] == SCHEMA and config["color_policy"] == COLOR_POLICY)),
            "色彩核对策略与文字包签发记录不符")
    color_warnings = None if has_policy or for_production else []
    src=info["source"]
    require(isinstance(src["name"], str) and PureWindowsPath(src["name"]).name==src["name"] and
            SHA.fullmatch(src["sha256"]) and config["source_sha256"]==src["sha256"], "剧本指纹不符")
    storyboard=(folder/MD).read_text(encoding="utf-8-sig")
    parts=episode_parts(storyboard)
    require(episodes(config["episodes"])==sorted(parts), "包内范围不符")
    require(lock_config(config, {}, src["sha256"], parts)==config, "包内开工配置缺失或冲突")
    scene_review = "NOT_RECORDED_UNDER_V8"
    if info["schema"] in SCENE_SCHEMAS or original is not None:
        scope = episodes(config["episodes"])
        if original is not None:
            witness = build_source_scene_order(original, src["sha256"], scope, legacy_docx=info["schema"] not in CUT_REVIEW_SCHEMAS)
            if info["schema"] in SCENE_SCHEMAS:
                require(witness == info.get("source_scene_order"), "原剧本的场序证据与冻结记录不符")
        else:
            witness = info.get("source_scene_order")
        verify_scene_order(witness, storyboard, src["sha256"], scope)
        require(sorted(row["episode"] for row in witness["episodes"]) == scope, "源场序证据覆盖集数与冻结范围不符")
        method = "VERIFIED_FROM_ORIGINAL" if original is not None else "VERIFIED_FROM_V8_WITNESS"
        scene_review = scene_order_receipt(witness, method)
    portable(config)
    cast = None if legacy else load(folder/CAST)
    needs_design = previous and any(row["reference"].endswith("CH") and prompts.is_single_character(
        row["reference"], kind=row.get("asset_kind"), board_layout=row.get("board_layout")) for row in queue)
    require(allow_legacy or not needs_design, "旧 V2 文字包缺少角色年龄、造型选择与场合交接证据；从原导演登记补全，以原包回执重新冻结再制图。")
    checked_queue=queue_rows(queue,None,collect_usage(parts),cast=cast,resolve_design=not (previous or legacy))
    if not legacy:
        validate_cast_coverage(cast, storyboard, checked_queue, src["sha256"],
                               check_parent_identities=info["schema"] in IDENTITY_SCHEMAS,
                               strict_parents=info["schema"] in ROUTING_SCHEMAS)
        if info["schema"] in IDENTITY_SCHEMAS:
            check_all_identity_masters(checked_queue)
        if info["schema"] in ACTION_SCHEMAS:
            validate_action_bindings(cast, storyboard, checked_queue, v260=info["schema"] == SCHEMA)
    if info["schema"] in FEATURED_SCHEMAS:
        validate_featured_casting(config, checked_queue, cast)
    check_external_refs(config, queue)
    require({r["reference"]:r for r in checked_queue} == {r["reference"]:r for r in queue},
            "依赖、集数或队列图名与分镜不符")
    require((PLAN in files)==(config["layout_workflow"]=="MD_FIRST_DEMAND_BASED"), "站位计划与开工设置不符")
    if PLAN in files:
        plan=load(folder/PLAN)
        check_plan(plan,(folder/MD).read_bytes(),folder,collect_usage(parts),
                   allow_repeated_scenes=(info["schema"] in SCENE_SCHEMAS or original is not None))
    reviews = checked_reviews(info["reviews"], parts, files[MD], src["sha256"], cast,
                    direction_text=storyboard if info["schema"] in ACTION_SCHEMAS else None,
                    schema=info["schema"], original=original, queue=checked_queue)
    assets, pm, ix = describe(queue)
    require(info["assets"]==assets and pm==(folder/PROMPTS).read_bytes() and ix==(folder/INDEX).read_bytes(),
            "队列、三库提示词、索引或清单不一致")
    checks = {"director":"PASS","prompts":"PASS","independent_review":"PASS"}
    if not legacy:
        checks["cast_coverage"] = "PASS"
    if not (previous or legacy):
        checks["character_design"] = "PASS"
    if info["schema"] in ACTION_SCHEMAS:
        checks["source_asset_bindings"] = "PASS"
    if not (legacy or needs_design):
        check_prompt_batch(checked_queue, config, current_casting=info["schema"] in FEATURED_SCHEMAS,
                           check_dependencies=info["schema"] in ROUTING_SCHEMAS, legacy_color_warnings=color_warnings)
    if info["schema"] in SHOT_SCHEMAS:
        checks["asset_plan_review"] = "PASS"
        require(isinstance(info.get("asset_plan_review"), list), "缺资产预审记录")
        if info["schema"] == SHOT_SCHEMA:
            asset_plan = v5_asset_plan.review_asset_plan(checked_queue, config, storyboard, cast=cast)
            v5_asset_plan.validate_asset_plan_review(asset_plan, info["asset_plan_review"])
        else:
            asset_plan = prompts.review_asset_plan(checked_queue, config, storyboard, cast=cast,
                                                   v240=(info["schema"] in IDENTITY_SCHEMAS), v260=info["schema"] == SCHEMA)
            prompts.validate_asset_plan_review(asset_plan, info["asset_plan_review"])
    if info["schema"] == SCHEMA:
        validate_production(config, checked_queue, cast, legacy_color_warnings=color_warnings)
        checks.update(casting_design="PASS", pilot_plan="PASS", episode_reviews="PASS")
        if has_policy:
            checks["color_name_prompt"] = "PASS"
    else:
        require(config.get("handoff_version") != 12 and "pilot" not in config, "V12 工作稿不能降级接续")
    require(info["checks"] == checks,
            "文字验收未完成")
    state = "LEGACY_CAST_UNVERIFIED" if legacy else "LEGACY_DESIGN_UNVERIFIED" if needs_design else "TEXT_READY"
    receipt = {"schema":info["schema"],"state":state,"image_status":"PENDING","sha256":digest(raw),
            "episodes":len(parts),"base_assets":len(queue),"batch":QUEUE,"config":CONFIG,
            "source_scene_order":scene_review}
    if color_warnings:
        # The B-plan replay also inspects unchanged base rows. Keep one finding per key and cause.
        unique = {}
        for warning in color_warnings:
            unique.setdefault((warning["reference"], warning["detail"]), warning)
        receipt["legacy_color_audit"] = {
            "status": "REVIEW_REQUIRED", "count": len(unique), "warnings": list(unique.values()),
            "reason": "旧包签发时未登记名实色彩核对。验签仅确认历史记录，送模及正式采用前须复核并修正冲突。",
        }
    if info["schema"] in CUT_REVIEW_SCHEMAS:
        receipt["batch_cut_review"] = {"verified_batches": len(reviews), "roles": "DECLARED_SEPARATE",
                                       "source": "VERIFIED_FROM_ORIGINAL" if original is not None else "CHECKED_AT_FREEZE"}
    if info["schema"] == SCHEMA:
        receipt["pilot"] = {"planned": len((config.get("pilot") or {}).get("samples", [])),
                            "status": "PLAN_VERIFIED_NOT_APPROVAL"}
        receipt["batch_cut_review"]["verified_episodes"] = len(parts)
    if info["schema"] == DESIGN_SCHEMA:
        receipt["source_asset_review"] = "NOT_RECORDED_IN_V3"
    if info["schema"] in SHOT_SCHEMAS:
        # Each candidate ID has just been matched once by checked_reviews.
        retained = sum(len(choice["ids"]) for row in reviews for choice in row.get("direction_review", []))
        receipt["shot_review"] = {"candidate_groups": retained, "signed_retained": retained,
                                  "open_groups": 0, "observed_hard_errors": 0}
    else:
        receipt["shot_review"] = "NOT_RECORDED_UNDER_V5"
    if info["schema"] in SHOT_SCHEMAS:
        receipt["asset_plan_review"] = {"reuse_candidates": len(asset_plan["reuse_candidates"]),
                                        "casting_reviews": len(asset_plan["casting_reviews"]),
                                        "open_groups": 0}
    else:
        receipt["asset_plan_review"] = "NOT_RECORDED_UNDER_V5"
    if info["schema"] == SCHEMA:
        receipt["prop_economy"] = asset_plan["prop_economy"]["summary"]
    receipt["extended_review"] = "VERIFIED_UNDER_V6" if info["schema"] in EXTENDED_SCHEMAS else "NOT_RECORDED_UNDER_V6"
    return receipt


def check_plan(plan, body, base, uses, *, allow_repeated_scenes=False):
    for asset in plan["layouts"]:
        require(asset.get("status")=="PENDING" and isinstance(asset.get("prompt"),str) and asset["prompt"].strip()
                and isinstance(asset.get("depends_on"),list) and asset["depends_on"],"每张站位图需待图状态、线稿提示词和实际基础依赖")
        require(not ({"path","sha256","visual_review"} & asset.keys()), "请提供仅文字的站位图计划")
    portable(plan)
    layout.render(body,plan,base,"pending",allow_repeated_scenes=allow_repeated_scenes)
    by_layout={a["layout_id"]:a for a in plan["layouts"]}
    for segment in plan["segments"]:
        if segment["layout_id"]:
            for ref in by_layout[segment["layout_id"]]["depends_on"]:
                require(ref in uses and segment["episode"] in uses[ref], f"{segment['segment_id']} 站位图依赖与本集入画对象不符 {ref}")


def working_queue(args, parts, cast):
    registry = args.registry
    if registry is None:
        registry = next((p for p in (args.config.with_name("asset_context.json"), args.batch.with_name("asset_context.json"))
                         if p.is_file()), None)
    return queue_rows(load(args.batch), load(registry) if registry else None, collect_usage(parts), cast=cast)


def preview_asset_plan(args):
    text = args.storyboard.read_text(encoding="utf-8-sig")
    parts = episode_parts(text)
    cast = load(args.cast_coverage or args.config.with_name("cast_coverage.json"))
    config = issue_config(load(args.config), load(args.choices) if args.choices else {},
                         digest(args.source.read_bytes()), parts)
    queue = working_queue(args, parts, cast)
    validate_featured_casting(config, queue, cast)
    return prompts.review_asset_plan(queue, config, text, cast=cast, v260=ISSUE_SCHEMA == SCHEMA)


def build(args, folder):
    body=args.storyboard.read_bytes()
    source_hash=digest(args.source.read_bytes())
    text=body.decode("utf-8-sig")
    parts=episode_parts(text)
    config=issue_config(load(args.config),load(args.choices) if args.choices else {},source_hash,parts)
    scope = episodes(config["episodes"])
    witness = build_source_scene_order(args.source, source_hash, scope)
    verify_scene_order(witness, text, source_hash, scope)
    cast_path = getattr(args, "cast_coverage", None) or args.config.with_name("cast_coverage.json")
    require(cast_path.is_file(), "缺少导演按原稿登记的 state/cast_coverage.json；先补查出镜人物，再冻结文字包。")
    cast = load(cast_path)
    queue = working_queue(args, parts, cast)
    inspections = quality.inspect_review_sources(text)
    reviews=checked_reviews([load(p) for p in args.review],parts,digest(body),source_hash,cast,
                            direction_text=text, inspections=inspections, original=args.source, issuing=True,
                            schema=ISSUE_SCHEMA, queue=queue)
    layout.validate_source(text, allow_repeated_scenes=True)
    lines,fragments=layout.source_fragments(text)
    for seg in fragments:
        block = "".join(lines[seg["begin"]:seg["end"]])
        duration = re.search(r"(?m)^时长：(\d+)秒\s*$",block)
        require(duration and 4<=int(duration[1])<=config["effective_card_cap"], f"{seg['key']} 超出已确认片长")
        pre=next((l for l in block.splitlines() if l.startswith("前缀：")),"")
        ratio=re.findall(r"(?:9|16)[:：](?:9|16)",pre)
        require(ratio and all(v.replace("：",":")==config["aspect_ratio"] for v in ratio), f"{seg['key']} 成片画幅不符")
    uses=collect_usage(parts)
    payload={MD:body,CONFIG:packed(config)}
    if args.layout_plan:
        require(config["layout_workflow"]=="MD_FIRST_DEMAND_BASED","文字锚点模式禁止接入站位图")
        plan=load(args.layout_plan)
        check_plan(plan,body,args.layout_plan.parent,uses,allow_repeated_scenes=True)
        payload[PLAN]=packed(plan)
    else:
        require(config["layout_workflow"]=="TEXT_ANCHOR", "已启用站位图，须提供导演完成的按需计划（可为零张）")
    validate_cast_coverage(cast, text, queue, source_hash, source_path=args.source, check_parent_identities=True,
                           strict_parents=True)
    check_all_identity_masters(queue)
    validate_action_bindings(cast, text, queue, source_path=args.source, source_sha256=source_hash,
                             v260=ISSUE_SCHEMA == SCHEMA)
    payload[CAST] = packed(cast)
    check_external_refs(config, queue)
    portable(config)
    folder.mkdir()
    (folder/MD).write_bytes(body)
    stats=quality.audit_markdown_file(folder/MD, cap=config["effective_card_cap"], inspections=inspections)
    require(stats["mechanical_status"]=="PASS", "分镜文字审核失败 "+str(stats.get("doc_issues",[])[:4])+" "+str({k:v for k,v in stats.items() if k.endswith("_count") and v}))
    validate_featured_casting(config, queue, cast)
    check_prompt_batch(queue,config)
    if ISSUE_SCHEMA == SCHEMA:
        validate_production(config, queue, cast)
    plan = prompts.review_asset_plan(queue, config, text, cast=cast, v260=ISSUE_SCHEMA == SCHEMA)
    review_path = getattr(args, "asset_review", None)
    if review_path is None:
        default_review = args.config.with_name("asset_plan_review.json")
        if default_review.is_file():
            review_path = default_review
    asset_choices = prompts.validate_asset_plan_review(plan, load(review_path) if review_path else [])
    assets,pm,ix=describe(queue)
    payload.update({PROMPTS:pm,INDEX:ix,QUEUE:packed(queue)})
    for name,data in payload.items():
        if name==MD:
            continue
        (folder/name).parent.mkdir(exist_ok=True)
        (folder/name).write_bytes(data)
    info={"schema":ISSUE_SCHEMA,"state":"TEXT_READY","image_status":"PENDING","source":{"name":args.source.name,"sha256":source_hash},
          "checks":{"director":"PASS","prompts":"PASS","independent_review":"PASS","cast_coverage":"PASS","character_design":"PASS","source_asset_bindings":"PASS","asset_plan_review":"PASS"},"reviews":reviews,
          "source_scene_order":witness, "asset_plan_review":asset_choices, "assets":assets, "files":{name:digest(data) for name,data in payload.items()}}
    if ISSUE_SCHEMA == SCHEMA:
        info["checks"].update(casting_design="PASS", pilot_plan="PASS", episode_reviews="PASS",
                              color_name_prompt="PASS")
    (folder/MANIFEST).write_bytes(packed(info))
    return check_files(folder)


def remove_private_packet(folder, hashes=None):
    """Remove individual transaction-owned text files, preserving unknown entries."""
    plain(folder)
    if not folder.exists():
        return
    allowed={MD, PROMPTS, INDEX, QUEUE, CONFIG, PLAN, CAST, MANIFEST}
    paths=list(folder.rglob("*"))
    for path in paths:
        plain(path)
        rel=path.relative_to(folder).as_posix()
        if path.is_dir():
            require(rel=="state", f"保留未知的事务子目录 {path}")
        else:
            require(rel in allowed, f"保留未知的事务文件 {path}")
            if hashes is not None:
                require(rel in hashes and digest(path.read_bytes())==hashes[rel], f"保留已被修改的事务文件 {path}")
    for path in sorted(paths,key=lambda p:len(p.parts),reverse=True):
        if path.is_dir():
            path.rmdir()
        else:
            path.unlink()
    folder.rmdir()


def recover(output, state):
    marker=state/"text-publish.json"
    if not marker.exists():
        return
    plain(marker)
    saved=load(marker)
    previous,stage=state/"text-previous",state/"text-next"
    plain(previous)
    plain(stage)
    if saved["phase"]=="ready":
        current=check_files(output,allow_legacy=True)["sha256"] if output.exists() else None
        if current==saved["new"]:
            remove_private_packet(previous,saved["old_files"])
        elif current is None and saved["old"] is not None:
            check_files(previous,saved["old"],allow_legacy=True)
            previous.rename(output)
        else:
            require(current==saved["old"] and not previous.exists(), "文字发布检测到外部改动，保留现场")
    else:
        require(saved["phase"]=="building" and not previous.exists(), "未知文字发布状态")
    remove_private_packet(stage)
    marker.unlink()


def freeze(args):
    output=args.output.absolute()
    require(output.resolve()==output,"文字包不得写入重定向目录")
    with locked(output) as state:
        recover(output,state)
        stage=state/"text-next"
        previous=state/"text-previous"
        require(not stage.exists() and not previous.exists(),"文字发布事务目录含有未登记的文件")
        marker=state/"text-publish.json"
        write_json(marker, {"phase":"building"})
        try:
            result=build(args,stage)
            old=check_files(output,allow_legacy=True)["sha256"] if output.exists() else None
            if old!=result["sha256"]:
                if old is not None:
                    require(old==getattr(args,"replace_sha256",None), "修订已冻结文字包须提供上版的 --replace-sha256")
                old_files=load(output/MANIFEST)["files"] if old else {}
                if old:
                    old_files[MANIFEST]=old
                write_json(marker,{"phase":"ready","old":old,"new":result["sha256"],"old_files":old_files})
                if old:
                    output.rename(previous)
                stage.rename(output)
        finally:
            recover(output,state)
        return result


def scope_plan(args) -> dict:
    """Compute runtime, <5s fragments, 180-250m season cutoff candidates, and exact asset slice for an episode range."""
    target = args.target.resolve()
    batch_path = args.batch
    if target.is_dir():
        md_path = target / MD
        if batch_path is None and (target / QUEUE).is_file():
            batch_path = target / QUEUE
    else:
        md_path = target
        if batch_path is None and (target.parent / QUEUE).is_file():
            batch_path = target.parent / QUEUE
    text = md_path.read_text(encoding="utf-8-sig")
    parts = episode_parts(text)
    all_eps = sorted(parts)
    selected_eps = episodes(args.episodes) if args.episodes else all_eps
    require(set(selected_eps) <= set(all_eps), f"所选集数超出分镜现有范围 ({all_eps[0]}..{all_eps[-1]})")
    full_stats = quality.collect_runtime_and_season_stats(text)
    selected_text = "**【标准化剧本】**\n\n" + "\n".join(parts[n] for n in selected_eps)
    sel_stats = quality.collect_runtime_and_season_stats(selected_text)
    report = {
        "storyboard": str(md_path),
        "full_episodes_count": len(all_eps),
        "full_duration_seconds": full_stats["total_duration_seconds"],
        "full_duration_minutes": full_stats["total_duration_minutes"],
        "selected_episodes_count": len(selected_eps),
        "selected_episodes_range": f"{selected_eps[0]}-{selected_eps[-1]}" if selected_eps == list(range(selected_eps[0], selected_eps[-1] + 1)) else selected_eps,
        "selected_duration_seconds": sel_stats["total_duration_seconds"],
        "selected_duration_minutes": sel_stats["total_duration_minutes"],
        "under_5s_fragments_count": sel_stats["under_5s_fragments_count"],
        "under_5s_fragments": sel_stats["under_5s_fragments"],
        "season_cutoff_window_180_250m": full_stats["season_cutoff_window_180_250m"],
    }
    if batch_path and batch_path.is_file():
        queue = load(batch_path)
        by_ref = {r["reference"]: r for r in queue if isinstance(r, dict) and isinstance(r.get("reference"), str)}
        uses = collect_usage({ep: parts[ep] for ep in selected_eps})
        direct_refs = set(uses.keys()) & set(by_ref.keys())
        needed_refs = set(direct_refs)
        stack = list(direct_refs)
        while stack:
            cur = stack.pop()
            for dep in (by_ref.get(cur, {}).get("depends_on") or []):
                if dep in by_ref and dep not in needed_refs:
                    needed_refs.add(dep)
                    stack.append(dep)
        by_kind = {k: sum(1 for r in needed_refs if r.endswith(k)) for k in ("CH", "SC", "PR")}
        report["asset_slice"] = {
            "full_queue_assets": len(by_ref),
            "needed_for_selected_scope": len(needed_refs),
            "direct_md_referenced_in_scope": len(direct_refs),
            "parent_only_masters_in_scope": len(needed_refs - direct_refs),
            "deferred_to_future_season": len(by_ref) - len(needed_refs),
            "needed_by_kind": by_kind,
        }
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_subparsers(dest="mode", required=True)
    make=modes.add_parser("freeze")
    preview = modes.add_parser("asset-plan", help="用与冻结相同的队列和配置列出资产审读候选")
    for mode in (make, preview):
        for key in ("storyboard", "batch", "config", "source"):
            mode.add_argument("--" + key, required=True, type=Path)
        for key in ("choices", "registry", "cast-coverage"):
            mode.add_argument("--" + key, type=Path)
    make.add_argument("--output", required=True, type=Path)
    make.add_argument("--layout-plan", type=Path)
    make.add_argument("--asset-review", type=Path, help="资产取舍记录，默认查找配置旁的 asset_plan_review.json")
    make.add_argument("--review",required=True,type=Path,action="append")
    make.add_argument("--replace-sha256",help="局部返修时精确标识可替换的上一版文字包")
    verify=modes.add_parser("verify")
    verify.add_argument("folder",type=Path)
    verify.add_argument("--expect-sha256")
    verify.add_argument("--inspect-legacy", action="store_true",
                        help="只读查验 V1/V2 历史指纹，缺少出镜或设计证据时不放行生产")
    verify.add_argument("--original", type=Path, help="用同一份原剧本复验场序，并重验 V9 独审的原文摘句")
    scope=modes.add_parser("scope-hash",help="计算一批实际独审集数的分镜正文摘要")
    scope.add_argument("storyboard",type=Path)
    scope.add_argument("episodes",help="如 6-10")
    scope.add_argument("--cast-coverage", type=Path, help="为同一批集数签人物出镜记录摘要")
    splan = modes.add_parser("scope-plan", help="统计全剧/指定集数的精确时长、<5s片段、180-250分钟分季窗口及对应生图资产切片")
    splan.add_argument("target", type=Path, help="已冻结文字包目录或分镜.md")
    splan.add_argument("--episodes", help="可选：评估分季截断后的集数区间，如 1-138")
    splan.add_argument("--batch", type=Path, help="可选：指定 base_image_prompt_batch.json 以统计本季所需资产与可延后资产数")
    args=parser.parse_args(argv)
    try:
        if args.mode=="scope-hash":
            eps=episodes(args.episodes)
            result={"episodes":eps,"storyboard_sha256":scope_hash(episode_parts(args.storyboard.read_text(encoding="utf-8-sig")),eps)}
            if args.cast_coverage:
                result["cast_sha256"] = cast_scope_hash(load(args.cast_coverage), eps)
        elif args.mode=="scope-plan":
            result = scope_plan(args)
        elif args.mode=="asset-plan":
            result = preview_asset_plan(args)
        elif args.mode=="freeze":
            result=freeze(args)
        else:
            result=check_files(args.folder.absolute(),args.expect_sha256,original=args.original,allow_legacy=args.inspect_legacy)
    except AwaitingIndependentReview as err:
        print(json.dumps({"status": "CANDIDATE_AWAITING_INDEPENDENT_REVIEW", "error": str(err)}, ensure_ascii=False),
              file=sys.stderr)
        return 1
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,AttributeError) as err:
        print(json.dumps({"status":"FAIL","error":str(err)},ensure_ascii=False),file=sys.stderr)
        return 1
    print(json.dumps({"status":"PASS",**result},ensure_ascii=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
