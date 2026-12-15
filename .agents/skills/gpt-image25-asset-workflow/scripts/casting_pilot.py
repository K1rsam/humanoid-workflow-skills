"""V12 casting pilots. Keep the signed queue immutable and select from predeclared designs."""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re

from check_base_image_prompts import is_single_character, check_batch
from image_craft import compile_prompt
from image_state import save, job_lock
from validate_records import load, require, text, file_digest, unique_rows, verify_file
from visual_review import validate_visual_review, normalized

PROTOCOL = "humanoid-casting/v12"
ALLOWED = {"prompt", "casting_design", "wardrobe_signature"}
PRIORITY = {"lead": 0, "main": 1, "antagonist": 1, "support": 2, "minor": 3}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def samples(config):
    pilot = config.get("pilot", {})
    require(isinstance(pilot, dict), "pilot 需为对象")
    return unique_rows(pilot.get("samples", []), "id", "试样")


def _single(row):
    return row["reference"].endswith("CH") and row.get("board_layout") not in (
        "animal", "group", "extras", "group_board", "group_reference"
    ) and is_single_character(row["reference"], kind=row.get("asset_kind"), board_layout=row.get("board_layout"))


def _overrides(items):
    result = {}
    for item in items:
        if "alternate" in item:
            result[item["key"]] = item["alternate"]
            result.update(item.get("related", {}))
    return result


def _apply(queue, items):
    overrides = _overrides(items)
    return [{**row, **overrides[row["reference"]]} if row["reference"] in overrides else row for row in queue]


def alternate_queue(queue, config):
    """Use after validate_plan. A/B cannot override identities, ages, references or dependencies."""
    return _apply(queue, samples(config).values())


def validate_plan(queue, config, *, legacy_color_warnings=None):
    rows = unique_rows(queue, "reference", "导演队列")
    single = {k: row for k, row in rows.items() if _single(row)}
    items = samples(config)
    ranks, grouped = {}, defaultdict(list)
    for row in single.values():
        person = row.get("story_character_id")
        tier = row.get("role_tier")
        require(text(person) and tier in PRIORITY and isinstance(row.get("casting_design"), dict),
                f"{row['reference']} 缺少人物、层级或造型设计")
        ranks[person] = min(ranks.get(person, 4), PRIORITY[tier])
    wanted = min(2, len(ranks))
    if not wanted:
        require(not items, "无单人角色时不新增试样")
        return {}
    require(min(6, len(single) + wanted) <= len(items) <= 10, "首批试样需 6–10 张，小剧按实际角色和状态收缩")
    require(len(set(i.casefold() for i in items)) == len(items), "试样编号大小写冲突")
    for name, item in items.items():
        require(re.fullmatch("[a-zA-Z0-9_-]{1,48}", name) and
                not re.fullmatch("con|prn|aux|nul|com[0-9]|lpt[0-9]|preview", name, re.I), "试样编号须可安全用作目录")
        key = item.get("key")
        require(key in single, f"{name} 应指向单人 CH")
        require(set(item) <= {"id", "key", "alternate", "continuation", "related"}, f"{name} 有未登记字段")
        require("alternate" in item or not ({"continuation", "related"} & item.keys()), "仅 B 方案可登记联动")
        grouped[key].append(item)
    pairs = set()
    for key, group in grouped.items():
        alt = [item for item in group if "alternate" in item]
        require(len(group) == len(alt) + 1 and len(alt) <= 1, f"{key} 需一个 A 和至多一个 B")
        if not alt:
            continue
        item = alt[0]
        row = rows[key]
        person = row["story_character_id"]
        require(person not in pairs, "两个 A/B 组须分属不同核心人物")
        require(not any(p.endswith("CH") for p in row.get("depends_on", [])), f"{key} A/B 必须先选身份母版")
        pairs.add(person)
        related = item.get("related", {})
        require(isinstance(related, dict) and key not in related, "联动换装键冲突")
        for ref, override in _overrides([item]).items():
            require(ref in single and single[ref]["story_character_id"] == person,
                    f"{key} 不能更换其他人物设计 {ref}")
            require(isinstance(override, dict) and {"prompt", "casting_design"} <= set(override) <= ALLOWED,
                    f"{ref} B 方案仅可替换提示词、造型和衣装摘要")
            changed = {**single[ref], **override}
            require(isinstance(changed["casting_design"], dict), f"{ref} 缺 B 方案设计")
            require(changed["casting_design"].get("reference_studies") is not None, f"{ref} 缺参考研读")
            prompt = compile_prompt(changed, medium=config["asset_medium"])
            result = check_batch([{**changed, "prompt": prompt}], check_dependencies=False,
                                 aesthetic_profile=config.get("image_aesthetic_profile", "project"),
                                 legacy_color_audit=legacy_color_warnings is not None)
            require(result["status"] == "PASS", f"{ref} B 方案问题 {result['issues'][:3]}")
            if legacy_color_warnings is not None:
                legacy_color_warnings.extend(dict(w, sample_id=item["id"]) for w in result["warnings"]
                                             if w["code"] == "COLOR_NAME_PROMPT_CONFLICT")
        before, after = row["casting_design"], item["alternate"]["casting_design"]
        continuation = item.get("continuation", False)
        require(isinstance(continuation, bool), "continuation 须为布尔值")
        if continuation:
            require(row.get("reference_assets") and before["casting"] == after["casting"],
                    f"{key} 续季须使用登记的人物输入并保持选角")
        else:
            require(normalized(before["casting"]) != normalized(after["casting"]), f"{key} A/B 需要不同选角")
        require(all(normalized(before[field]) != normalized(after[field]) for field in ("hair", "wardrobe")),
                f"{key} A/B 需要不同妆发和穿搭")
    require(sorted(ranks[p] for p in pairs) == sorted(ranks.values())[:wanted], "优先给两位核心人物安排 A/B")
    return items


