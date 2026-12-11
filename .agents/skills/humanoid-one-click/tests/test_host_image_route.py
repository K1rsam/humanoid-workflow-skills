import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/host_image_route.py"
SPEC = importlib.util.spec_from_file_location("host_image_route", SCRIPT)
route = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(route)


@unittest.skipUnless(os.name == "nt", "Windows junctions")
class HostImageRouteTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="route-fixture-")))
        self.project = self.base / "project"
        self.project.mkdir()
        self.host = self.base / "generated_images"
        self.host.mkdir()
        self.thread = str(uuid.uuid4())
        self.source = self.host / self.thread
        self.target = self.project / "宿主原图" / self.thread
        self.other_thread = self.host / str(uuid.uuid4())
        self.other_thread.mkdir()
        (self.other_thread / "other.png").write_bytes(b"keep-media")
        self.other_project = self.project / "script.md"
        self.other_project.write_text("keep-script", encoding="utf-8")
        self.args = SimpleNamespace(project=self.project, thread=self.thread, host_root=self.host, command="route-new")

    def tearDown(self):
        self.assertEqual((self.other_thread / "other.png").read_bytes(), b"keep-media")
        self.assertEqual(self.other_project.read_text(encoding="utf-8"), "keep-script")
        if self.source.is_junction():
            self.source.rmdir()

    def cli(self, command="route-new", thread=None, project=None):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), command, "--project",
                            str(project or self.project), "--thread", thread or self.thread,
                            "--host-root", str(self.host)], capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_empty_existing_host_new_target_and_others(self):
        self.source.mkdir()
        self.assertEqual(self.cli("inspect")["status"], "AVAILABLE")
        self.assertFalse(self.target.exists())
        result = self.cli()
        self.assertEqual((result["status"], result["png_probe"], result["reused"]), ("ROUTED","PASS",False))
        self.assertTrue(self.source.is_junction())
        self.assertEqual(self.source.resolve(strict=True), self.target)
        self.assertEqual(list(self.source.iterdir()), [])
        sample = self.source / "own-fixture.png"
        sample.write_bytes(route.png_probe())
        self.assertEqual((self.target / sample.name).read_bytes(), route.png_probe())
        self.assertEqual(self.cli("inspect")["status"], "LINK_PRESENT")
        self.assertTrue(self.cli()["reused"])
        self.assertEqual([p.name for p in self.target.iterdir()], [sample.name])

    def test_source_mixed(self):
        self.source.mkdir()
        sample = self.source / "original.png"
        sample.write_bytes(b"preserve")
        self.assertEqual(self.cli()["status"], "LOCAL_FALLBACK")
        self.assertFalse(self.source.is_junction())
        self.assertFalse(self.target.exists())
        self.assertEqual(sample.read_bytes(), b"preserve")

    def test_existing_target_is_not_adopted(self):
        self.target.mkdir(parents=True)
        sample = self.target / "untracked"
        sample.write_text("protect", encoding="utf-8")
        self.assertEqual(self.cli()["status"], "LOCAL_FALLBACK")
        self.assertFalse(self.source.exists())
        self.assertEqual(sample.read_text(encoding="utf-8"), "protect")

    def test_other_or_dangling_junction(self):
        import _winapi
        other = self.base / "different"
        other.mkdir()
        _winapi.CreateJunction(str(other), str(self.source))
        self.assertEqual(self.cli()["status"], "LOCAL_FALLBACK")
        self.assertEqual(self.source.resolve(strict=True), other)
        other.rmdir()
        self.assertTrue(os.path.lexists(self.source))
        self.assertEqual(self.cli()["status"], "LOCAL_FALLBACK")
        self.assertTrue(os.path.lexists(self.source))
        self.assertFalse(self.target.exists())

    def test_failed_probe_restores_empty_physical_source(self):
        self.source.mkdir()
        with patch.object(route, "verify_probe", side_effect=PermissionError("injected refusal")), \
                self.assertRaises(PermissionError):
            route.route(self.args)
        self.assertTrue(self.source.is_dir())
        self.assertFalse(self.source.is_junction())
        self.assertEqual(list(self.source.iterdir()), [])
        self.assertEqual(self.cli()["status"], "ROUTED")

    def test_invalid_thread_project_and_duplicate_processes(self):
        self.assertEqual(self.cli(thread="../outside")["status"], "LOCAL_FALLBACK")
        self.assertEqual(self.cli(project=self.host)["status"], "LOCAL_FALLBACK")
        # Both contenders enter before a successful result is consumed.
        command=[sys.executable, "-B", "-X", "utf8", str(SCRIPT), "route-new", "--project",
                 str(self.project), "--thread", self.thread, "--host-root", str(self.host)]
        jobs=[subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
              for _ in range(2)]
        results=[json.loads(p.communicate(timeout=15)[0]) for p in jobs]
        self.assertEqual([r["status"] for r in results], ["ROUTED"]*2)
        self.assertEqual(sorted(r["reused"] for r in results),[False, True])
        self.assertEqual(list(self.target.iterdir()), [])


    def setup_output(self):
        self.source.mkdir(exist_ok=True)
        self.file = self.source / ("exec-" + str(uuid.uuid4()) + ".png")
        self.file.write_bytes(route.png_probe())
        import hashlib
        self.digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.canonical = self.project / "宿主原图" / "sha256" / (self.digest + ".png")
        self.task = "native-fixture-job"
        self.receipt = self.project / "receipt.json"
        self.confirm = {"project": str(self.project), "source": str(self.file), "thread": self.thread,
                        "task": self.task, "completed": True, "exclusive_project": True,
                        "readers":"read_only_or_replace","sha256": self.digest}
        self.receipt.write_text(json.dumps(self.confirm), encoding="utf-8")

    def archive(self):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), *self.archive_args()],
                           encoding="utf-8", capture_output=True)
        self.assertEqual(p.returncode,0,p.stderr)
        return json.loads(p.stdout)

    def archive_args(self):
        return [
            "archive-one", "--project", str(self.project), "--host-root", str(self.host),
            "--thread", self.thread, "--task", self.task, "--receipt", str(self.receipt),
            "--source", str(self.file), "--sha256", self.digest,
        ]

    def supports_file_symlinks(self):
        # A Windows directory junction can work even when file symlinks need a privilege.
        probe = self.base / "file-symlink-probe"
        try:
            probe.symlink_to(self.other_project)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                return False
            raise
        probe.unlink()
        return True

    def require_file_symlinks(self):
        if not self.supports_file_symlinks():
            self.skipTest("Windows denied the file symlink probe (WinError 1314)")

    def test_archive_without_symlink_privilege_keeps_original_without_copy(self):
        self.setup_output()
        original = self.file.stat()
        if self.supports_file_symlinks():
            # Exercise the same CLI error path on development hosts with symlink privileges.
            import ctypes
            with patch.object(sys, "argv", [str(SCRIPT), *self.archive_args()]), \
                    patch.object(os, "symlink", side_effect=ctypes.WinError(1314)), \
                    patch("builtins.print") as output:
                route.main()
            output.assert_called_once()
            result = json.loads(output.call_args.args[0])
        else:
            result = self.archive()
        self.assertEqual(result["status"], "LOCAL_FALLBACK", result)
        self.assertIn("1314", result["reason"])
        self.assertFalse(self.file.is_symlink())
        self.assertTrue(os.path.samestat(original, self.file.stat()))
        self.assertEqual(self.file.read_bytes(), route.png_probe())
        self.assertEqual(list(self.source.iterdir()), [self.file])
        self.assertEqual(list(self.canonical.parent.glob("*")), [])

    def test_archive_preserves_old_name_and_replacement_independence(self):
        self.require_file_symlinks()
        self.setup_output()
        neighbor = self.source / "another.bin"
        neighbor.write_bytes(b"keep")
        first = self.archive()
        self.assertEqual(first["status"],"ARCHIVED",first)
        self.assertFalse(first["reused"])
        self.assertTrue(self.archive()["reused"])
        self.assertEqual(self.file.resolve(strict=True),self.canonical)
        self.assertEqual(self.file.read_bytes(),route.png_probe())
        with self.assertRaises(PermissionError):
            self.file.write_bytes(b"unexpected overwrite")
        newer = self.source / "new-result.tmp"
        newer.write_bytes(b"separate-new-result")
        os.replace(newer,self.file)
        self.assertFalse(self.file.is_symlink())
        self.assertEqual(self.canonical.read_bytes(),route.png_probe())
        self.assertEqual(self.file.read_bytes(),b"separate-new-result")
        self.assertEqual(neighbor.read_bytes(),b"keep")

    def test_archive_keep_and_scope_and_hash_gate(self):
        self.setup_output()
        keep = self.project/"宿主原图"/"原位保留.json"
        keep.parent.mkdir()
        keep.write_text(json.dumps({"keep":[{"thread":self.thread,"name":self.file.name}]}),encoding="utf-8")
        self.assertEqual(self.archive()["status"],"KEPT_IN_PLACE")
        self.assertFalse(self.file.is_symlink())
        keep.unlink()
        self.receipt.write_text(json.dumps({**self.confirm,"exclusive_project":False}),encoding="utf-8")
        self.assertEqual(self.archive()["status"],"LOCAL_FALLBACK")
        self.receipt.write_text(json.dumps(self.confirm),encoding="utf-8")
        self.file.write_bytes(b"changed")
        self.assertEqual(self.archive()["status"],"LOCAL_FALLBACK")
        self.assertFalse(self.file.is_symlink())
        self.assertFalse(self.canonical.exists())

    def test_archive_refuses_active_writer_or_untrusted_canonical(self):
        self.setup_output()
        with self.file.open("r+b"):
            self.assertEqual(self.archive()["status"],"LOCAL_FALLBACK")
        self.assertFalse(self.file.is_symlink())
        self.canonical.parent.mkdir(parents=True,exist_ok=True)
        self.canonical.write_bytes(b"unrelated")
        self.assertEqual(self.archive()["status"],"LOCAL_FALLBACK")
        self.assertEqual(self.canonical.read_bytes(),b"unrelated")
        self.assertEqual(self.file.read_bytes(),route.png_probe())

    def test_archive_competing_producers_and_already_routed(self):
        self.assertEqual(self.cli()["status"],"ROUTED")
        self.setup_output()
        result = self.archive()
        self.assertEqual(result["status"],"PROJECT_ORIGINAL",result)
        self.assertFalse(self.canonical.exists())
        self.assertEqual(Path(result["canonical"]),self.target/self.file.name)


    def test_stage_failure_returns_pinned_copy_and_retry_reuses(self):
        self.require_file_symlinks()
        self.setup_output()
        a = SimpleNamespace(project=self.project, thread=self.thread, task=self.task,
                            source=self.file, sha256=self.digest, receipt=self.receipt, host_root=self.host)
        with patch.object(route,"replace_open_output",side_effect=PermissionError("injected failure")):
            result = route.archive_file(a)
        self.assertEqual(result["status"],"LOCAL_FALLBACK")
        self.assertEqual(result["pending_canonical"],str(self.canonical))
        self.assertFalse(self.file.is_symlink())
        self.assertEqual(list(self.canonical.parent.iterdir()),[self.canonical])
        self.assertEqual(list(self.source.iterdir()),[self.file])
        result = self.archive()
        self.assertTrue(result["reused"])
        self.assertEqual(result["status"],"ARCHIVED")

    def test_png_with_valid_chunks_but_unreadable_pixels(self):
        self.setup_output()
        import hashlib, struct, zlib
        from PIL import Image
        p=route.png_probe()
        offset=p.index(b"IDAT")
        size=int.from_bytes(p[offset-4:offset],"big")
        invalid=b"not-a-valid-deflate-stream"
        corrupt=(p[:offset-4] + struct.pack(">I",len(invalid)) + b"IDAT" + invalid
                 + struct.pack(">I",zlib.crc32(b"IDAT"+invalid)) + p[offset+size+8:])
        self.file.write_bytes(corrupt)
        with Image.open(self.file) as im:
            im.verify()
        self.digest=hashlib.sha256(corrupt).hexdigest()
        self.receipt.write_text(json.dumps({**self.confirm,"sha256":self.digest}),encoding="utf-8")
        self.assertEqual(self.archive()["status"],"LOCAL_FALLBACK")
        self.assertFalse(self.file.is_symlink())
        self.assertFalse(list((self.project/"宿主原图"/"sha256").glob("*.png")))

    def test_other_source_link_protected(self):
        self.require_file_symlinks()
        self.setup_output()
        self.file.unlink()
        unique=self.other_thread/"unique"
        unique.write_bytes(route.png_probe())
        self.file.symlink_to(unique)
        self.assertEqual(self.archive()["status"],"LOCAL_FALLBACK")
        self.assertEqual(self.file.resolve(),unique)


    def test_rename_all_utf16_alignments_with_poison_after_declared_buffer(self):
        self.require_file_symlinks()
        import ctypes
        from ctypes import wintypes as w
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        real = kernel.SetFileInformationByHandle
        real.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD]
        real.restype = w.BOOL
        class Header(ctypes.Structure):
            _fields_ = [("Flags", w.DWORD), ("RootDirectory", w.HANDLE),
                        ("FileNameLength", w.DWORD), ("FileName", ctypes.c_ushort * 1)]
        holder = self.project / "中文迁移：原位兼容🌲"
        holder.mkdir()
        expected = holder / "内容正本.png"
        expected.write_bytes(b"verified")
        for residue in range(4):
            with self.subTest(utf16_units_mod4=residue):
                leaf = "执行件🌲样例"
                n = len(str(holder / (leaf + ".png")).encode("utf-16-le")) // 2
                old = holder / (leaf + "甲" * ((residue - n) % 4) + ".png")
                old.write_bytes(b"original")
                tmp = holder / "准备重命名.tmp"
                tmp.symlink_to(expected)
                encoded = str(old).encode("utf-16-le")
                def guarded(handle, kind, info, size):
                    after = "?invalid".encode("utf-16-le")
                    arena = ctypes.create_string_buffer(size + len(after) + 2)
                    ctypes.memmove(arena, info, size)
                    ctypes.memmove(ctypes.addressof(arena) + size, after, len(after))
                    h = Header.from_buffer(arena)
                    offset = Header.FileName.offset
                    self.assertEqual(h.FileNameLength, len(encoded))
                    self.assertEqual(h.RootDirectory, None)
                    self.assertGreaterEqual(size, offset + len(encoded) + 2)
                    self.assertEqual(arena.raw[offset:offset + len(encoded) + 2], encoded + b"\0\0")
                    return real(handle, kind, ctypes.byref(arena), size)
                fake = SimpleNamespace(CreateFileW=kernel.CreateFileW,CloseHandle=kernel.CloseHandle,
                                       SetFileInformationByHandle=guarded)
                with route.read_without_writers(old) as old_handle:
                    with patch.object(ctypes, "WinDLL", return_value=fake):
                        route.replace_open_output(tmp, old)
                    self.assertEqual(old_handle.read(), b"original")
                self.assertEqual(old.resolve(), expected)
                self.assertFalse(os.path.lexists(tmp))
                self.assertEqual(set(holder.iterdir()), {old, expected})
                old.unlink()

    def test_rename_rejects_false_win32_success(self):
        self.require_file_symlinks()
        import ctypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        old = self.project / "原图.png"
        old.write_bytes(b"original")
        target=self.project / "正本.png"
        target.write_bytes(b"new")
        stage=self.project / "暂存.tmp"
        stage.symlink_to(target)
        def false_success(handle,kind,info,size):
            return 1
        fake=SimpleNamespace(CreateFileW=kernel.CreateFileW,CloseHandle=kernel.CloseHandle,
                             SetFileInformationByHandle=false_success)
        with patch.object(ctypes,"WinDLL",return_value=fake), self.assertRaises(route.LocalFallback):
            route.replace_open_output(stage, old)
        self.assertEqual(old.read_bytes(),b"original")
        self.assertEqual(stage.resolve(),target)


if __name__ == "__main__":
    unittest.main()
