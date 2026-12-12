"""Join V12 casting choices, submitted image requests and adopted bytes. No provider calls."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path

from validate_records import load, require, unique_rows, file_digest, resolved
from image_craft import compile_prompt, is_panel
from submission_checks import _iter_receipt_entries


def production_root(manifest_path, receipts_path=None, work_dir=None):
    if work_dir:
        return Path(work_dir)
    if receipts_path and Path(receipts_path).name == "receipts":
        return Path(receipts_path).parent
    base = Path(manifest_path).parent
    return (base.parent if base.name == "state" else base) / "image-production"


def reviewed_queue(folder, manifest_path, receipts_path=None, work_dir=None):
    """Called after the portable package and its manifest have been verified."""
    import text_handoff as handoff
    from casting_pilot import verify_pilot
    from featured_casting import validate_casting_v12
    root = production_root(manifest_path, receipts_path, work_dir)
    folder = Path(folder)
    config = load(folder / handoff.CONFIG)
    require(load(manifest_path).get("text_handoff_sha256") == file_digest(folder / handoff.MANIFEST),
            "V12 采用清单未绑定当前文字包")
    result = verify_pilot(load(folder / handoff.QUEUE), config, root, manifest_path=manifest_path)
    handoff.check_external_refs(config, result)
    handoff.check_prompt_batch(result, config)
    validate_casting_v12(config, result, load(folder / handoff.CAST))
    return result


def _verified_processing(entry, final_sha, base):
    """A processed output may differ from the transport bytes. Require both endpoints."""
    raw = entry.get("sha256")
    if raw == final_sha:
        return
    proof = entry.get("processing")
    require(isinstance(proof, dict) and proof.get("input_sha256") == raw
            and proof.get("output_sha256") == final_sha and str(proof.get("operation") or "").strip()
            and proof.get("inspected") is True, "缺少候选到采用图的处理与复核证据")
    require(file_digest(resolved(proof["input_path"], base)) == raw, "处理前候选图哈希已变")


def check_reuse_source(record_path, expected_sha):
    source = load(record_path)
    require(source.get("passed") is True and source.get("inspection_level") in ("image", "video")
            and any(image.get("sha256") == expected_sha for image in source.get("images", [])),
            "历史实审未通过或未覆盖待复用文件")


def audit_production(queue, config, manifest_path, receipts_path):
    """All queue keys, including parent-only designs, need one effective receipt per final image."""
    manifest_path, receipts_path = Path(manifest_path), Path(receipts_path)
    manifest = load(manifest_path)
    require(manifest["style"]["medium"] == config["asset_medium"], "实图与开工媒介不符")
    assets = unique_rows(manifest["assets"], "asset_id", "采用清单")
    batch = unique_rows(queue, "reference", "已确认造型队列")
    external = unique_rows(config.get("reference_assets", []), "id", "外部参考")
    entries = {}
    for item in _iter_receipt_entries(receipts_path):
        key = item.get("key")
        if key not in batch or item.get("pair_q"):
            continue
        require(key not in entries, f"{key} 当前采用回执重复，旧尝试和未选试样留在历史目录")
        entries[key] = item
    missing = set(batch) - entries.keys()
    require(not missing, f"V12 缺少实际调用或复用回执 {len(missing)} 项 {sorted(missing)[:8]}")
    hashes, modes = {}, Counter()
    base = manifest_path.parent
    for ref, row in batch.items():
        asset = assets.get(row.get("asset_id", ref))
        require(asset and asset["status"] in ("approved", "exported")
                and asset["export_name"] == row.get("filename", {"CH":"角色", "PR":"道具", "SC":"场景"}[ref[-2:]] + "-" + ref[:-2] + ".png"), f"{ref} 缺少对应的正式采用记录")
        img = asset["final_image"]
        require(file_digest(resolved(img["path"], base)) == img["sha256"], f"{ref} 采用文件变更")
        hashes[ref] = img["sha256"]
    for ref, row in batch.items():
        entry = entries[ref]
        require(entry.get("status") == "completed", f"{ref} 尚未完成")
        parents = {key: hashes[key] for key in row.get("depends_on", [])}
        require(entry.get("parent_sha256s", {}) == parents, f"{ref} 母图版本不符")
        if entry.get("mode") == "reuse":
            # A previous-season adoption isn't a new generation and has no new provider receipt.
            prior = entry.get("source")
            require(isinstance(prior, dict) and prior.get("approved") is True
                    and isinstance(prior.get("basis"), str) and prior["basis"].strip()
                    and prior.get("sha256") == hashes[ref] == entry.get("sha256")
                    and file_digest(resolved(prior["path"], base)) == hashes[ref],
                    f"{ref} 缺少复用原件、采用依据或哈希不符")
            original_review = resolved(prior["quality_record"], base)
            require(file_digest(original_review) == prior["quality_sha256"] and original_review.resolve() !=
                    resolved(assets[row.get("asset_id", ref)]["quality_record"], base).resolve(),
                    f"{ref} 历史验收记录已变更或本次结果自证为历史来源")
            check_reuse_source(original_review, hashes[ref])
            modes["reuse"] += 1
            continue
        needed = set(parents.values()) | {external[k]["sha256"] for k in row.get("reference_assets", [])}
        actual = entry.get("reference_sha256s")
        require(isinstance(actual, list) and set(actual) == needed,
                f"{ref} 实际参考图须等于已审母图和登记的入模参考图")
        mode = "i2i" if needed else "t2i"
        require(entry.get("mode") == mode, f"{ref} 实际调用方式不符，要求 {mode}")
        require(entry.get("medium") == config["asset_medium"], f"{ref} 调用媒介不符")
        require(not (entry.get("endpoint") or "").split("?")[0].rstrip("/").endswith("/images/generations")
                or mode == "t2i", f"{ref} 衍生任务误走文生图")
        transparent = bool((config.get("image_settings") or {}).get("panel_transparency_purpose", "").strip()) and is_panel(row)
        require(entry.get("transparent_background", False) == transparent, f"{ref} 实际透明要求与已审方案不同")
        prompt = compile_prompt(row, medium=config["asset_medium"], transparent=transparent)
        require(entry.get("prompt_sha256") == sha256(prompt.encode()).hexdigest(),
                f"{ref} 实际送模提示词与已选造型或已审请求不符")
        _verified_processing(entry, hashes[ref], base)
        modes[mode] += 1
    return {"status": "RECEIPTS_VERIFIED", "receipts_matched": len(entries),
            "derived_receipts_verified": sum(bool(r.get("depends_on")) for r in queue),
            "effective_modes": dict(modes)}
