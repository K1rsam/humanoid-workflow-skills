"""Verify and retire explicitly released copies of one published delivery."""
import argparse
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile

import cache_inventory as cache
import delivery_transaction as tx
from host_image_route import read_without_writers


def check(condition, message):
    if not condition:
        raise ValueError(message)


def safe_name(name):
    return bool(name and name not in (".", "..") and not name.endswith((".", " ")) and
                not re.search(r'[<>:"/\\|?*\x00-\x1f]', name))


def input_path(value):
    path = cache.absolute(value)
    check(not path.drive.startswith(("\\\\?", "\\\\.")), f"需要常规文件系统路径 {path}")
    for part in path.parts[1:]:
        check(safe_name(part) and part.casefold() != ".humanoid-publish" and
              not part.casefold().startswith(".humanoid-retiring-"), f"路径进入保留区域或名称无效 {path}")
    check(path.name and cache.real_path(path), f"需要明确的非重解析文件或目录 {path}")
    return path.resolve()


def overlap(a, b):
    if a == b or a in b.parents or b in a.parents:
        return True
    return any(p.exists() and q.exists() and p.samefile(q)
               for p, q in [(a, x) for x in (b, *b.parents)] + [(b, x) for x in a.parents])


def plain_payload(path):
    """Extra data streams/attributes can contain bytes absent from the delivery receipt."""
    tx.plain(path)
    if os.name != "nt":
        if hasattr(os, "listxattr"):
            check(not os.listxattr(path), f"文件含额外属性 {path}")
        return
    import ctypes
    from ctypes import wintypes
    class StreamData(ctypes.Structure):
        _fields_ = [("size", ctypes.c_longlong), ("name", ctypes.c_wchar * 296)]
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    dll.FindFirstStreamW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(StreamData), wintypes.DWORD]
    dll.FindFirstStreamW.restype = wintypes.HANDLE
    dll.FindNextStreamW.argtypes = [wintypes.HANDLE, ctypes.POINTER(StreamData)]
    dll.FindClose.argtypes = [wintypes.HANDLE]
    data = StreamData()
    handle = dll.FindFirstStreamW(str(path), 0, ctypes.byref(data), 0)
    if handle == ctypes.c_void_p(-1).value:
        if ctypes.get_last_error() == 38:  # directories can have no streams (ERROR_HANDLE_EOF)
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        while True:
            check(data.name == "::$DATA", f"文件含额外数据流 {path} {data.name}")
            if not dll.FindNextStreamW(handle, ctypes.byref(data)):
                if ctypes.get_last_error() != 38:
                    raise ctypes.WinError(ctypes.get_last_error())
                break
    finally:
        dll.FindClose(handle)


def layout(snapshot, prefix):
    check(not prefix or safe_name(prefix), "包装目录名无效")
    root = prefix + "/" if prefix else ""
    files = {root + key: value for key, value in tx.flat(snapshot).items()}
    dirs = {root + tx.PICTURES}
    if prefix:
        dirs.add(prefix)
    return files, dirs


def tree_files(root, files, dirs, partial):
    """Enumerate only explicitly allowed directories; never follow a redirected entry."""
    found = {}
    seen_dirs = set()
    def visit(folder):
        for entry in folder.iterdir():
            plain_payload(entry)
            key = entry.relative_to(root).as_posix()
            if key in dirs and entry.is_dir():
                seen_dirs.add(key)
                visit(entry)
            else:
                check(key in files and stat.S_ISREG(entry.lstat().st_mode), f"发现额外内容 {entry}")
                check(cache.sha(entry) == files[key], f"副本内容不同 {entry}")
                found[key] = entry.stat().st_size
    visit(root)
    check(partial or (set(found) == set(files) and seen_dirs == dirs), f"导出目录不完整 {root}")
    return found


