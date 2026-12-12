"""Read-only checks, reference-key normalization, and execution-receipt audits for native or API image calls."""
from pathlib import Path
import json
import re

from check_base_image_prompts import SELECTED, check_batch, dependency_issues, is_single_character, state_overrides_figure
from validate_records import (RecordError, body_parents, file_digest, load, observed_parent_boards,
                              require, resolved, unique_rows, validate_quality, verify_cast_age, verify_file)

REF_ARG_KEYS = ("referenced_image_paths", "image", "images")


def extract_reference_paths(args, key):
    present = [k for k in REF_ARG_KEYS if k in args and args[k] is not None]
    require(bool(present), f"明确传入实际参考图列表，须含已采用母版 {key}")
    chosen = args[present[0]]
    paths = [chosen] if isinstance(chosen, str) else chosen
    require(isinstance(paths, list) and paths and all(isinstance(v, str) and v.strip() for v in paths),
            f"送模参考列表须给出可读取的本机文件 {key}")
    # If both referenced_image_paths and image are present (normalized spec), ensure they agree.
    for other_key in present[1:]:
        other = args[other_key]
        other_list = [other] if isinstance(other, str) else other
        require(other_list == paths, f"送模参考字段 {present[0]} 与 {other_key} 不一致 {key}")
    return paths


def normalize_submissions(submissions, base_dir=None):
    """Mirror referenced_image_paths and image so no API/native runner silently drops references and falls back to T2I."""
    require(isinstance(submissions, list) and submissions, "待规范化的送模批次为空")
    normalized = []
    for item in submissions:
        require(isinstance(item, dict) and isinstance(item.get("key"), str), "送模项缺少 key")
        row = dict(item)
        args = dict(row.get("imagegenArgs") or {})
        present = [k for k in REF_ARG_KEYS if k in args and args[k] is not None]
        if present:
            paths = extract_reference_paths(args, row["key"])
            if base_dir is not None:
                paths = [str(resolved(p, base_dir).resolve()) for p in paths]
            args["referenced_image_paths"] = list(paths)
            args["image"] = list(paths)
            args.pop("images", None)
        row["imagegenArgs"] = args
        normalized.append(row)
    return normalized


def _complete_queue(queue):
    batch = unique_rows(queue, "reference", "导演队列")
    problems = dependency_issues(queue)
    if problems:
        raise RecordError(json.dumps(problems[:8], ensure_ascii=False))
    return batch


def _approved_parents(batch, key, assets, base, verified):
    require(key in batch, f"提交键不在导演队列 {key}")
    parents = {}
    for dep in batch[key].get("depends_on", []):
        if dep not in verified:
            row = batch[dep]
            asset = assets.get(row.get("asset_id", dep))
            require(asset and asset.get("status") in {"approved", "exported"},
                    f"缺少已采用的母图 {dep}，暂缓提交 {key}")
            if row.get("filename") and asset.get("export_name"):
                require(row["filename"] == asset["export_name"], f"母图名称与签收队列不符 {dep}")
            if dep.endswith("CH") and "bindings" in asset and is_single_character(
                    dep, kind=row.get("asset_kind"), board_layout=row.get("board_layout")):
                bindings = asset["bindings"]
                require(isinstance(bindings, list) and len(bindings) == 1 and isinstance(bindings[0], dict),
                        f"单人母图需唯一身份绑定 {dep}")
                binding = bindings[0]
                require(not row.get("identity_id") or row["identity_id"] == binding.get("identity_id"),
                        f"母图 identity_id 与人物登记不符 {dep}")
                require(binding.get("age_stage"), f"母图缺年龄阶段 {dep}")
                verify_cast_age(row, binding, dep)
            final = asset.get("final_image")
            path = verify_file(final, base, image=True).resolve()
            verified[dep] = (path, final["sha256"])
        parents[dep] = verified[dep]
    return parents


