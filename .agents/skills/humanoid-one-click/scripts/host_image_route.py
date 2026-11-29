"""Route one new Codex ImageGen thread to a fixed local project drive on Windows."""
from __future__ import annotations

import argparse
import contextlib
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import uuid
import zlib


class LocalFallback(Exception):
    """Native generation can proceed at its normal location."""


def png_probe():
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))
    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"\0\x35\x7b\xb1")) + chunk(b"IEND", b""))


def thread_key(value):
    try:
        parsed = str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise LocalFallback("需要实际原生生图会话的完整 UUID")
    if parsed != value.lower():
        raise LocalFallback("会话 ID 须用带连字符的完整 UUID")
    return parsed


def fixed_path(value):
    raw = os.fspath(value)
    if raw.startswith("\\\\?\\") and raw[5:7] == ":\\":
        raw = raw[4:]
    path = Path(raw)
    if (not path.is_absolute() or len(path.drive) != 2 or path.drive[1] != ":"
            or path == Path(path.anchor) or ".." in path.parts):
        raise LocalFallback(f"需要本机固定盘上的绝对目录 {path}")
    if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3:
        raise LocalFallback(f"目标卷未确认是本机在线固定盘 {path.anchor}")
    return path


def plain_directory(path, *, missing=False):
    for part in reversed((path, *path.parents)):
        try:
            st = part.lstat()
        except FileNotFoundError:
            if missing and part == path:
                return
            raise
        if (not stat.S_ISDIR(st.st_mode) or
                st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise LocalFallback(f"路径包含文件或已有重解析目录 {part}")


def junction_to(source, dest):
    try:
        st = source.lstat()
        if st.st_reparse_tag != stat.IO_REPARSE_TAG_MOUNT_POINT:
            return False
        return source.resolve(strict=True) == dest
    except FileNotFoundError:
        return False


@contextlib.contextmanager
def thread_lock(path):
    # One mutex even for competing projects requesting the same host thread.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateMutexW
    create.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    create.restype = wintypes.HANDLE
    wait = kernel.WaitForSingleObject
    wait.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    wait.restype = wintypes.DWORD
    release = kernel.ReleaseMutex
    release.argtypes = [wintypes.HANDLE]
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    name = hashlib.sha256(os.path.normcase(str(path)).encode("utf-8")).hexdigest()
    handle = create(None, False, "Local\\HumanoidImageRoute-" + name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if wait(handle, 3000) not in (0, 0x80):  # acquired or abandoned
            raise LocalFallback("同一会话的路由正在处理")
        try:
            yield
        finally:
            release(handle)
    finally:
        close(handle)


def verify_probe(source, dest):
    import msvcrt

    payload = png_probe()
    # O_TEMPORARY asks Windows to delete the scratch image on last handle close.
    with tempfile.NamedTemporaryFile(dir=source, prefix=".image-route-probe-", suffix=".png") as via_host:
        via_host.write(payload)
        via_host.flush()
        os.fsync(via_host.fileno())
        host_probe = Path(via_host.name)
        real_probe = dest / host_probe.name
        handle = msvcrt.get_osfhandle(via_host.fileno())
        # nt._getfinalpathname opens the pathname itself; query the exact handle
        # here to retain the original delete-sharing mode.
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        get_final = kernel.GetFinalPathNameByHandleW
        get_final.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        get_final.restype = wintypes.DWORD
        name = ctypes.create_unicode_buffer(32768)
        size = get_final(handle, name, len(name), 0)
        if not size or size >= len(name) or fixed_path(name.value) != real_probe:
            raise LocalFallback("探针在宿主端打开后的物理路径与项目目标不符")
        with os.fdopen(os.open(real_probe, os.O_RDONLY | os.O_BINARY | os.O_TEMPORARY), "rb") as via_project:
            if (not os.path.samestat(os.fstat(via_host.fileno()), os.fstat(via_project.fileno()))
                    or via_project.read() != payload):
                raise LocalFallback("从项目目标读取的探针内容或文件身份不符")
    if os.path.lexists(host_probe) or os.path.lexists(real_probe):
        raise LocalFallback("探针尚未清除")


def route(args):
    if os.name != "nt":
        raise LocalFallback("当前宿主不支持 Windows 目录联接")
    import _winapi

    thread = thread_key(args.thread or os.environ.get("CODEX_THREAD_ID"))
    configured_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    root = fixed_path(args.host_root or configured_home / "generated_images")
    if root.name.casefold() != "generated_images":
        raise LocalFallback("宿主根目录末级名称应为 generated_images")
    project = fixed_path(args.project)
    if root.is_relative_to(project) or project.is_relative_to(root):
        raise LocalFallback("项目工作目录与宿主缓存根目录须相互独立")
    source = root / thread
    raw_base = project / "宿主原图"
    dest = raw_base / thread
    paths = {"host_thread_path": str(source), "project_originals": str(dest), "thread_id": thread}
    with thread_lock(source):
        plain_directory(project)
        plain_directory(root, missing=True)
        plain_directory(raw_base, missing=True)
        if raw_base.exists():
            plain_directory(dest, missing=True)
        correct = junction_to(source, dest)
        existed = os.path.lexists(source)
        if existed and not correct:
            plain_directory(source)
            if next(source.iterdir(), None) is not None:
                raise LocalFallback("宿主会话目录已有文件，保留现有路由")
        if not correct and dest.exists() and next(dest.iterdir(), None) is not None:
            raise LocalFallback("项目目标目录已有内容，保留现有数据")
        if args.command == "inspect":
            return {"status": "LINK_PRESENT" if correct else "AVAILABLE", **paths}
        if not hasattr(_winapi, "CreateJunction"):
            raise LocalFallback("当前 Python 未提供 Windows 目录联接入口")
        created = False
        try:
            if not correct:
                root.mkdir(exist_ok=True)
                raw_base.mkdir(exist_ok=True)
                dest.mkdir(exist_ok=True)
                plain_directory(root)
                plain_directory(dest)
                if next(dest.iterdir(), None) is not None:
                    raise LocalFallback("建立联接前项目目标目录已被占用")
                if existed:
                    source.rmdir()  # a verified empty physical UUID directory
                _winapi.CreateJunction(str(dest), str(source))
                created = True
            if not junction_to(source, dest):
                raise LocalFallback("宿主目录未连到指定项目目录")
            verify_probe(source, dest)
        except (OSError, ValueError, LocalFallback):
            # Only remove a link just created here, if no real output arrived.
            if created and junction_to(source, dest) and next(dest.iterdir(), None) is None:
                source.rmdir()
            if existed and not os.path.lexists(source):
                source.mkdir(exist_ok=True)
            raise
        return {"status": "ROUTED", "reused": correct, "png_probe": "PASS", **paths}


def stream_hash(f):
    f.seek(0)
    digest = hashlib.sha256()
    while block := f.read(1024 * 1024):
        digest.update(block)
    return digest.hexdigest()


@contextlib.contextmanager
def read_without_writers(path):
    import msvcrt
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    op = kernel.CreateFileW
    op.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    op.restype = wintypes.HANDLE
    # GENERIC_READ, share READ | DELETE, OPEN_EXISTING. Writers sharing this file
    # must be finished. DELETE sharing lets us atomically replace our own pathname.
    handle = op(str(path), 0x80000000, 5, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        close = kernel.CloseHandle
        close.argtypes = [wintypes.HANDLE]
        close(handle)
        raise
    with os.fdopen(fd, "rb") as f:
        yield f


def replace_open_output(stage, source):
    """Rename the file symlink itself while retaining the deny-write reader on the old file."""
    link_before = stage.lstat()
    expected_target = stage.readlink()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    # DELETE, share all, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT.
    h = create(str(stage), 0x10000, 7, None, 3, 0x00200000, None)
    if h == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        name = str(source)
        name_bytes = name.encode("utf-16-le")
        class RenameInfo(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("RootDirectory", wintypes.HANDLE),
                        ("FileNameLength", wintypes.DWORD), ("FileName", ctypes.c_byte * (len(name_bytes) + 2))]
        # FILE_RENAME_FLAG_REPLACE_IF_EXISTS | FILE_RENAME_FLAG_POSIX_SEMANTICS.
        # On filesystems without this primitive retain the ordinary source.
        info = RenameInfo(3, None, len(name_bytes))
        # Win32 can scan the absolute DOS path for a wide NUL even with FileNameLength set.
        # Reserve and write it inside dwBufferSize. FileNameLength excludes these two bytes.
        terminated = name_bytes + b"\x00\x00"
        ctypes.memmove(ctypes.addressof(info) + RenameInfo.FileName.offset, terminated, len(terminated))
        rename = kernel.SetFileInformationByHandle
        rename.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD]
        rename.restype = wintypes.BOOL
        if not rename(h, 22, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if (os.path.lexists(stage) or not source.is_symlink() or source.readlink() != expected_target
                or not os.path.samestat(link_before, source.lstat())):
            raise LocalFallback("Windows 返回重命名成功，但原路径与暂存链接身份不一致，请按任务回执核查")
    finally:
        close = kernel.CloseHandle
        close.argtypes = [wintypes.HANDLE]
        close(h)



def regular_file(path):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise LocalFallback(f"需要实际普通文件 {path}")
    return st


def direct_file_link(path, dest):
    return path.is_symlink() and fixed_path(path.readlink()) == dest


def verify_png(f, expected):
    from PIL import Image
    if stream_hash(f) != expected:
        raise LocalFallback("实图哈希与回执不符")
    f.seek(0)
    with Image.open(f) as im:
        if im.format != "PNG":
            raise LocalFallback("文件不是 PNG")
        im.verify()
    f.seek(0)
    with Image.open(f) as im:
        im.load()


def pinned_canonical(path, expected, via=None):
    st = regular_file(path)
    if not st.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
        raise LocalFallback(f"同名正本未设置只读，保留现场 {path}")
    with read_without_writers(via or path) as f:
        if not os.path.samestat(os.fstat(f.fileno()), st):
            raise LocalFallback("原路径读取的文件与项目正本身份不同")
        verify_png(f, expected)


def archive_file(args):
    if os.name != "nt":
        raise LocalFallback("当前宿主不支持 Windows 单结果路由")
    if not args.source or not args.sha256 or not args.task or not args.receipt:
        raise LocalFallback("单结果归档需要实际任务、来源 PNG、SHA-256 和已完成回执")
    expected = args.sha256
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise LocalFallback("预期 SHA-256 必须为完整小写十六进制")
    thread = thread_key(args.thread or os.environ.get("CODEX_THREAD_ID"))
    project = fixed_path(args.project)
    root = fixed_path(args.host_root or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "generated_images")
    if root.name.casefold() != "generated_images" or root.is_relative_to(project) or project.is_relative_to(root):
        raise LocalFallback("项目与实际 generated_images 根路径须相互独立")
    host = root / thread
    source = fixed_path(args.source)
    if source.parent != host or source.suffix != ".png" or not source.stem.startswith("exec-"):
        raise LocalFallback("来源须为该会话回执中的具体 exec-UUID.png")
    thread_key(source.stem[5:])
    require = json.loads(Path(args.receipt).read_text(encoding="utf-8-sig"))
    if (not isinstance(require, dict) or fixed_path(require.get("project", "")) != project
            or fixed_path(require.get("source", "")) != source or require.get("task") != args.task
            or require.get("thread") != thread or require.get("sha256") != expected
            or require.get("completed") is not True or require.get("exclusive_project") is not True
            or require.get("readers") != "read_only_or_replace"):
        raise LocalFallback("未能确认本项目独占、已完成、来源哈希或宿主读取兼容性")
    plain_directory(project)
    plain_directory(root)
    raw_base = project / "宿主原图"
    plain_directory(raw_base, missing=True)
    canon_root = raw_base / "sha256"
    dest = canon_root / (expected + ".png")
    info = {"source": str(source), "task": args.task, "thread": thread, "sha256": expected}
    with thread_lock(host), thread_lock(dest):
        keepfile = raw_base / "原位保留.json"
        if os.path.lexists(keepfile):
            regular_file(keepfile)
            keep = json.loads(keepfile.read_text(encoding="utf-8-sig"))["keep"]
            if (not isinstance(keep, list) or
                    not all(isinstance(k, dict) and isinstance(k.get("thread"), str)
                            and isinstance(k.get("name"), str) for k in keep)):
                raise LocalFallback("原位保留清单无效，保留本次文件")
            if any(k["thread"].casefold() == thread and k["name"].casefold() == source.name.casefold() for k in keep):
                return {"status": "KEPT_IN_PLACE", **info}
        if junction_to(host, raw_base / thread):
            plain_directory(raw_base / thread)
            regular_file(source)
            with read_without_writers(source) as f:
                verify_png(f, expected)
            return {"status": "PROJECT_ORIGINAL", "canonical": str(raw_base/thread/source.name), **info}
        plain_directory(host)
        raw_base.mkdir(exist_ok=True)
        canon_root.mkdir(exist_ok=True)
        plain_directory(canon_root)
        if source.is_symlink():
            if not direct_file_link(source, dest):
                raise LocalFallback("来源已指向其他文件")
            pinned_canonical(dest, expected, via=source)
            return {"status": "ARCHIVED", "reused": True, "canonical": str(dest), **info}
        original = regular_file(source)
        if original.st_nlink != 1:
            raise LocalFallback("来源与其他路径共享同一文件，保留原位")
        stage = host / (".image-route-" + source.stem + "-" + expected + ".tmp")
        if os.path.lexists(stage) and not direct_file_link(stage, dest):
            raise LocalFallback("专属暂存名被其他内容占用")
        with read_without_writers(source) as f:
            if not os.path.samestat(original, os.fstat(f.fileno())):
                raise LocalFallback("原图已变化，保留本次来源")
            verify_png(f, expected)
            reused = os.path.lexists(dest)
            durable = False
            if not os.path.lexists(stage):
                stage.symlink_to(dest, target_is_directory=False)
            try:
                if not reused:
                    # Set a no-clobber hard link *on the project volume only*.
                    # The copying handle's temp name disappears even if killed.
                    with tempfile.NamedTemporaryFile(dir=canon_root, prefix=".incoming-") as out:
                        f.seek(0)
                        while block := f.read(1024 * 1024):
                            out.write(block)
                        out.flush()
                        os.fsync(out.fileno())
                        if stream_hash(out) != expected:
                            raise LocalFallback("归档副本哈希不符")
                        os.chmod(out.name, stat.S_IREAD)
                        os.link(out.name, dest)
                        durable = True
                pinned_canonical(dest, expected)
                durable = True
                if not os.path.samestat(original, regular_file(source)):
                    raise LocalFallback("关闭的任务路径已被重新使用，保留当前文件")
                replace_open_output(stage, source)
            except (LocalFallback, OSError, ValueError) as exc:
                if durable:
                    return {"status": "LOCAL_FALLBACK", "pending_canonical": str(dest),
                            "retry": "archive-one", "reason": str(exc), **info}
                raise
            finally:
                if direct_file_link(stage, dest):
                    stage.unlink()
        try:
            if not direct_file_link(source, dest):
                raise LocalFallback("旧名发生变化，请按当前任务回执核对")
            pinned_canonical(dest, expected, via=source)
        except (LocalFallback, OSError, ValueError) as exc:
            return {"status": "LOCAL_FALLBACK", "pending_canonical": str(dest),
                    "retry": "archive-one", "reason": str(exc), **info}
        return {"status": "ARCHIVED", "reused": reused, "canonical": str(dest), **info}



def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=("route-new", "inspect", "archive-one"))
    ap.add_argument("--project", required=True, help="本项目专属且已存在的工作目录")
    ap.add_argument("--thread", help="原生 ImageGen 实际会话 UUID，默认 CODEX_THREAD_ID")
    ap.add_argument("--host-root", help="已核实的 generated_images 路径，默认当前 Codex home")
    ap.add_argument("--task", help="本次已完成的工具任务 ID")
    ap.add_argument("--source", help="该任务实际返回的完整宿主 PNG 路径")
    ap.add_argument("--sha256", help="该结果的已核对字节哈希")
    ap.add_argument("--receipt", help="本次项目归属、关闭与宿主兼容性回执 JSON")
    try:
        args = ap.parse_args()
        result = archive_file(args) if args.command == "archive-one" else route(args)
    except (LocalFallback, OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        result = {"status": "LOCAL_FALLBACK", "reason": str(exc)}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