def verify_zip(stream, snapshot, sizes, expected):
    path = stream.name
    check(hashlib.file_digest(stream, "sha256").hexdigest() == expected, f"ZIP 整包 SHA-256 不符 {path}")
    with zipfile.ZipFile(stream) as archive:
        entries = archive.infolist()
        check(entries and not archive.comment and min(i.header_offset for i in entries) == 0,
              f"存在额外归档内容或归档为空 {path}")
        stream.seek(-22, os.SEEK_END)
        check(stream.read(4) == b"PK\x05\x06", f"归档尾含附加数据 {path}")
        names = [i.filename.rstrip("/") for i in entries]
        check(len(names) == len(set(names)), f"归档有重复成员 {path}")
        first = names[0].split("/")[0]
        prefix = "" if snapshot["md_name"] in names else first
        files, dirs = layout(snapshot, prefix)
        found = set()
        for item, name in zip(entries, names):
            check(item.orig_filename == item.filename and not item.comment and
                  item.filename == name + ("/" if item.is_dir() else "") and
                  not (item.external_attr & 0x400 or item.flag_bits & 1),
                  f"归档成员含特殊属性 {item.filename}")
            mode = stat.S_IFMT(item.external_attr >> 16)
            if item.is_dir():
                check(name in dirs and mode in (0, stat.S_IFDIR) and item.file_size == 0,
                      f"额外或特殊归档目录 {name}")
                continue
            check(name in files and mode in (0, stat.S_IFREG), f"额外或特殊归档成员 {name}")
            key = name[len(prefix) + 1:] if prefix else name
            check(item.file_size == sizes[key], f"归档成员大小不同 {name}")
            with archive.open(item) as member:
                check(hashlib.file_digest(member, "sha256").hexdigest() == files[name], f"归档成员哈希不同 {name}")
            found.add(name)
        check(found == set(files), f"归档缺少正式文件 {path}")


def identify(path):
    info = path.lstat()
    check(info.st_ino, f"无法确认文件实体 {path}")
    return [info.st_dev, info.st_ino]


def export_root(source, snapshot):
    entries = list(source.iterdir())
    base = entries[0] if len(entries) == 1 else source
    plain_payload(base)
    check(base.is_dir(), f"缺少完整旧导出目录 {source}")
    for root in {source, base}:
        publisher = tx.state_folder(root)
        previous = publisher / "current.json"
        check(cache.real_path(previous) and not os.path.lexists(publisher / "pending.json"), f"旧导出仍在发布 {root}")
        if previous.exists():
            check(tx.validate_snapshot(tx.read_json(previous))["md_name"] == snapshot["md_name"], f"旧目录另属已签发剧目 {root}")
    return base


def mixed_inventory(source, snapshot):
    """Only a titled, flat export can supply historical picture copies."""
    plain_payload(source)
    base = export_root(source, snapshot)
    md = base / snapshot["md_name"]
    pics = base / tx.PICTURES
    check({p.name for p in base.iterdir()} == {md.name, pics.name}, f"旧目录剧名不符或含额外文件 {base}")
    plain_payload(md)
    plain_payload(pics)
    check(md.is_file() and pics.is_dir(), f"旧导出格式不符 {base}")
    images = {}
    sizes = {}
    for path in pics.iterdir():
        plain_payload(path)
        check(safe_name(path.name) and re.fullmatch(r"(角色|场景|道具)-.+\.png", path.name)
              and stat.S_ISREG(path.lstat().st_mode), f"旧图目录含未知条目 {path}")
        images[path.name] = cache.sha(path)
        sizes[path.name] = path.stat().st_size
    return base, cache.sha(md), images, sizes


def mixed_plan(source, note, output, signature, snapshot):
    base, md_hash, images, sizes = mixed_inventory(source, snapshot)
    check(not overlap(base, output) and not (base / tx.PICTURES).samefile(output / tx.PICTURES),
          f"旧包与正式目录指向相同实体 {base}")
    prefix = "" if source == base else base.name
    matches = {k: v for k, v in images.items() if snapshot["images"].get(k) == v}
    preserved = {k: v for k, v in images.items() if k not in matches}
    file_ids = {k: identify(base / tx.PICTURES / k) for k in matches}
    intent = dict(kind="images", source=str(source), canonical=str(output), prefix=prefix, identity=identify(base),
                  snapshot=signature, md_sha256=md_hash, preserved=preserved, matches=matches, file_ids=file_ids)
    if note.exists():
        recorded = tx.read_json(note)
        prior = recorded["matches"]
        check({**intent, "matches": prior, "file_ids": recorded["file_ids"]} == recorded and
              all(prior.get(k) == v and recorded["file_ids"].get(k) == file_ids[k] for k, v in matches.items())
              and all(snapshot["images"].get(k) == v for k, v in prior.items()), f"旧包、索引或正式回执已变化 {note}")
        intent = recorded
    elif images == snapshot["images"] and md_hash == snapshot["md_sha256"]:
        return None  # Exact editions can be retired as a whole.
    return source, None, note, intent, {k: sizes[k] for k in matches}