def approved_parent_paths(queue, key, manifest_path):
    """Resolve every direct parent from approved files, preserving director order."""
    batch = _complete_queue(queue)
    assets = unique_rows(load(manifest_path)["assets"], "asset_id", "制图清单") if manifest_path else {}
    base = Path(manifest_path).parent if manifest_path else Path.cwd()
    return [path for path, _ in _approved_parents(batch, key, assets, base, {}).values()]


def _parent_digests(batch, key, paths, assets, manifest_base, verified, hashed):
    if not batch[key].get("depends_on"):
        return {}
    for path in paths:
        require(path.is_file(), f"送模参考图文件不存在 {key}: {path}")
        if path not in hashed:
            hashed[path] = file_digest(path)
    if manifest_base is not None:
        approved = _approved_parents(batch, key, assets, manifest_base, verified)
        expected = {dep: digest for dep, (_, digest) in approved.items()}
        sent = {hashed[path] for path in paths}
        missing = [dep for dep, digest in expected.items() if digest not in sent]
        require(not missing, f"送模参考图缺少已采用的母版整图 {missing}，请核对 {key}")
        return expected

    # Old standalone drafts have no manifest. Bind every expected filename and decode its actual bytes.
    require("required_for_episodes" not in batch[key], f"签收队列的衍生提交须给出采用清单 {key}")
    by_name = {path.name: path for path in paths}
    expected = {}
    for dep in batch[key]["depends_on"]:
        name = _parent_filename(batch, dep)
        require(name in by_name, f"缺少父图 {name}，名称不同须提供采用清单核验 {key}")
        path = by_name[name]
        verify_file({"path": str(path), "sha256": hashed[path]}, path.parent, image=True)
        expected[dep] = hashed[path]
    return expected


def _parent_filename(batch, dep):
    label = {"CH": "角色", "SC": "场景", "PR": "道具"}.get(dep[-2:])
    return batch[dep].get("filename") or f"{label}-{dep[:-2]}.png"


def validate_parent_inputs(queue, key, references, *, manifest_path=None):
    """Check an already prepared call's real local inputs against the full director queue."""
    batch = _complete_queue(queue)
    require(key in batch, f"提交键不在导演队列 {key}")
    assets = unique_rows(load(manifest_path)["assets"], "asset_id", "制图清单") if manifest_path else {}
    base = Path(manifest_path).parent if manifest_path else None
    return _parent_digests(batch, key, [Path(p).resolve() for p in references], assets, base, {}, {})