def _anchor(queue, config):
    # Normal changes to unconnected props and costumes do not revoke an approved pilot.
    items = samples(config)
    keys = {item["key"] for item in items.values()}
    fields = ("project_title", "source_sha256", "asset_medium", "image_aesthetic_profile",
              "aesthetic_direction")
    sample_rows = {r["reference"]: r for r in queue if r["reference"] in keys}
    external = {ref for row in sample_rows.values() for ref in row.get("reference_assets", [])}
    return digest([{field: config.get(field) for field in fields}, sample_rows,
                   [{k: v for k, v in item.items() if k != "related"} for item in items.values()],
                   {r["id"]: r["sha256"] for r in config.get("reference_assets", []) if r["id"] in external}])


def read_inputs(args):
    """Do not silently downgrade a signed package or a resumed production."""
    queue = load(args.batch)
    default = args.batch.with_name("project_config.json")
    path = args.config or default
    config = load(path) if args.config or path.is_file() else {}
    handoff = args.batch.parent.parent / "handoff.json"
    signed = load(handoff) if args.batch.parent.name == "state" and handoff.is_file() else {}
    active = args.work_dir and (args.work_dir / "pilot" / "v12.json").exists()
    v12 = (config.get("handoff_version") == 12 or "pilot" in config or active
           or getattr(args, "pilot_id", None) is not None or any("casting_design" in r for r in queue)
           or signed.get("schema") == "humanoid-text-handoff/v12"
           or (args.config and default.is_file() and load(default).get("handoff_version") == 12))
    if v12:
        require(config.get("handoff_version") == 12, "V12 请使用已冻结的 project_config.json，禁止回退")
        if signed:
            require(signed.get("schema") == "humanoid-text-handoff/v12"
                    and signed["files"]["state/project_config.json"] == file_digest(path)
                    and signed["files"]["state/base_image_prompt_batch.json"] == file_digest(args.batch),
                    "签收包配置或导演队列已被改写，请重新核对")
        validate_plan(queue, config)
        if not signed:
            _validate_cast(queue, config)
            _validate_cast(alternate_queue(queue, config), config)
    return queue, config


def _validate_cast(queue, config):
    import sys
    one_click = str(Path(__file__).resolve().parents[2] / "humanoid-one-click" / "scripts")
    if one_click not in sys.path:
        sys.path.insert(0, one_click)
    from featured_casting import validate_casting_v12
    validate_casting_v12(config, queue)