def verify(path, intent, snapshot, sizes, partial):
    plain_payload(path)
    check(identify(path) == intent["identity"], f"原文件实体已变化 {path}")
    if intent["kind"] == "zip":
        check(stat.S_ISREG(path.lstat().st_mode), f"需要普通 ZIP {path}")
        with path.open("rb") as stream:
            verify_zip(stream, snapshot, sizes, intent["archive_sha256"])
        return {"": path.stat().st_size}
    check(intent["kind"] == "tree" and path.is_dir(), f"导出副本类型不同 {path}")
    return tree_files(path, *layout(snapshot, intent["prefix"]), partial)


def plan(source, state, output, signature, snapshot, sizes, matching_images, zip_hashes):
    key = tx.digest(os.fsencode(os.path.normcase(str(source))))
    stage = source.with_name(".humanoid-retiring-" + key)
    note = state / ("retire-" + key + ".json")
    index = state / ("retired-images-" + key + ".json")
    for path in (source, stage, note, index):
        tx.plain(path)
    resume = note.exists()
    if resume:
        intent = tx.read_json(note)
        check(intent["source"] == str(source) and intent["snapshot"] == signature,
              f"当前回执与收尾记录不同，请保留现场 {note}")
        check(not (source.exists() and stage.exists()), f"原名与暂存名同时存在 {source} {stage}")
    else:
        check(not stage.exists(), f"已有未登记的暂存路径 {stage}")
        if index.exists():
            check(matching_images and source.is_dir(), f"逐图收尾请保留旧目录并使用 --matching-images {index}")
        if not source.exists():
            return source, stage, note, None, {}
        if source.is_dir():
            if matching_images:
                mixed = mixed_plan(source, index, output, signature, snapshot)
                if mixed:
                    return mixed
            base = export_root(source, snapshot)
            prefix = base.name if base != source else ""
            kind = "tree"
        else:
            check(source.suffix.lower() == ".zip", f"需要完整导出目录或 ZIP {source}")
            kind, prefix = "zip", ""
        intent = dict(source=str(source), snapshot=signature, identity=identify(source), kind=kind, prefix=prefix)
        if kind == "zip":
            actual = cache.sha(source)
            if zip_hashes and actual not in zip_hashes:
                return source, None, None, {"kind": "keep_zip", "archive_sha256": actual,
                                            "reason": "与已登记整包 SHA-256 不符"}, {}
            intent["archive_sha256"] = actual
    active = stage if stage.exists() else source
    try:
        found = verify(active, intent, snapshot, sizes, partial=active == stage) if active.exists() else {}
    except (ValueError, zipfile.BadZipFile, NotImplementedError) as exc:
        if resume or intent["kind"] != "zip":
            raise
        return source, None, None, {"kind": "keep_zip", "archive_sha256": intent["archive_sha256"],
                                    "reason": str(exc)}, {}
    return source, stage, note, intent, found


def remove_verified(path, expected, canonical, expected_id=None):
    check(cache.real_path(path) and cache.real_path(canonical), f"文件路径已变化 {path} {canonical}")
    plain_payload(path)
    with (read_without_writers(path) if os.name == "nt" else path.open("rb")) as stream:
        info = os.fstat(stream.fileno())
        check(expected_id is None or expected_id == [info.st_dev, info.st_ino], f"旧文件已被重新创建 {path}")
        check(hashlib.file_digest(stream, "sha256").hexdigest() == expected and
              cache.sha(canonical) == expected and os.path.samestat(info, path.lstat()),
              f"暂存文件或对应正式件已变化 {path} {canonical}")
        path.unlink()


def retire(source, stage, note, intent, output, snapshot, sizes):
    if not note.exists():
        cache.write(note, intent)
    if source.exists():
        check(not stage.exists() and identify(source) == intent["identity"], f"副本路径变化 {source}")
        source.rename(stage)
    removed = 0
    if stage.exists():
        if intent["kind"] == "zip":
            plain_payload(stage)
            with (read_without_writers(stage) if os.name == "nt" else stage.open("rb")) as stream:
                verify_zip(stream, snapshot, sizes, intent["archive_sha256"])
                tx.validate_tree(output, snapshot, cache.sha)
                info = os.fstat(stream.fileno())
                check([info.st_dev, info.st_ino] == intent["identity"] == identify(stage), f"归档已变化 {stage}")
                stage.unlink()
                removed = info.st_size
        else:
            remaining = verify(stage, intent, snapshot, sizes, partial=True)
            files, dirs = layout(snapshot, intent["prefix"])
            for key, size in remaining.items():
                relative = key[len(intent["prefix"]) + 1:] if intent["prefix"] else key
                remove_verified(stage / key, files[key], output / relative)
                removed += size
            for key in sorted(dirs, key=lambda k: k.count("/"), reverse=True):
                folder = stage / key
                tx.plain(folder)
                if folder.exists():
                    folder.rmdir()
            stage.rmdir()
    note.unlink()
    return removed