def check_submissions(queue, submission_path, manifest_path, aesthetic_profile, *, allow_bundled_props=False,
                      current_casting=True, submissions=None):
    batch = _complete_queue(queue)
    require((submission_path is None) != (submissions is None), "送模批次须提供一个文件或内存列表")
    base = Path(submission_path).parent if submission_path is not None else Path.cwd()
    requests = unique_rows(load(submission_path) if submission_path is not None else submissions, "key", "待提交批次")
    require(requests, "实际送模批次为空")
    manifest = characters = assets = None
    if manifest_path:
        manifest_path = Path(manifest_path)
        manifest = load(manifest_path)
        characters = unique_rows(manifest.get("characters", []), "character_id", "采用角色")
        assets = unique_rows(manifest["assets"], "asset_id", "制图清单")

    rows, hashed, approved_sources = [], {}, {}
    verified, parent_hashes = {}, {}
    for key, request in requests.items():
        require(key in batch, f"提交键不在导演队列 {key}")
        row = batch[key]
        args = request.get("imagegenArgs")
        require(isinstance(args, dict) and isinstance(args.get("prompt"), str) and args["prompt"].strip(),
                f"缺少实际送模 prompt {key}")
        rows.append(dict(row, prompt=args["prompt"]))
        deps = row.get("depends_on") or []
        if deps:
            for source in (request, args):
                require(not source.get("textOnlyFromParentReason")
                        and str(source.get("mode", "")).lower() not in {"t2i", "text_to_image", "generations"},
                        f"PARENT_REFERENCE_BYPASS_FORBIDDEN: {key} 已声明父图")
            paths = [resolved(value, base).resolve() for value in extract_reference_paths(args, key)]
            parent_hashes[key] = _parent_digests(batch, key, paths, assets,
                                                 manifest_path.parent if manifest_path else None, verified, hashed)
        else:
            parent_hashes[key] = {}
        if row.get("casting_design") and deps:
            from validate_records import validate_reviewed_parent
            require(manifest_path, f"{key} 需逐项核实母图验收")
            for dep in deps:
                validate_reviewed_parent(manifest, manifest_path.parent, batch[dep])
        if not current_casting or row.get("figure_profile") != SELECTED or (
                row.get("casting_design") and state_overrides_figure(row)):
            continue
        parents = body_parents(row, batch)
        if not parents:
            continue
        require(manifest_path, f"换装提交须核对同人同龄的已采用身形母版 {key}")
        source_keys = tuple(p["reference"] for p in parents)
        if source_keys not in approved_sources:
            allowed = set()
            for asset in observed_parent_boards(parents, assets, characters, manifest_path.parent):
                review_path = resolved(asset["quality_record"], manifest_path.parent)
                review = load(review_path)
                require(review["project_id"] == manifest["project_id"] and review["asset_id"] == asset["asset_id"]
                        and review["bindings"] == asset["bindings"], "母版实审记录与身份不符")
                validate_quality(review, review_path.parent)
                allowed.add(asset["final_image"]["sha256"])
            approved_sources[source_keys] = allowed
        allowed = approved_sources[source_keys]
        require(allowed, f"等待本人的正侧身母版实图采用后再出换装 {key}")
        digests = {hashed[path] for path in paths}
        require(bool(allowed & digests), f"参考图缺少本人同龄、正侧身已验的母版整图；仅两张脸或文字描述不足 {key}")
    result = check_batch(rows, allow_bundled_props=allow_bundled_props, aesthetic_profile=aesthetic_profile,
                         current_casting=current_casting, check_dependencies=False)
    result["parent_sha256s_by_key"] = parent_hashes
    return result


def _iter_receipt_entries(receipts_source: Path) -> list[dict]:
    if receipts_source.is_dir():
        entries = []
        for p in sorted(receipts_source.rglob("*.json")):
            data = load(p)
            if isinstance(data, list):
                entries.extend(x for x in data if isinstance(x, dict))
            elif isinstance(data, dict):
                for list_key in ("results", "tasks", "items", "receipts"):
                    if isinstance(data.get(list_key), list):
                        entries.extend(x for x in data[list_key] if isinstance(x, dict))
                        break
                else:
                    entries.append(data)
        return entries
    if receipts_source.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in receipts_source.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    data = load(receipts_source)
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for list_key in ("results", "tasks", "items", "receipts"):
            if isinstance(data.get(list_key), list):
                return [x for x in data[list_key] if isinstance(x, dict)]
        return [data]
    raise RecordError(f"无法解析生图执行回执 {receipts_source}")


