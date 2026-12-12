"""Create a V12 local adoption record for an inspected prior asset or a processed candidate."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gpt-image25-asset-workflow" / "scripts"))
from casting_pilot import _receipt_path, read_inputs, verify_pilot
from image_state import job_lock, save
from release_audit import check_reuse_source
from validate_records import file_digest, load, require, resolved, unique_rows, validate_reviewed_parent


def local_path(path, base):
    try:
        return os.path.relpath(path.resolve(), base.resolve())
    except ValueError:  # Different Windows volumes.
        return str(path.resolve())


def record_adoption(args):
    queue, config = read_inputs(args)
    require(config.get("handoff_version") == 12, "仅用于 V12 正式采用")
    root = args.work_dir.resolve()
    base = args.manifest.parent
    queue = verify_pilot(queue, config, root, args.manifest, final=False)
    rows = unique_rows(queue, "reference", "已选队列")
    row = rows[args.key]
    manifest = load(args.manifest)
    assets = unique_rows(manifest["assets"], "asset_id", "采用清单")
    target = assets[row.get("asset_id", args.key)]
    validate_reviewed_parent(manifest, base, row)
    sha = target["final_image"]["sha256"]
    require(args.basis.strip(), "填写实际采用依据")
    path = _receipt_path(root, args.key)
    with job_lock(root / "jobs" / path.with_suffix(".lock").name):
        existing = load(path) if path.is_file() else {}
        require(not existing.get("pilot_id"), "选中试样须保留已确认原件")
        if args.source_review:
            require(not existing or existing.get("mode") == "reuse", "该键已有生成回执，不能改记复用")
            require(args.source_review.resolve() != resolved(target["quality_record"], base).resolve(),
                    "历史实审与本次实审须分开")
            check_reuse_source(args.source_review, sha)
            require(file_digest(args.input) == sha, "复用原图与本次采用图不相同")
            source = dict(path=local_path(args.input, base), sha256=sha, approved=True, basis=args.basis,
                          quality_record=local_path(args.source_review, base),
                          quality_sha256=file_digest(args.source_review))
            parents = {}
            for dep in row.get("depends_on", []):
                validate_reviewed_parent(manifest, base, rows[dep])
                parents[dep] = assets[rows[dep].get("asset_id", dep)]["final_image"]["sha256"]
            record = dict(key=args.key, mode="reuse", status="completed", sha256=sha,
                          parent_sha256s=parents, source=source)
            require(not existing or existing == record, "原复用证据已变更，先核对并归档上一版")
        else:
            require(existing.get("status") == "completed" and existing.get("key") == args.key
                    and existing.get("mode") in ("i2i", "t2i")
                    and file_digest(args.input) == existing["sha256"], "处理前原图须与本次有效执行回执对应")
            proof = dict(input_path=local_path(args.input, base), input_sha256=existing["sha256"],
                         output_sha256=sha, inspected=True, operation=args.basis)
            record = {**existing, "processing": proof}
        save(path, record)
    return {"status": "RECORDED", "key": args.key, "mode": record["mode"], "sha256": sha}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--source-review", type=Path, help="复用原图必须提供原验收文件，省略表示已生成候选的本地处理")
    parser.add_argument("--basis", required=True, help="复用的核对依据，或从生成候选到实审图的处理操作")
    try:
        print(json.dumps(record_adoption(parser.parse_args()), ensure_ascii=False))
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