def retire_matching(source, note, intent, output, signature, snapshot):
    current = mixed_plan(source, note, output, signature, snapshot)
    check(current and current[3] == intent, f"本轮核验后旧包已变化 {source}")
    if not intent["matches"]:
        return 0
    if not note.exists():
        cache.write(note, intent)
    removed = 0
    folder = source / intent["prefix"] / tx.PICTURES
    for name, size in current[4].items():
        remove_verified(folder / name, intent["matches"][name], output / tx.PICTURES / name, intent["file_ids"][name])
        removed += size
    return removed


def run(output, retired, apply=False, matching_images=False, protect=(), zip_hashes=()):
    zip_hashes = {value.lower() for value in zip_hashes}
    check(all(re.fullmatch("[0-9a-f]{64}", value) for value in zip_hashes), "ZIP 凭证须为完整 SHA-256")
    output = input_path(output)
    sources = [input_path(path) for path in retired]
    protected = [output, *(cache.absolute(p).resolve() for p in protect)]
    for source in sources:
        check(not any(p.casefold() in {".humanoid-publish", "generated_images", "宿主原图", "approved", "已采用"}
                      for p in source.parts), f"路径属于工作流工作件或宿主历史 {source}")
        check(all(not overlap(source, other) for other in protected), f"正式目录与退役路径或退役路径之间重叠 {source}")
        protected.append(source)
    state = tx.state_folder(output)
    receipt = state / "current.json"
    check(cache.real_path(receipt) and receipt.is_file(), f"缺少原路径的正式发布回执 {receipt}")
    with tx.locked(output) if apply else nullcontext():
        pending = state / "pending.json"
        check(not os.path.lexists(pending), f"先用发布器恢复未完成的发布 {pending}")
        snapshot = tx.validate_snapshot(tx.read_json(receipt))
        stamps = tx.validate_tree(output, snapshot, cache.sha)
        sizes = {key: stamp[3] for key, stamp in stamps.items()}
        signature = tx.digest(json.dumps(snapshot, sort_keys=True, ensure_ascii=False).encode())
        plans = [plan(source, state, output, signature, snapshot, sizes, matching_images, zip_hashes)
                 for source in sources]
        results = []
        for source, stage, note, intent, found in plans:
            status = "MISSING" if intent is None else "VERIFIED"
            removed = 0
            details = {}
            if intent and intent["kind"] == "keep_zip":
                status = "KEPT_ZIP"
                details = dict(reason=intent["reason"], archive_sha256=intent["archive_sha256"])
            elif intent and intent["kind"] == "images":
                status = "MATCHING_IMAGES"
                details = dict(matching_images=len(found), preserved_images=len(intent["preserved"]),
                               preserved_md=str(source / intent["prefix"] / snapshot["md_name"]))
                if apply:
                    removed = retire_matching(source, note, intent, output, signature, snapshot)
                    status = "MATCHING_IMAGES_RETIRED"
                    if note.exists():
                        details["index"] = str(note)
            elif apply and intent is not None:
                removed = retire(source, stage, note, intent, output, snapshot, sizes)
                status = "RETIRED"
            results.append(dict(source=str(source), status=status, verified_logical_bytes=sum(found.values()),
                                removed_logical_bytes=removed, **details))
        return dict(mode="apply" if apply else "audit", output=str(output), receipt=str(receipt), copies=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="稳定的正式交付目录（绝对路径）")
    parser.add_argument("--retired", required=True, action="append", help="已停止写入且全部消费者已释放的目录或 ZIP（可重复）")
    parser.add_argument("--apply", action="store_true", help="实际回收逐项核验通过的副本")
    parser.add_argument("--matching-images", action="store_true", help="同剧旧目录有版本差异时，只收同名同哈希图片")
    parser.add_argument("--protect", action="append", default=[], help="额外保护的活跃采用、宿主或生产路径（可重复）")
    parser.add_argument("--zip-sha256", action="append", default=[], help="来自已签发正式归档的整包 SHA-256（可重复）")
    args = parser.parse_args()
    try:
        result = run(args.output, args.retired, args.apply, args.matching_images, args.protect, args.zip_sha256)
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, zipfile.BadZipFile) as exc:
        print(json.dumps(dict(status="FAIL", error=str(exc)), ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