def verify_execution_receipts(queue, receipts_path: Path, *, require_all_derived: bool = False,
                              manifest_path=None) -> dict:
    """Verify from actual API/runner execution receipts that depends_on assets NEVER ran as pure T2I."""
    batch = _complete_queue(queue)
    verified = {}
    assets = unique_rows(load(manifest_path)["assets"], "asset_id", "制图清单") if manifest_path else {}
    by_filename = {r.get("filename", ""): ref for ref, r in batch.items() if r.get("filename")}
    by_asset_id = {r.get("asset_id", ref): ref for ref, r in batch.items()}
    entries = _iter_receipt_entries(Path(receipts_path))
    require(entries, f"生图执行回执为空 {receipts_path}")

    checked_derived = set()
    total_matched = 0
    for entry in entries:
        raw_key = (entry.get("key") or entry.get("reference") or entry.get("asset_id")
                   or entry.get("filename") or entry.get("export_name") or "")
        if not isinstance(raw_key, str) or not raw_key.strip():
            out_path = entry.get("output") or entry.get("output_path") or entry.get("path")
            raw_key = Path(out_path).name if isinstance(out_path, str) and out_path else ""
        ref = (raw_key if raw_key in batch else by_asset_id.get(raw_key)
               or by_filename.get(raw_key) or by_filename.get(Path(raw_key).name))
        if not ref:
            continue
        total_matched += 1
        row = batch[ref]
        deps = row.get("depends_on") or []
        if not deps:
            continue
        endpoint = str(entry.get("endpoint") or entry.get("api_endpoint") or "").split("?")[0].rstrip("/").lower()
        mode = str(entry.get("mode") or entry.get("task_type") or "").lower()
        if endpoint.endswith("/images/generations") or mode in {"t2i", "text_to_image", "generations"}:
            raise RecordError(
                f"DERIVED_ASSET_RAN_AS_T2I: {ref} 声明了 depends_on={deps}，但执行回执显示走纯文生图 "
                f"(endpoint={endpoint or mode})，未锁母版会导致换装变脸/空间漂移"
            )
        status = str(entry.get("status") or entry.get("state") or "").lower()
        require(not status or status in {"complete", "completed", "ok", "success", "succeeded", "saved", "done"},
                f"DERIVED_ASSET_NOT_COMPLETED: {ref} ({status})")
        actual = entry.get("reference_sha256s")
        parents = entry.get("parent_sha256s")
        if parents is not None:
            require(status and (mode in {"i2i", "image_to_image", "edits"} or endpoint.endswith("/images/edits")),
                    f"DERIVED_ASSET_MODE_UNVERIFIED: {ref} 缺少已完成的图生图证据")
        if manifest_path:
            approved = _approved_parents(batch, ref, assets, Path(manifest_path).parent, verified)
            expected = {dep: digest for dep, (_, digest) in approved.items()}
            require(parents is None or parents == expected, f"DERIVED_ASSET_PARENT_HASH_MISMATCH: {ref}")
            parents = expected
        if parents is not None:
            require(isinstance(parents, dict) and set(parents) == set(deps)
                    and isinstance(actual, list) and all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h)
                                                         for h in actual)
                    and all(digest in actual for digest in parents.values()),
                    f"DERIVED_ASSET_PARENT_HASH_MISMATCH: {ref} 实际图生图引用须覆盖所有母图")
        else:
            # Older run-result files retained filenames but no source digests.
            filenames = set()
            for arg in ("references", *REF_ARG_KEYS, "input_images"):
                values = entry.get(arg)
                if isinstance(values, str):
                    values = [values]
                if isinstance(values, list):
                    filenames.update(Path(p).name for p in values if isinstance(p, str) and p.strip())
            require(filenames, f"DERIVED_ASSET_MISSING_REFERENCE_RECEIPT: {ref} 缺少实际送模图片")
            for dep in deps:
                name = _parent_filename(batch, dep)
                require(name in filenames, f"DERIVED_ASSET_PARENT_MISMATCH: {ref} 缺少 {name}")
        checked_derived.add(ref)

    require(total_matched, "回执未匹配任何导演队列资产，请核对任务或文件名")
    if require_all_derived:
        expected_derived = {ref for ref, r in batch.items() if r.get("depends_on")}
        missing = sorted(expected_derived - checked_derived)
        require(not missing, f"以下衍生资产缺少图生图执行回执 ({len(missing)}): {missing[:10]}")
    return {
        "receipts_matched": total_matched,
        "derived_receipts_verified": len(checked_derived),
        "status": "RECEIPTS_VERIFIED",
    }