def _receipt_path(root, key):
    return root / "receipts" / (digest([key, False]) + ".json")


def _candidate(root, sample, row, config, *, full):
    name, key = sample["id"], sample["key"]
    folder = root / "pilot" / name
    receipt = load(_receipt_path(folder, key))
    job = load(folder / "jobs" / _receipt_path(folder, key).name)
    require(receipt == job and job.get("status") == "completed" and not job.get("candidate_review"),
            f"{name} 最新任务尚未通过尺寸、透明度或请求检查")
    require(receipt["key"] == key and receipt.get("pilot_id") == name and not receipt.get("pair_q")
            and re.fullmatch("[a-f0-9]{64}", receipt["job_key"]), "试样回执身份不符")
    require(receipt["prompt_sha256"] == hashlib.sha256(
        compile_prompt(row, medium=config["asset_medium"]).encode()).hexdigest(), f"{name} 送模文案变更")
    parents = receipt["parent_sha256s"]
    require(set(parents) == set(row.get("depends_on", [])), f"{name} 试样缺少母图")
    registered = {ref["id"]: ref["sha256"] for ref in config.get("reference_assets", [])}
    expected = set(parents.values()) | {registered[ref] for ref in row.get("reference_assets", [])}
    require(set(receipt["reference_sha256s"]) == expected and receipt["mode"] == ("i2i" if expected else "t2i"),
            f"{name} 实际参考图与登记不一致")
    path = folder / "candidates" / (receipt["job_key"] + ".png")
    verify_file({"path": str(path), "sha256": receipt["sha256"]}, root, image=full)
    return {**receipt, "output": str(path)}


def _packet(queue, config, root, *, full=True):
    rows = unique_rows(queue, "reference", "导演队列")
    candidates = {}
    seen = set()
    for name, item in samples(config).items():
        row = {**rows[item["key"]], **item.get("alternate", {})}
        receipt = _candidate(root, item, row, config, full=full)
        require(receipt["sha256"] not in seen, f"{name} 试样图与其他方案完全重复")
        seen.add(receipt["sha256"])
        candidates[name] = receipt
    return candidates


def _validate_decision(queue, config, packet, decision):
    rows = unique_rows(queue, "reference", "导演队列")
    items = samples(config)
    require(decision.get("plan_sha256") == _anchor(queue, config), "角色试样方案、剧本或风格已改变，重审相关人物")
    require(text(decision.get("user_confirmation")) and decision.get("confirmed") is True,
            "请在用户看过试样并明确选定后记录确认原文")
    reviews = decision.get("reviews")
    require(isinstance(reviews, dict) and set(reviews) == set(items), "须逐张内审全部试样")
    seen = set()
    for name, item in items.items():
        row = {**rows[item["key"]], **item.get("alternate", {})}
        observations = validate_visual_review(reviews[name], packet[name]["sha256"], row=row, pilot=True)
        require(observations not in seen, "试样不能整组套用相同评语")
        seen.add(observations)
    choices = decision.get("selected")
    pairs = {i["key"] for i in items.values() if "alternate" in i}
    require(isinstance(choices, dict) and pairs <= set(choices), "请为每个核心人物选定一个 A 或 B")
    require(all(name in items and items[name]["key"] == key for key, name in choices.items()),
            "选定的试样与正式键不匹配")
    effective = _apply(queue, [items[name] for name in choices.values()])
    # Two B variants may be individually valid yet conflict in a mixed A/B cast.
    _validate_cast(effective, config)
    updated = unique_rows(effective, "reference", "入选队列")
    for key, name in choices.items():
        chosen = packet[name]
        require(chosen["prompt_sha256"] == hashlib.sha256(
            compile_prompt(updated[key], medium=config["asset_medium"]).encode()).hexdigest(),
            f"{key} 与入选方案不符，请勿采用旧造型试样")
        for parent, sha in chosen["parent_sha256s"].items():
            require(parent in choices and packet[choices[parent]]["sha256"] == sha,
                    f"{key} 使用了未入选的母图，请勿采用此试样")
    return effective


