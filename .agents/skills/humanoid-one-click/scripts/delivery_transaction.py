"""Incremental, journaled publication of one verified storyboard and its PNGs."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from contextlib import contextmanager
from pathlib import Path


PICTURES = "引用图片"
SCHEMA = "humanoid-delivery/2"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def plain(path):
    """Reject redirected entries, including broken symlinks and Windows junctions."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"路径是重定向项，保留原件 {path}")


def validate_snapshot(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("schema") != SCHEMA or not isinstance(snapshot.get("images"), dict):
        raise ValueError("发布回执格式不匹配")
    name = snapshot["md_name"]
    pairs = [(name, snapshot["md_sha256"]), *snapshot["images"].items()]
    for filename, value in pairs:
        if not isinstance(filename, str) or re.search(r'[<>:"/\\|?*\x00-\x1f]', filename) or filename in (".", ".."):
            raise ValueError("发布回执有非法文件名")
        if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
            raise ValueError(f"发布回执缺少有效哈希 {filename}")
    if not name.endswith("_全剧提示词_最终版.md") or not snapshot["images"]:
        raise ValueError("发布回执缺少正式 MD 或图片")
    if any(not re.fullmatch(r"(角色|场景|道具)-.+\.png", k) for k in snapshot["images"]):
        raise ValueError("发布回执有非正式图片名")
    if len(snapshot["images"]) != len({k.casefold() for k in snapshot["images"]}):
        raise ValueError("发布回执中的图片名称有大小写冲突")
    return snapshot


def snapshot_for(name, markdown, images):
    return validate_snapshot(dict(schema=SCHEMA, md_name=name, md_sha256=digest(markdown),
                                  images={image.path.name: image.digest for image in images}))


def read_json(path):
    plain(path)
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    temp = path.with_name(path.name + ".tmp")
    plain(path)
    plain(temp)
    with temp.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def state_folder(folder):
    # Stable across processes, independent of which source/manifest directory was selected.
    return folder.parent / ".humanoid-publish" / digest(os.fsencode(os.path.normcase(folder.name)))[:24]


@contextmanager
def locked(folder):
    folder = folder.absolute()
    if not folder.name or folder.name == ".humanoid-publish":
        raise ValueError("需要具体的项目交付子目录")
    plain(folder)
    state = state_folder(folder)
    plain(state.parent)
    plain(state)
    state.mkdir(exist_ok=True, parents=True)
    lock = state / "writer.lock"
    plain(lock)
    with lock.open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield state  # closing the handle also releases a lock after process death


def flat(snapshot):
    return {snapshot["md_name"]: snapshot["md_sha256"],
            **{f"{PICTURES}/{k}": v for k, v in snapshot["images"].items()}}


def validate_tree(folder, snapshot, file_digest, verified=None):
    plain(folder)
    pics = folder / PICTURES
    plain(pics)
    if not folder.is_dir() or not pics.is_dir():
        raise ValueError(f"交付目录缺失 {folder}")
    if ({p.name for p in folder.iterdir()} != {snapshot["md_name"], PICTURES} or
            {p.name for p in pics.iterdir()} != set(snapshot["images"])):
        raise ValueError(f"交付内容与回执不符，保留现有目录 {folder}")
    current = {}
    for key, sha in flat(snapshot).items():
        path = folder / key
        plain(path)
        info = path.stat()
        stamp = (sha, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        if not stat.S_ISREG(info.st_mode) or ((verified or {}).get(key) != stamp and file_digest(path) != sha):
            raise ValueError(f"文件与已签发哈希不符，保留现有文件 {path}")
        current[key] = stamp
    return current


def delta(old, new):
    old_files = flat(old) if old else {}
    new_files = flat(new)
    if old and old["md_name"] != new["md_name"]:
        raise ValueError("现有交付剧名不同；请选择对应的项目路径")
    if len({k.casefold() for k in old_files.keys() | new_files.keys()}) != len(old_files.keys() | new_files.keys()):
        raise ValueError("修订包含仅大小写不同的重命名，请先消歧")
    return sorted(k for k in old_files.keys() | new_files.keys() if old_files.get(k) != new_files.get(k))


def backup(source, target):
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def cleanup(state, keys):
    """Remove only individually known private files; leave unrecognized entries untouched."""
    staging = state / "pending"
    plain(staging)
    for section in ("new", "old"):
        base = staging / section
        plain(base)
        plain(base / PICTURES)
        for key in keys:
            path = base / key
            plain(path)
            path.unlink(missing_ok=True)
        for path in (base / PICTURES, base):
            if path.exists():
                path.rmdir()
    if staging.exists():
        staging.rmdir()
    (state / "pending.json").unlink()


def recover(folder, state, file_digest):
    pending = state / "pending.json"
    if not pending.exists():
        return False
    journal = read_json(pending)
    old = validate_snapshot(journal["old"]) if journal["old"] else None
    new = validate_snapshot(journal["new"])
    keys = delta(old, new)
    receipt = state / "current.json"
    already_committed = receipt.exists() and read_json(receipt) == new
    if already_committed:
        validate_tree(folder, new, file_digest)
    elif journal["phase"] == "ready":
        if old is None:
            if folder.exists():
                # First publish installs the fully verified folder with one rename.
                validate_tree(folder, new, file_digest)
                write_json(receipt, new)
        else:
            plain(folder / PICTURES)
            old_files, new_files = flat(old), flat(new)
            # Restore removed images before the old MD; retire newly added images last.
            order = sorted(keys, key=lambda k: 2 if k not in old_files else int(k == old["md_name"]))
            for key in order:
                target = folder / key
                plain(target)
                current = file_digest(target) if target.is_file() else None
                if current == old_files.get(key):
                    continue
                if current != new_files.get(key):
                    raise ValueError(f"发现未登记的外部更改，保护现场 {target}")
                if key in old_files:
                    source = state / "pending" / "old" / key
                    plain(source)
                    if file_digest(source) != old_files[key]:
                        raise ValueError(f"回滚文件哈希不符 {source}")
                    os.replace(source, target)
                else:
                    target.unlink()
            validate_tree(folder, old, file_digest)
    elif journal["phase"] != "preparing":
        raise ValueError("发布事务阶段无效")
    cleanup(state, keys)
    return True


def publish_incremental(folder, name, markdown, images, file_digest, previous=None):
    new = snapshot_for(name, markdown, images)
    with locked(folder) as state:
        recover(folder, state, file_digest)
        receipt = state / "current.json"
        old = validate_snapshot(read_json(receipt)) if receipt.exists() else previous
        verified = {}
        if old is None and folder.exists():
            # Adopt an untracked legacy package automatically only on an exact match.
            old = new
        if old:
            verified = validate_tree(folder, old, file_digest)
            if not receipt.exists():
                write_json(receipt, old)
        keys = delta(old, new)
        new_files = flat(new)
        old_files = flat(old) if old else {}
        image_keys = set(new_files) - {name}
        result = dict(images_written=len(image_keys.intersection(keys)),
                      images_removed=len(old_files.keys() - new_files.keys()),
                      md_written=name in keys, receipt=str(receipt))
        if not keys:
            return result
        stage = state / "pending"
        plain(stage)
        if stage.exists():
            raise ValueError(f"事务目录已有未登记内容 {stage}")
        pending = state / "pending.json"
        journal = dict(phase="preparing", old=old, new=new)
        write_json(pending, journal)
        try:
            fresh = stage / "new"
            (fresh / PICTURES).mkdir(parents=True)
            if old:
                (stage / "old" / PICTURES).mkdir(parents=True)
            sources = {f"{PICTURES}/{image.path.name}": image.path for image in images}
            for key in keys:
                if key in old_files:
                    backup(folder / key, stage / "old" / key)
                if key in new_files:
                    if key == name:
                        (fresh / key).write_bytes(markdown)
                    else:
                        shutil.copyfile(sources[key], fresh / key)
                    if file_digest(fresh / key) != new_files[key]:
                        raise ValueError(f"暂存文件与审定版本不一致 {key}")
            journal["phase"] = "ready"
            write_json(pending, journal)
            if old:
                # Keep all images referenced by either MD available until the new MD lands.
                for key in sorted(keys, key=lambda k: 2 if k not in new_files else int(k == name)):
                    if key in new_files:
                        os.replace(fresh / key, folder / key)
                    else:
                        (folder / key).unlink()
            else:
                fresh.rename(folder)
            validate_tree(folder, new, file_digest, verified)
            write_json(receipt, new)
        except BaseException:
            recover(folder, state, file_digest)
            raise
        cleanup(state, keys)
        return result
