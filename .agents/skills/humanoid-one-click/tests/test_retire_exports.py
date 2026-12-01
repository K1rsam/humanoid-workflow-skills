import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import retire_exports as tool


class RetireExports(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.final = self.root / "当前" / "剧"
        pics = self.final / tool.tx.PICTURES
        pics.mkdir(parents=True)
        self.name = "剧_全剧提示词_最终版.md"
        self.image = pics / "角色-甲.png"
        self.image.write_bytes(b"approved image bytes")
        md = self.final / self.name
        md.write_text("@[甲CH]", encoding="utf8")
        self.snapshot = dict(schema=tool.tx.SCHEMA, md_name=self.name, md_sha256=tool.cache.sha(md),
                             images={self.image.name: tool.cache.sha(self.image)})
        state = tool.tx.state_folder(self.final)
        state.mkdir(parents=True)
        tool.tx.write_json(state / "current.json", self.snapshot)
        self.old = self.root / "已退役"
        shutil.copytree(self.final, self.old)

    def archive(self, prefix="剧/"):
        path = self.root / "旧导出.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for key in tool.tx.flat(self.snapshot):
                archive.write(self.final / key, prefix + key)
        return path

    def check_final(self):
        tool.tx.validate_tree(self.final, self.snapshot, tool.cache.sha)

    def test_preview_and_apply_directory_wrapper_and_zip(self):
        wrapper = self.root / "导出2"
        shutil.copytree(self.final, wrapper / "交付")
        archive = self.archive()
        args = [sys.executable, "-B", "-X", "utf8", SCRIPTS / "retire_exports.py", "--output", self.final]
        for source in (self.old, wrapper, archive):
            args += ["--retired", source]
        preview = subprocess.run(args, capture_output=True)
        self.assertEqual(0, preview.returncode, preview.stderr)
        self.assertEqual(["VERIFIED"] * 3, [r["status"] for r in json.loads(preview.stdout)["copies"]])
        self.assertTrue(all(p.exists() for p in (self.old, wrapper, archive)))
        result = subprocess.run([*args, "--apply"], capture_output=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(["RETIRED"] * 3, [r["status"] for r in json.loads(result.stdout)["copies"]])
        self.assertFalse(any(p.exists() for p in (self.old, wrapper, archive)))
        self.check_final()

    def test_all_paths_checked_before_any_removals(self):
        changed = self.root / "旧版"
        shutil.copytree(self.final, changed)
        picture = changed / tool.tx.PICTURES / self.image.name
        picture.write_bytes(b"unique")
        with self.assertRaisesRegex(ValueError, "内容不同"):
            tool.run(self.final, [self.old, changed], True)
        self.assertEqual(b"unique", picture.read_bytes())
        self.assertTrue(self.old.exists())
        picture.write_bytes(self.image.read_bytes())
        (changed / "备注.txt").touch()
        with self.assertRaisesRegex(ValueError, "额外"):
            tool.run(self.final, [self.old, changed], True)
        self.assertTrue(self.old.exists())
        self.check_final()

    def test_bad_archive_members_kept(self):
        for bad in ("../用户文件", "other/file", "剧/引用图片/额外.png"):
            archive = self.archive()
            with zipfile.ZipFile(archive, "a") as f:
                f.writestr(bad, b"keep")
            self.assertEqual("KEPT_ZIP", tool.run(self.final, [archive], True)["copies"][0]["status"])
            self.assertTrue(archive.exists())
        archive = self.archive(prefix="")
        with zipfile.ZipFile(archive, "a") as f:
            link = zipfile.ZipInfo("链接")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            f.writestr(link, "unique")
        self.assertEqual("KEPT_ZIP", tool.run(self.final, [archive], True)["copies"][0]["status"])

    def test_optional_known_archive_hash_mismatch_and_comment(self):
        archive = self.archive()
        result = tool.run(self.final, [archive, self.old], True, zip_hashes=["0" * 64])
        self.assertEqual(["KEPT_ZIP", "RETIRED"], [x["status"] for x in result["copies"]])
        self.assertTrue(archive.exists())
        with zipfile.ZipFile(archive, "a") as f:
            f.comment = b"unique notes"
        self.assertEqual("KEPT_ZIP", tool.run(self.final, [archive], True)["copies"][0]["status"])

    def test_mixed_edition_keeps_old_text_different_and_unique_images_with_index(self):
        (self.old / self.name).write_bytes(b"old markdown")
        pics = self.old / tool.tx.PICTURES
        for name in ["场景-异版.png", "道具-旧版独有.png"]:
            (pics / name).write_bytes(b"old-only")
        name = "场景-异版.png"
        (self.final / tool.tx.PICTURES / name).write_bytes(b"changed")
        self.snapshot["images"][name] = tool.cache.sha(self.final / tool.tx.PICTURES / name)
        tool.tx.write_json(tool.tx.state_folder(self.final) / "current.json", self.snapshot)
        preview = tool.run(self.final, [self.old], matching_images=True)["copies"][0]
        self.assertEqual((1, 2), (preview["matching_images"], preview["preserved_images"]))
        self.assertTrue((pics / self.image.name).exists())
        recreated = self.root / "后来放回的图片.png"
        recreated.write_bytes(self.image.read_bytes())
        row = tool.run(self.final, [self.old], True, True)["copies"][0]
        self.assertFalse((pics / self.image.name).exists())
        self.assertEqual(b"old markdown", (self.old / self.name).read_bytes())
        self.assertEqual(b"old-only", (pics / name).read_bytes())
        self.assertEqual(b"old-only", (pics / "道具-旧版独有.png").read_bytes())
        index = tool.tx.read_json(Path(row["index"]))
        self.assertEqual({self.image.name: tool.cache.sha(self.image)}, index["matches"])
        self.assertEqual(str(self.final), index["canonical"])
        self.assertEqual(0, tool.run(self.final, [self.old], True, True)["copies"][0]["removed_logical_bytes"])
        recreated.rename(pics / self.image.name)
        with self.assertRaisesRegex(ValueError, "已变化"):
            tool.run(self.final, [self.old], True, True)
        self.assertTrue((pics / self.image.name).exists())
        self.check_final()

    def test_mixed_interruption_and_new_user_file(self):
        (self.old / self.name).write_bytes(b"old")
        name = "场景-乙.png"
        for root in (self.final, self.old):
            (root / tool.tx.PICTURES / name).write_bytes(b"shared")
        self.snapshot["images"][name] = tool.cache.sha(self.final / tool.tx.PICTURES / name)
        tool.tx.write_json(tool.tx.state_folder(self.final) / "current.json", self.snapshot)
        original = Path.unlink
        def interrupt(path, *args, **kwargs):
            original(path, *args, **kwargs)
            if path.suffix == ".png":
                raise OSError("interruption")
        with mock.patch.object(Path, "unlink", interrupt), self.assertRaisesRegex(OSError, "interruption"):
            tool.run(self.final, [self.old], True, True)
        pics = self.old / tool.tx.PICTURES
        self.assertEqual(1, len(list(pics.iterdir())))
        user = pics / "道具-新文件.png"
        user.write_bytes(b"new user bytes")
        with self.assertRaisesRegex(ValueError, "已变化"):
            tool.run(self.final, [self.old], True, True)
        self.assertEqual(b"new user bytes", user.read_bytes())
        user.unlink()
        row = tool.run(self.final, [self.old], True, True)["copies"][0]
        self.assertEqual(1, row["matching_images"])
        self.assertEqual([], list(pics.iterdir()))
        self.check_final()

    def test_mixed_scope_protected_and_foreign_publication(self):
        wrapper = self.root / "包装目录"
        self.old.rename(wrapper)
        base = wrapper / "前次发布"
        base.mkdir()
        for entry in [wrapper / self.name, wrapper / tool.tx.PICTURES]:
            entry.rename(base / entry.name)
        (base / self.name).write_bytes(b"old edition")
        with self.assertRaisesRegex(ValueError, "重叠"):
            tool.run(self.final, [wrapper], True, True, protect=[base / tool.tx.PICTURES])
        old_state = tool.tx.state_folder(wrapper)
        old_state.mkdir(parents=True)
        other = {**self.snapshot, "md_name": "别剧_全剧提示词_最终版.md"}
        tool.tx.write_json(old_state / "current.json", other)
        with self.assertRaisesRegex(ValueError, "另属"):
            tool.run(self.final, [wrapper], True, True)
        self.assertTrue((base / tool.tx.PICTURES / self.image.name).exists())

    def test_formal_edits_overlap_missing_receipt_and_pending_protected(self):
        for paths in ([self.final], [self.final.parent], [self.old, self.old / tool.tx.PICTURES]):
            with self.assertRaises(ValueError):
                tool.run(self.final, paths, True)
        state = tool.tx.state_folder(self.final)
        pending = state / "pending.json"
        pending.touch()
        with self.assertRaisesRegex(ValueError, "恢复"):
            tool.run(self.final, [self.old], True)
        pending.unlink()
        self.image.write_bytes(b"formal edit")
        with self.assertRaisesRegex(ValueError, "哈希"):
            tool.run(self.final, [self.old], True)
        (state / "current.json").unlink()
        with self.assertRaisesRegex(ValueError, "缺少"):
            tool.run(self.final, [self.old], True)
        self.assertTrue(self.old.exists())

    def test_retry_after_one_file_unlinked(self):
        original = Path.unlink
        def interrupt(path, *args, **kwargs):
            original(path, *args, **kwargs)
            if path.suffix in (".md", ".png"):
                raise OSError("interruption")
        with mock.patch.object(Path, "unlink", interrupt), self.assertRaisesRegex(OSError, "interruption"):
            tool.run(self.final, [self.old], True)
        self.assertFalse(self.old.exists())
        staged, = self.root.glob(".humanoid-retiring-*")
        unknown = staged / "用户.txt"
        unknown.touch()
        with self.assertRaisesRegex(ValueError, "额外"):
            tool.run(self.final, [self.old], True)
        self.assertTrue(unknown.exists())
        unknown.unlink()
        self.assertEqual("RETIRED", tool.run(self.final, [self.old], True)["copies"][0]["status"])
        self.assertFalse(staged.exists())
        self.check_final()

    def test_redirected_ancestor_preserved(self):
        redirect = self.root / "redirect"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(self.root), str(redirect))
        else:
            redirect.symlink_to(self.root, target_is_directory=True)
        try:
            with self.assertRaisesRegex(ValueError, "重解析"):
                tool.run(self.final, [redirect / self.old.name], True)
            self.assertTrue(self.old.exists())
        finally:
            if os.name == "nt":
                redirect.rmdir()
            else:
                redirect.unlink()

    @unittest.skipUnless(os.name == "nt", "NTFS named stream")
    def test_untracked_alternate_stream_kept(self):
        extra = Path(str(self.old / self.name) + ":user-notes")
        extra.write_bytes(b"unique")
        with self.assertRaisesRegex(ValueError, "额外数据流"):
            tool.run(self.final, [self.old], True)
        self.assertEqual(b"unique", extra.read_bytes())


if __name__ == "__main__":
    unittest.main()