def _identity(packet):
    return {name: {k: row[k] for k in ("key", "job_key", "sha256", "prompt_sha256",
                                       "parent_sha256s", "reference_sha256s")} for name, row in packet.items()}


def _check_manifest(manifest_path, queue, approval, *, final):
    assets = load(manifest_path)["assets"]
    by_id = unique_rows(assets, "asset_id", "采用清单")
    rows = unique_rows(queue, "reference", "正式队列")
    choices = approval["selected"]
    # An unsuccessful option cannot be imported later under a different name.
    reserved = {entry["sha256"]: name for name, entry in approval["samples"].items()}
    for asset in assets:
        sha = (asset.get("final_image") or {}).get("sha256")
        if sha in reserved and asset.get("status") in {"approved", "exported"}:
            name = reserved[sha]
            key = approval["samples"][name]["key"]
            require(choices.get(key) == name and rows[key].get("asset_id", key) == asset["asset_id"],
                    f"未入选试样不可进入正式库 {name}")
    for key, name in choices.items():
        entry = by_id.get(rows[key].get("asset_id", key), {})
        if final or entry.get("status") in {"approved", "exported"}:
            require(entry.get("status") in {"approved", "exported"}
                    and entry["final_image"]["sha256"] == approval["samples"][name]["sha256"],
                    f"核心试样已变化或未采用，需重新核对 {key}")
            if final:
                verify_file(entry["final_image"], Path(manifest_path).parent, image=True)


def _approved(queue, config, root, manifest_path=None, *, final=False):
    approval_path = root / "pilot" / "approval.json"
    require(approval_path.is_file(), "PILOT_APPROVAL_REQUIRED 先完成试样实审，由用户一次确认后再批量制图")
    approval = load(approval_path)
    require(approval.get("schema") == PROTOCOL and approval.get("binding") ==
            digest({k: v for k, v in approval.items() if k != "binding"}), "试样确认记录被改写")
    packet = _packet(queue, config, root, full=final)
    require(approval.get("samples") == _identity(packet), "确认后的试样已变更，请复核")
    if final:
        effective = _validate_decision(queue, config, packet, approval)
    else:
        require(approval.get("plan_sha256") == _anchor(queue, config), "核心造型或项目风格已变，需复核")
        items = samples(config)
        effective = _apply(queue, [items[i] for i in approval["selected"].values()])
    for key, name in approval["selected"].items():
        promoted = load(_receipt_path(root, key))
        require(_identity({name: promoted})[name] == approval["samples"][name], f"采用回执与试样不符 {key}")
    if manifest_path:
        _check_manifest(manifest_path, effective, approval, final=final)
    return effective, {key: packet[name] for key, name in approval["selected"].items()}


def verify_pilot(queue, config, work_dir, manifest_path=None, *, final=True):
    """Final delivery verifies the original reviewed bytes, choice and adopted outputs."""
    if not validate_plan(queue, config):
        return queue
    require(work_dir, "V12 交付需给出本剧制图工作目录")
    return _approved(queue, config, Path(work_dir).resolve(), manifest_path, final=final)[0]


def _sample_lock(root, item):
    return job_lock(root / "pilot" / item["id"] / "jobs" / _receipt_path(root, item["key"]).with_suffix(".lock").name)


def approve(queue, config, work_dir, decision):
    """Publish only user-selected receipts. Approval is the last atomic write and may be resumed."""
    root = Path(work_dir).resolve()
    items = validate_plan(queue, config)
    require(items, "无须人物试样")
    with ExitStack() as locks:
        locks.enter_context(job_lock(root / "pilot" / "selection.lock"))
        for sample in items.values():
            locks.enter_context(_sample_lock(root, sample))
        packet = _packet(queue, config, root)
        _validate_decision(queue, config, packet, decision)
        approval = {k: decision[k] for k in ("confirmed", "user_confirmation", "plan_sha256", "selected", "reviews")}
        approval.update(schema=PROTOCOL, samples=_identity(packet))
        approval["binding"] = digest(approval)
        for key, name in approval["selected"].items():
            path = _receipt_path(root, key)
            if path.exists():
                require(load(path).get("pilot_id"), f"存在正式任务，请核实后再选定 {key}")
            save(path, packet[name])
        save(root / "pilot" / "approval.json", approval)
        return approval


