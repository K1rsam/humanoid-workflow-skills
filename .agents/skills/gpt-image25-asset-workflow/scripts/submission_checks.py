"""Read-only checks of the actual local arguments prepared for a native or API image call."""
from check_base_image_prompts import SELECTED, check_batch
from validate_records import (body_parents, file_digest, load, observed_parent_boards,
                              require, resolved, unique_rows, validate_quality)


def check_submissions(queue, submission_path, manifest_path, aesthetic_profile, *, allow_bundled_props=False, current_casting=True):
    batch = unique_rows(queue, "reference", "导演队列")
    requests = unique_rows(load(submission_path), "key", "待提交批次")
    require(requests, "实际送模批次为空")
    if manifest_path:
        manifest = load(manifest_path)
        characters = unique_rows(manifest["characters"], "character_id", "采用角色")
        assets = unique_rows(manifest["assets"], "asset_id", "制图清单")

    rows, hashed, approved_sources = [], {}, {}
    for key, request in requests.items():
        require(key in batch, f"提交键不在导演队列 {key}")
        row = batch[key]
        args = request.get("imagegenArgs")
        require(isinstance(args, dict) and isinstance(args.get("prompt"), str) and args["prompt"].strip(),
                f"缺少实际送模 prompt {key}")
        rows.append(dict(row, prompt=args["prompt"]))
        if not current_casting or row.get("figure_profile") != SELECTED:
            continue
        require(all(p in batch for p in row.get("depends_on", [])), f"送模复核需要完整导演依赖队列 {key}")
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
        # Only values of the actual native reference argument or API edit input qualify.
        keys = [k for k in ("referenced_image_paths", "image") if k in args]
        require(len(keys) == 1, f"明确传入实际参考图列表，须含已采用母版整图 {key}")
        paths = args[keys[0]]
        if isinstance(paths, str):
            paths = [paths]
        require(isinstance(paths, list) and paths and all(isinstance(v, str) for v in paths),
                f"送模参考列表须给出可读取的本机文件 {key}")
        digests = set()
        for value in paths:
            path = resolved(value, submission_path.parent).resolve()
            if path not in hashed:
                hashed[path] = file_digest(path)
            digests.add(hashed[path])
        require(bool(allowed & digests), f"参考图缺少本人同龄、正侧身已验的母版整图；仅两张脸或文字描述不足 {key}")
    return check_batch(rows, allow_bundled_props=allow_bundled_props, aesthetic_profile=aesthetic_profile,
                       current_casting=current_casting)
