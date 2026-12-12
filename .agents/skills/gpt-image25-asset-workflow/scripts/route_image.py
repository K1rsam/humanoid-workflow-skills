"""Prepare one approved asset, then optionally submit or resume that exact request."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import copy

from check_base_image_prompts import REFERENCE
from image_state import job_lock, save
from image_craft import compile_prompt, is_panel, q_strip_prompt
from submission_checks import approved_parent_paths, check_submissions
from validate_records import file_digest, load, require, unique_rows, verify_file


QUOTA = "QUOTA_EXHAUSTED_USER_CHOICE_REQUIRED"
CHOICES = [
    {"route": "dreamina-pro", "recommended": True, "label": "即梦图片模型 2.5 Pro，1K high，沿用母图"},
    {"route": "openai-1/2/3", "label": "更换官方密钥或选择另一个已配置的官方槽位"},
    {"route": "grsai", "label": "明确允许后改用 Grsai，Slot 4，4K high"},
]
ROUTES = ("openai-1", "openai-2", "openai-3", "seedream", "dreamina-pro", "grsai", "native")
FLARE = "gpt-image-2.5-flare"


def select_route(category, configured, override=None, *, pair_q=False):
    if override == "split":
        configured, override = "split", None
    if pair_q:
        route = override or "grsai"
        require(route == "grsai" or route.startswith("openai-"), "Q 条需选定已授权的专用路线")
    elif override:
        route = override
    else:
        if isinstance(configured, dict):
            require(category in configured, f"项目路线缺少 {category}，请按本次选择补齐")
            configured = configured[category]
        require(isinstance(configured, str), "无法辨认项目路线")
        route = configured.strip().lower()
        if route in ("default", "split", "deferred"):
            route = "openai-1" if category == "CH" else "seedream"
        elif route == "a":
            route = "native"
        elif route == "b":
            route = "native" if category == "CH" else "seedream"
    require(route in ROUTES, f"未识别的出图路线 {route}，请指定当前已确认的路线")
    if route == "native":
        return {"route": route, "provider": "native"}
    if route == "seedream":
        return dict(route=route, provider="dreamina", model="seedream_5.5", size="1.5K", quality="auto")
    if route == "dreamina-pro":
        return dict(route=route, provider="dreamina", model="jm_image_model_lib_s", size="1K", quality="high")
    if route == "grsai":
        return dict(route=route, provider="grsai", slot=4, model="gpt-image-2.5" if pair_q else FLARE,
                    size="1:3" if pair_q else "3840x2160", quality="auto" if pair_q else "high")
    return dict(route=route, provider="openai", slot=int(route[-1]), model=FLARE,
                size="720x2160" if pair_q else "1536x864", quality="low" if pair_q else "high")


def approved_image(row, manifest_path):
    if not manifest_path:
        return None
    assets = unique_rows(load(manifest_path)["assets"], "asset_id", "采用清单")
    asset = assets.get(row.get("asset_id", row["reference"]))
    if not asset or asset.get("status") not in ("approved", "exported"):
        return None
    image = asset["final_image"]
    if row.get("filename") and asset.get("export_name"):
        require(asset["export_name"] == row["filename"], "采用清单图名与导演队列不符")
    return verify_file(image, manifest_path.parent, image=True).resolve()


def approved_board(row, manifest_path):
    path = approved_image(row, manifest_path)
    require(path, "PAIR-Q 需要已验收的 16:9 人物母版")
    from image_pixel_review import inspect_png
    inspected = inspect_png(path)
    width, height = inspected["size"]
    require(inspected["status"] == "PASS" and abs(9 * width - 16 * height) <= 8, "Q 条需要已验收的 16:9 不透明人物母版")
    return path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def prepare(args, *, queue=None, config=None):
    if queue is None or config is None:
        from casting_pilot import read_inputs, route_context
        queue, config = read_inputs(args)
        if config.get("handoff_version") == 12:
            queue, _ = route_context(args, queue, config)
    rows = unique_rows(queue, "reference", "导演队列")
    require(args.key in rows and REFERENCE.fullmatch(args.key), "需要完整的导演逻辑键，含 CH、SC 或 PR")
    row = rows[args.key]
    v12 = config.get("handoff_version") == 12
    medium = config.get("asset_medium", args.medium)
    require(medium in ("live_action", "3d", "2d"), "请从项目配置读取或用 --medium 指定媒介")
    require(not args.medium or medium == args.medium, "指定媒介与项目配置冲突")
    configured = config.get("image_route", "split")
    if args.execute and str(configured).lower() == "deferred":
        require(args.route, "文字包尚未选出图路线，按照本次授权传 --route split 或指定路线")
    route = select_route(args.key[-2:], configured, args.route, pair_q=args.pair_q)
    settings = config.get("image_settings") or {}
    require(isinstance(settings, dict), "项目 image_settings 需要使用对象格式")
    if route["provider"] == "grsai" and not args.pair_q:
        model = settings.get("grsai_model", FLARE)
        require(model in (FLARE, "gpt-image-2.5", "gpt-image-2.6-flare"), "请核对已选 Grsai 型号")
        size = settings.get("grsai_size", "16:9" if model == "gpt-image-2.5" else "3840x2160")
        require(size in ("16:9", "2048x1152", "3840x2160"), "请核对已选 Grsai 尺寸")
        route.update(model=model, size=size, quality="auto" if model == "gpt-image-2.5" else "high")
    purpose = args.transparency_purpose
    if is_panel(row) and not purpose:
        purpose = settings.get("panel_transparency_purpose")
    transparent = bool(purpose)
    if transparent:
        require(isinstance(purpose, str) and purpose.strip() and is_panel(row), "明确透明叠层用途后仅用于系统面板")
        require(route["route"] in ("seedream", "native"), "选用支持透明面板的路线")

    if v12:
        require(transparent == bool(is_panel(row) and (settings.get("panel_transparency_purpose") or "").strip()),
                "V12 的透明用途须先写入项目配置并按同一配置提交")
    if args.pair_q:
        require(not args.reference, "Q 条只引用本人的已采用状态图")
        prompt = q_strip_prompt(row)
        references = [approved_board(row, args.manifest)]
        if v12:
            from validate_records import validate_reviewed_parent
            validate_reviewed_parent(load(args.manifest), args.manifest.parent, row)
        parents = {args.key: file_digest(references[0])}
        warnings = []
    else:
        prompt = compile_prompt(row, medium=medium, transparent=transparent)
        parents_files = approved_parent_paths(queue, args.key, args.manifest)
        if v12 and parents_files and not row.get("casting_design"):
            from validate_records import validate_reviewed_parent
            for dep in row["depends_on"]:
                validate_reviewed_parent(load(args.manifest), args.manifest.parent, rows[dep])
        references = list(dict.fromkeys(p.resolve(strict=True) for p in [*parents_files, *args.reference]))
        for path in args.reference:
            verify_file({"path": str(path.resolve()), "sha256": file_digest(path)}, Path.cwd(), image=True)
        request = {"prompt": prompt, "transparent_background": transparent}
        if references:
            request["referenced_image_paths"] = [str(p) for p in references]
        checked = check_submissions(
            queue, None, args.manifest, config.get("image_aesthetic_profile", "project"),
            submissions=[{"key": args.key, "imagegenArgs": request}],
        )
        require(checked["status"] == "PASS", json.dumps(checked["issues"], ensure_ascii=False))
        parents = checked["parent_sha256s_by_key"].get(args.key, {})
        warnings = checked["warnings"]
    hashes = [file_digest(p) for p in references]
    require(set(parents.values()) <= set(hashes), "实际送模参考图已变化，须重新核验")
    if not args.pair_q and row.get("reference_assets"):
        registered = unique_rows(config.get("reference_assets", []), "id", "外部参考登记")
        for ref in row["reference_assets"]:
            require(ref in registered and registered[ref]["sha256"] in hashes,
                    f"未传入已登记的参考图 {ref}，请用 --reference 指定匹配文件")
    if v12 and not args.pair_q:
        expected = set(parents.values())
        if row.get("reference_assets"):
            expected.update(registered[ref]["sha256"] for ref in row["reference_assets"])
        require(set(hashes) == expected, "V12 不得将观察图或未登记参考传给模型")
    spec = dict(key=args.key, medium=medium, pair_q=args.pair_q, revision=args.revision,
                mode="i2i" if references else "t2i", prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                references=[str(p) for p in references], reference_sha256s=hashes, parent_sha256s=parents,
                transparent_background=transparent, transparency_purpose=purpose, **route)
    if spec["provider"] == "dreamina":
        spec["canvas_id"] = args.canvas_id
    if v12:
        spec["handoff_version"] = 12
        if args.pilot_id:
            spec["pilot_id"] = args.pilot_id
    return spec, prompt, warnings


def dispatch(spec, prompt, args, output, job, previous, on_accepted):
    inputs = dict(prompt=prompt, references=[Path(p) for p in spec["references"]],
                  output=output, model=spec["model"], size=spec["size"], quality=spec["quality"],
                  transparent_background=spec["transparent_background"],
                  reference_sha256s=spec["reference_sha256s"], execute=True)
    if spec["provider"] == "dreamina":
        import dreamina_transport
        return dreamina_transport.generate(**inputs, canvas_id=args.canvas_id, title=spec["key"],
                                           state_dir=args.work_dir / "dreamina",
                                           job_key=job, credit_ceiling=args.credit_ceiling)
    import api_transport
    return api_transport.generate(**inputs, slot=spec["slot"], client_request_id=job, on_accepted=on_accepted,
                                  resume_task_id=previous.get("task_id") if previous.get("resumable") else None)


def check_candidate(record, result, output):
    """A transport receipt cannot by itself establish that the image is usable."""
    if (result.get("mode") != record["mode"] or result.get("reference_sha256s", []) != record["reference_sha256s"]
            or result.get("model") != record["model"]
            or not output.is_file() or file_digest(output) != result.get("sha256")):
        record.update(status="review_required", code="RESULT_EVIDENCE_MISMATCH",
                      observed_mode=result.get("mode"), observed_reference_sha256s=result.get("reference_sha256s"))
        return
    from image_pixel_review import inspect_png
    try:
        pixels = inspect_png(output, allow_rgba_panels=record["transparent_background"])
    except (ValueError, OSError):
        record.update(status="review_required", code="INVALID_PNG")
        return
    record["pixels"] = pixels
    width, height = pixels["size"]
    if record["pair_q"]:
        correct_size = abs(width * 3 - height) <= 1
    elif record["provider"] in ("dreamina", "native") or record["size"] == "16:9":
        correct_size = abs(width * 9 - height * 16) <= 8
    else:
        correct_size = f"{width}x{height}" == record["size"]
    if not correct_size or pixels["status"] != "PASS":
        record["candidate_review"] = "SIZE_OR_ALPHA_REVIEW_REQUIRED"


def execute(spec, prompt, args):
    require(args.work_dir, "执行须指定项目独享 --work-dir，续跑沿用同一路径")
    root = args.work_dir.resolve()
    identifier = digest([args.key, args.pair_q])
    job = digest([identifier, args.revision, spec])
    active = root / "jobs" / f"{identifier}.json"
    output = root / "candidates" / f"{job}.png"
    receipt = root / ("q-receipts" if args.pair_q else "receipts") / f"{identifier}.json"
    hold = getattr(args, "production_root", root) / "holds" / f"{spec['route']}.json"
    with job_lock(active.with_suffix(".lock")):
        previous = load(active) if active.is_file() else {}
        status = previous.get("status")
        if status == "completed" and previous["revision"] == args.revision:
            require(previous["job_key"] == job, "此版本已有候选，需返修时显式递增 --revision")
            require(file_digest(output) == previous["sha256"], "候选文件变化，请核对原回执，避免重复出图")
            save(receipt, previous)
            return previous
        if previous:
            require(args.revision >= previous["revision"], "不能倒退已登记的出图版本")
        if status == "approval_required" and previous["job_key"] != job:
            require(args.route, "修改尚未提交的草稿前，请明确本次选择的路线")
        if status in ("pending", "unknown", "submitting", "review_required"):
            require(previous["job_key"] == job, "上次请求待核查，请沿用原参数和任务身份")
            if status == "review_required" or (
                spec["provider"] != "dreamina" and not previous.get("resumable")
            ):
                return {**previous, "status": "review_required"}
        if hold.exists() and not args.resume_after_quota:
            return {**spec, "status": QUOTA, "choices": CHOICES}
        if spec["provider"] == "native" and not args.native_receipt:
            return preview(spec, prompt, "native_required")
        if spec["provider"] == "dreamina":
            require(args.canvas_id, "即梦执行需要本项目的 --canvas-id")
        output.parent.mkdir(parents=True, exist_ok=True)
        if output.exists():
            require(spec["provider"] == "dreamina" and previous.get("job_key") == job,
                    "请求路径已有原图，请核对原图与任务记录")
        if previous.get("job_key") != job:
            previous = {}
        request = {**spec, "job_key": job, "output": str(output)}
        if spec["provider"] != "native" and not previous.get("resumable"):
            save(active, {**request, "status": "submitting"})

        def on_accepted(accepted):
            save(active, {**accepted, **request})

        if spec["provider"] == "native":
            result = import_native(spec, args.native_receipt, output)
        else:
            result = dispatch(spec, prompt, args, output, job, previous, on_accepted)
        record = {**result, **request, "status": result["status"]}
        if (previous.get("resumable") and record["status"] == "error"
                and not result.get("terminal") and result.get("phase") != "failed"):
            record.update(status="pending", task_id=previous["task_id"], resumable=True)
        if record["status"] == QUOTA:
            record["choices"] = CHOICES
            save(hold, {"job_key": job, "status": QUOTA})
        if record["status"] == "completed":
            check_candidate(record, result, output)
            if spec["provider"] == "openai" and record["status"] == "completed":
                hold.unlink(missing_ok=True)
        save(active, record)
        save(root / "history" / f"{job}.json", record)
        if record["status"] == "completed":
            save(receipt, record)
        return record


def preview(spec, prompt, status):
    params = {"prompt": prompt, "transparent_background": spec["transparent_background"]}
    if spec["references"]:
        params["referenced_image_paths"] = spec["references"]
    return dict(spec, status=status, imagegenArgs=params)


def import_native(spec, path, output):
    """Import a completed host result with its own execution evidence, never infer a request from an image."""
    from build_review_sheets import atomic_write
    from validate_records import text
    rec = load(path)
    require(rec.get("status") == "completed" and text(rec.get("request_id")) and text(rec.get("model"))
            and all(rec.get(k) == spec[k] for k in ("key", "prompt_sha256", "mode", "reference_sha256s")),
            "原生生图执行回执需可追溯至实际提示词和参考图")
    source = verify_file({"path": rec["output"], "sha256": rec["sha256"]}, path.parent, image=True)
    raw = source.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == rec["sha256"] and raw.startswith(b"\x89PNG\r\n\x1a\n"),
            "原生候选必须使用已核对的 PNG")
    atomic_write(output, raw)
    return {k: rec[k] for k in ("status", "request_id", "model", "mode", "reference_sha256s", "sha256")}


def run(args):
    from casting_pilot import read_inputs, route_context
    from cost_forecast import forecast
    require(args.revision > 0, "--revision 须为正整数")
    queue, config = read_inputs(args)
    v12 = config.get("handoff_version") == 12
    if v12:
        queue, winner = route_context(args, queue, config)
        if winner:
            return {**winner, "status": "reuse_review", "path": winner["output"]}
    if args.manifest and not args.pair_q and args.revision == 1 and not args.pilot_id:
        row = unique_rows(queue, "reference", "导演队列")[args.key]
        path = approved_image(row, args.manifest)
        if path:
            if v12:
                from validate_records import validate_reviewed_parent
                validate_reviewed_parent(load(args.manifest), args.manifest.parent, row)
            return dict(status="reuse_review", key=args.key, path=str(path), sha256=file_digest(path))
    spec, prompt, warnings = prepare(args, queue=queue, config=config)
    require(not args.native_receipt or (args.execute and spec["provider"] == "native"),
            "--native-receipt 仅用于原生路线的 --execute 归档")
    budget = forecast(args, spec) if v12 else None
    if not args.execute:
        draft = dict(preview(spec, prompt, "dry_run"), warnings=warnings)
        if v12:
            draft["forecast"] = budget
        return draft
    if v12:
        save(args.work_dir / "forecast.json", budget)
        if args.pilot_id:
            args = copy.copy(args)
            args.production_root = args.work_dir.resolve()
            args.work_dir = args.production_root / "pilot" / args.pilot_id
    return execute(spec, prompt, args)


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", type=Path, help="完整导演队列 base_image_prompt_batch.json")
    cli.add_argument("--key", required=True, help="本次单个逻辑键，含 CH / SC / PR")
    cli.add_argument("--pilot-id", help="仅用于 V12 的 pilot.samples 试样，候选与正式库隔离")
    cli.add_argument("--native-receipt", type=Path, help="原生路线实际完成后，归档宿主请求回执和原始 PNG")
    cli.add_argument("--config", type=Path, help="默认读取队列同目录 project_config.json")
    cli.add_argument("--medium", choices=("live_action", "2d", "3d"))
    cli.add_argument("--manifest", type=Path, help="本机采用清单 asset_manifest.json")
    cli.add_argument("--reference", type=Path, action="append", default=[], help="额外授权的本机参考图，可重复")
    cli.add_argument("--route", choices=("split", *ROUTES), help="仅在用户明确选择该路线时覆盖配置")
    cli.add_argument("--resume-after-quota", action="store_true", help="用户确认同一槽位已补充额度或更换密钥后恢复")
    cli.add_argument("--canvas-id", help="本剧即梦画布 ID")
    cli.add_argument("--credit-ceiling", type=int, help="本次单图已获准的即梦积分上限")
    cli.add_argument("--transparency-purpose", help="用户明确要求真透明面板时填写叠层用途")
    cli.add_argument("--pair-q", action="store_true", help="显式制作对应已审人物的独立 Q 版条")
    cli.add_argument("--revision", type=int, default=1, help="已核查本次确需返修时递增")
    cli.add_argument("--work-dir", type=Path, help="本剧固定的制图工作目录")
    cli.add_argument("--execute", action="store_true", help="按已授权路线实际提交或续查，默认离线预检")
    return cli


def main():
    try:
        result = run(parser().parse_args())
    except (OSError, ValueError, ImportError, KeyError, TypeError) as exc:
        result = {"status": "error", "detail": str(exc)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in ("dry_run", "completed", "native_required", "reuse_review") else 1


if __name__ == "__main__":
    sys.exit(main())