def prepare_preview(queue, config, work_dir):
    """Produce an unconfirmed review form. Never fill in visual observations for the reviewer."""
    from pilot_preview import build_preview
    root = Path(work_dir).resolve()
    items = validate_plan(queue, config)
    require(items, "当前剧本无需人物试样")
    packet = _packet(queue, config, root)
    rows = unique_rows(queue, "reference", "导演队列")
    decision = dict(plan_sha256=_anchor(queue, config), confirmed=False, user_confirmation="",
                    selected={}, reviews={})
    for name, item in items.items():
        row = {**rows[item["key"]], **item.get("alternate", {})}
        design = row["casting_design"]
        review = dict(sha256=packet[name]["sha256"], keep=design["keep"], change=design["change"])
        for field in ("thumbnail", "native", "cast", "continuity", "layout"):
            review[field] = dict(status="pending", location="", observation="")
        decision["reviews"][name] = review
    review_form = root / "pilot" / ("review-" + digest(decision)[:16] + ".json")
    if not review_form.exists():
        save(review_form, decision)
    return dict(review_form=str(review_form), pages=build_preview(packet, root),
                originals={name: entry["output"] for name, entry in packet.items()})


def route_context(args, queue, config):
    """Separate provisional A/B requests from confirmed production jobs."""
    items = samples(config)
    root = args.work_dir.resolve() if args.work_dir else None
    if args.execute:
        require(root, "执行须指定项目独享 --work-dir")
        project = {k: config.get(k) for k in ("project_title", "source_sha256", "handoff_version")}
        marker = root / "pilot" / "v12.json"
        with job_lock(marker.with_suffix(".lock")):
            if marker.exists():
                require(load(marker) == project, "同一工作目录不能混入其他项目")
            else:
                save(marker, project)
    if args.pilot_id:
        item = items.get(args.pilot_id)
        require(item and item["key"] == args.key and not args.pair_q, "试样需匹配已登记的 CH 和试样编号")
        if args.manifest:
            require(root and args.manifest.resolve().is_relative_to(root / "pilot"),
                    "试样只能使用 pilot/ 下的隔离清单")
            # A provisional derivative must actually use its matching trial parent,
            # not a similarly named board from a previous season or rejected variant.
            row = unique_rows(queue, "reference", "导演试样")
            manifest = unique_rows(load(args.manifest)["assets"], "asset_id", "试样母图")
            for dep in row[args.key].get("depends_on", []):
                source = next((i for i in items.values() if i["key"] == dep and "alternate" not in i), None)
                if source:
                    rec = _candidate(root, source, row[dep], config, full=True)
                    asset = manifest.get(row[dep].get("asset_id", dep), {})
                    require((asset.get("final_image") or {}).get("sha256") == rec["sha256"],
                            f"换装试样须对应本次 A 方案母图 {dep}")
        return _apply(queue, [item]), None
    if items:
        if not args.execute and not (root and (root / "pilot" / "approval.json").is_file()):
            return queue, None
        queue, winners = _approved(queue, config, root, args.manifest)
        if args.key in winners and not args.pair_q:
            require(args.revision == 1, "入选的造型需走 --pilot-id 返修并重新确认相关试样")
            return queue, winners[args.key]
    return queue, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "approve", "verify"])
    parser.add_argument("batch", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--decision", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    try:
        queue, config = read_inputs(args)
        require(config.get("handoff_version") == 12, "试样仅用于 V12")
        if args.action == "preview":
            result = prepare_preview(queue, config, args.work_dir)
        elif args.action == "approve":
            require(args.decision, "请提供已实审且由用户选定的 --decision")
            approval = approve(queue, config, args.work_dir, load(args.decision))
            result = dict(status="approved", selected=approval["selected"])
        else:
            verify_pilot(queue, config, args.work_dir, args.manifest)
            result = dict(status="verified")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, KeyError, TypeError, ValueError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
