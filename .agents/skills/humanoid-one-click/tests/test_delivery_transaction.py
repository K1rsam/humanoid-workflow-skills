"""Exercise real files and process death at the publication boundary."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import export_delivery as exporter


tx = exporter.transaction
TITLE = "测试_全剧提示词_最终版.md"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Publication(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "交付" / "剧"
        self.source = Path(temp.name) / "采用"
        self.source.mkdir()
        self.a = self.source / "角色-甲.png"
        self.b = self.source / "场景-乙.png"
        self.a.write_bytes(b"a1")
        self.b.write_bytes(b"b1")

    def images(self):
        return [exporter.ApprovedImage(p, sha(p)) for p in sorted(self.source.iterdir())]

    def publish(self, md=b"md1", previous=None):
        return exporter.publish(self.folder, TITLE, md, self.images(), sha, previous)

    def test_delta_only_and_removed_image(self):
        self.assertEqual(2, self.publish()["images_written"])
        destination = self.folder / tx.PICTURES / self.b.name
        stamp = destination.stat().st_mtime_ns
        with mock.patch.object(tx.shutil, "copyfile", side_effect=AssertionError("unexpected image copy")):
            self.assertEqual(0, self.publish(b"md2")["images_written"])
            self.assertFalse(self.publish(b"md2")["md_written"])
        self.a.write_bytes(b"a2")
        with mock.patch.object(tx.shutil, "copyfile", wraps=tx.shutil.copyfile) as copies:
            self.assertEqual(1, self.publish(b"md2")["images_written"])
            self.assertEqual(1, len([c for c in copies.call_args_list if Path(c.args[0]).parent == self.source]))
        self.assertEqual(stamp, destination.stat().st_mtime_ns)
        self.a.unlink()
        result = self.publish(b"md3")
        self.assertEqual((0, 1), (result["images_written"], result["images_removed"]))
        self.assertEqual([self.b.name], [f.name for f in destination.parent.iterdir()])

    def test_untracked_content_and_external_edits_protected(self):
        self.publish()
        keep = self.folder / "用户笔记.txt"
        keep.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.publish(b"md2")
        self.assertEqual(b"keep", keep.read_bytes())
        keep.unlink()
        target = self.folder / tx.PICTURES / self.b.name
        target.write_bytes(b"external edit")
        with self.assertRaises(ValueError):
            self.publish(b"md2")
        self.assertEqual(b"external edit", target.read_bytes())

    def test_legacy_receipt_required_for_changed_package(self):
        state = Path(self.publish()["receipt"])
        old = json.loads(state.read_text(encoding="utf-8"))
        state.unlink()
        with self.assertRaises(ValueError):
            self.publish(b"md2")
        self.assertEqual(b"md1", (self.folder / TITLE).read_bytes())
        self.assertTrue(self.publish(b"md2", old)["md_written"])

    def test_failed_staging_leaves_existing_files(self):
        self.publish()
        self.a.write_bytes(b"a2")
        with mock.patch.object(tx.shutil, "copyfile", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.publish(b"md2")
        self.assertEqual(b"a1", (self.folder / tx.PICTURES / self.a.name).read_bytes())
        self.assertEqual(b"md1", (self.folder / TITLE).read_bytes())
        self.assertFalse((tx.state_folder(self.folder) / "pending").exists())

    def test_actual_process_death_then_recovery_and_retry(self):
        self.publish()
        self.a.write_bytes(b"a2")
        self.b.write_bytes(b"b2")
        child = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import export_delivery as e
tx = e.transaction
folder, source = map(Path, sys.argv[2:4])
real_replace = os.replace
def crash_after_first_picture(src, dest):
    real_replace(src, dest)
    if Path(dest).parent == folder / tx.PICTURES:
        os._exit(93)
tx.os.replace = crash_after_first_picture
def sha(path):
    return tx.digest(path.read_bytes())
images = [e.ApprovedImage(p, sha(p)) for p in sorted(source.iterdir())]
e.publish(folder,sys.argv[4],b'md2',images,sha)
"""
        run = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", child, str(SCRIPTS),
                              str(self.folder), str(self.source), TITLE], capture_output=True)
        self.assertEqual(93, run.returncode, run.stderr)
        recovered = subprocess.run([sys.executable, "-B", str(SCRIPTS / "export_delivery.py"), "--recover-only",
                                    "--output", str(self.folder)], capture_output=True)
        self.assertEqual(0, recovered.returncode, recovered.stderr)
        self.assertTrue(json.loads(recovered.stdout)["recovered"])
        self.assertEqual(b"md1", (self.folder / TITLE).read_bytes())
        self.assertEqual(b"a1", (self.folder / tx.PICTURES / self.a.name).read_bytes())
        self.assertEqual(b"b1", (self.folder / tx.PICTURES / self.b.name).read_bytes())
        self.assertEqual(2, self.publish(b"md2")["images_written"])

    def test_concurrent_writer_rejected(self):
        self.publish()
        with tx.locked(self.folder):
            other = subprocess.run([sys.executable, "-B", str(SCRIPTS / "export_delivery.py"), "--recover-only",
                                    "--output", str(self.folder)], capture_output=True)
            self.assertNotEqual(0, other.returncode)
        self.assertEqual(b"md1", (self.folder / TITLE).read_bytes())

    def test_invalid_receipt_cannot_own_arbitrary_files(self):
        receipt = tx.snapshot_for(TITLE, b"md", self.images())
        receipt["images"]["../备忘.png"] = "0" * 64
        with self.assertRaises(ValueError):
            tx.validate_snapshot(receipt)

    def test_facts_and_deferred_waivers_cannot_release_a_conflict(self):
        quality = exporter.load_skill_module("ai-director-workflow/scripts/humanoid_prompt_quality.py")
        fragment = (
            "片段1\n时长：4秒\n日 内\n片段正文：\n"
            "前缀：全程无BGM，无字幕。9:16竖屏仿真人，窗边时钟滴答作响。\n"
            "站位锁定：老周@[老周默认状态CH]位于画左窗沿。\n"
            "0-4秒：\n镜头1：侧面中景，老周@[老周默认状态CH]摘帽放在窗沿，手掌收回。\n")
        lines = fragment.splitlines(keepends=True)
        sections = [dict(begin=0, end=len(lines), key="1")]
        with self.assertRaisesRegex(ValueError, "实图矛盾"):
            exporter.project_markdown(lines, sections, 30, quality, facts={"老周默认状态CH": {"absent": ["帽"]}})
        lines[2] = "夜 内\n"
        lines[5] = "站位锁定：车站@[车站日间状态SC]画左窗沿，老周面向门口。\n"
        with self.assertRaisesRegex(ValueError, "时辰"):
            exporter.project_markdown(lines, sections, 30, quality,
                                      waivers={"HUMANOID_SCENE_TIME_OF_DAY_MISMATCH": "旧文字阶段"})


if __name__ == "__main__":
    unittest.main()
