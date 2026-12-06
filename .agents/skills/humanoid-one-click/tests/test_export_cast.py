"""The actual final-export CLI must reconcile people before it can write anything."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_text_handoff as fixtures


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_delivery.py"


class CastExport(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.TestHandoff()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.out = self.f.root / "成片交付"
        self.manifest = self.f.file("asset_manifest.json", {"assets": []})

    def cli(self, source, *flags):
        process = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT),
                                  "--source", str(source), "--manifest", str(self.manifest),
                                  "--title", "掌柜", "--output", str(self.out), *map(str, flags)],
                                 capture_output=True, text=True, encoding="utf-8")
        record = json.loads(process.stderr if process.returncode else process.stdout)
        return process.returncode, record

    def raw(self, *flags):
        return self.cli(self.f.story, "--cast-coverage", self.f.root / "cast_coverage.json",
                        "--batch", self.f.batch, "--original", self.f.source, *flags)

    def test_raw_export_reads_original_scene_ids(self):
        self.f.set_numbered_original()
        self.f.file("locked.md", fixtures.STORY.replace("\n1-1\n", "\n1-4\n"))
        code, result = self.raw("--verify-only")
        self.assertNotEqual(code, 0)
        self.assertIn("源场序", result["error"])
        self.assertFalse(self.out.exists())

    def test_frozen_export_refuses_projection_scene_change_before_publication(self):
        import export_delivery as export
        f = self.f
        f.set_numbered_original()
        fixtures.handoff.freeze(f.args)
        f.source.unlink()
        render = export.project_markdown

        def introduce_scene(*args):
            text, refs = render(*args)
            return text.replace("\n1-1\n", "\n1-1\n1-4\n"), refs
        argv = [str(SCRIPT), "--source", str(f.args.output / fixtures.handoff.MD), "--manifest",
                str(self.manifest), "--title", "掌柜", "--output", str(self.out)]
        for flags in (["--verify-only"], []):
            error = io.StringIO()
            with (
                patch.object(export, "project_markdown", side_effect=introduce_scene),
                patch.object(sys, "argv", argv + flags),
                contextlib.redirect_stderr(error),
            ):
                self.assertEqual(export.main(), 1)
            self.assertIn("最终渲染", json.loads(error.getvalue())["error"])
        self.assertFalse(self.out.exists())

    def test_declared_handoff_receipt_refuses_detached_or_replaced_text(self):
        f = self.f
        receipt = fixtures.handoff.freeze(f.args)["sha256"]
        frozen = f.args.output / fixtures.handoff.MD
        for flags in (("--verify-only",), ()):
            code, result = self.raw("--expect-handoff-sha256", receipt, *flags)
            self.assertNotEqual(code, 0)
            self.assertIn("文字包回执", result["error"])
            code, result = self.cli(frozen, "--expect-handoff-sha256", "1" * 64, *flags)
            self.assertNotEqual(code, 0)
            self.assertIn("文字回执 SHA-256", result["error"])
        self.manifest = f.file("asset_manifest.json", {"assets": [], "text_handoff_sha256": receipt})
        code, result = self.raw("--verify-only")
        self.assertNotEqual(code, 0)
        self.assertIn("文字包回执", result["error"])
        self.assertFalse(self.out.exists())

    def test_successful_export_labels_unsigned_v8_and_v9_inputs(self):
        import export_delivery as export
        from PIL import Image

        f, handoff = self.f, fixtures.handoff
        packet = f.args.output / handoff.MD
        handoff.freeze(f.args)
        images = {}
        for ref, name in (("掌柜冬装CH", "角色-掌柜冬装.png"), ("柜台日间SC", "场景-柜台日间.png")):
            path = f.root / name
            Image.new("RGB", (16, 9)).save(path)
            images[ref] = export.ApprovedImage(path, handoff.digest(path.read_bytes()))

        # This test exercises the signed-text cases with synthetic fixture images.
        # Actual image approval and manifest validation have their own tests.
        load = export.load_skill_module
        records = load("gpt-image25-asset-workflow/scripts/validate_records.py")
        def skill(path):
            return records if path.endswith("/validate_records.py") else load(path)

        def verify(source, *extra):
            out = io.StringIO()
            argv = [str(SCRIPT), "--source", str(source), "--manifest", str(self.manifest),
                    "--title", "掌柜", "--output", str(self.out), "--verify-only", *map(str, extra)]
            with (
                patch.object(export, "load_skill_module", side_effect=skill),
                patch.object(export, "index_approved_images", return_value=images),
                patch.object(records, "validate_cast_images", return_value={}),
                patch.object(sys, "argv", argv), contextlib.redirect_stdout(out),
            ):
                self.assertEqual(export.main(), 0)
            return json.loads(out.getvalue())

        raw = verify(f.story, "--cast-coverage", f.root / "cast_coverage.json", "--batch", f.batch, "--original", f.source)
        self.assertEqual(raw["batch_cut_review"], "UNSIGNED_INPUT")
        self.assertNotIn("text_handoff_sha256", raw)
        self.assertEqual(verify(packet)["batch_cut_review"]["source"], "CHECKED_AT_FREEZE")
        self.assertEqual(verify(packet, "--original", f.source)["batch_cut_review"]["source"], "VERIFIED_FROM_ORIGINAL")
        manifest = packet.parent / handoff.MANIFEST
        old = handoff.load(manifest)
        old["schema"] = handoff.SCENE_SCHEMA
        del old["reviews"][0]["cut_evidence"], old["reviews"][0]["participants"]
        manifest.write_bytes(handoff.packed(old))
        self.assertEqual(verify(packet)["batch_cut_review"], "NOT_RECORDED_UNDER_V9")

    def test_v9_export_refuses_changed_action_under_unchanged_scene(self):
        import export_delivery as export
        f = self.f
        fixtures.handoff.freeze(f.args)
        f.source.unlink()
        render = export.project_markdown

        def move_action(*args):
            text, refs = render(*args)
            return text.replace("左手压住账角", "左手扯走账页"), refs
        argv = [str(SCRIPT), "--source", str(f.args.output / fixtures.handoff.MD), "--manifest",
                str(self.manifest), "--title", "掌柜", "--output", str(self.out), "--verify-only"]
        error = io.StringIO()
        with patch.object(export, "project_markdown", side_effect=move_action), patch.object(sys, "argv", argv), contextlib.redirect_stderr(error):
            self.assertEqual(export.main(), 1)
        self.assertIn("独审签收的镜文", json.loads(error.getvalue())["error"])
        self.assertFalse(self.out.exists())

    def test_signed_v7_without_original_compares_legacy_headings(self):
        import export_delivery as export
        f = self.f
        original = fixtures.STORY + '\n掌柜：“这里是旧回执的引号。\n'
        cast = export.CastInputs({}, [], "0" * 64, None, "", "", None, "project")
        packet = {"schema": fixtures.handoff.FEATURED_SCHEMA}
        self.assertEqual(export.check_rendered_scene_order(original, original, cast, packet, None),
                         "NOT_RECORDED_UNDER_V8")
        with self.assertRaisesRegex(ValueError, "最终渲染"):
            export.check_rendered_scene_order(original, original + "1-4\n", cast, packet, None)

    def test_missing_evidence_blocks_cap_only_and_publish(self):
        (self.f.root / "cast_coverage.json").unlink()
        for flags in (("--cap", "15", "--verify-only"), ("--project-config", self.f.config)):
            code, result = self.cli(self.f.story, *flags)
            self.assertNotEqual(code, 0)
            self.assertIn("cast_coverage.json", result["error"])
        self.assertFalse(self.out.exists())

    def test_declared_and_station_bound_actor_still_needs_a_shot_binding(self):
        script = fixtures.STORY.replace("一侧拍掌柜@[掌柜冬装CH]", "一侧拍掌柜")
        self.f.file("locked.md", script)
        for flags in (("--cap", "15", "--verify-only"), ("--project-config", self.f.config)):
            code, result = self.raw(*flags)
            self.assertNotEqual(code, 0)
            self.assertIn("镜1", result["error"])
            self.assertIn("掌柜冬装CH", result["error"])
        self.assertFalse(self.out.exists())

    def test_omitted_declaration_and_unrelated_original_block_before_image_check(self):
        self.f.file("locked.md", fixtures.STORY.replace("掌柜是@[掌柜冬装CH]。\n", ""))
        code, result = self.raw("--verify-only")
        self.assertNotEqual(code, 0)
        self.assertRegex(result["error"], "段首|人物CH绑定")
        self.f.file("locked.md", fixtures.STORY)
        self.f.file("原文.txt", "第1集\n无关剧本")
        code, result = self.raw()
        self.assertNotEqual(code, 0)
        self.assertIn("哈希", result["error"])
        self.assertFalse(self.out.exists())

    def test_frozen_package_rejects_foreign_queue_even_with_same_person(self):
        f = self.f
        fixtures.handoff.freeze(f.args)
        copied = f.file("替换队列.json", fixtures.handoff.load(f.args.output / fixtures.handoff.QUEUE))
        with copied.open("ab") as stream:
            stream.write(b"\n")
        code, result = self.cli(f.args.output / fixtures.handoff.MD, "--batch", copied, "--verify-only")
        self.assertNotEqual(code, 0)
        self.assertIn("已冻结文字包", result["error"])
        self.assertFalse(self.out.exists())

    def test_direct_verify_and_publish_both_block_unreviewed_design(self):
        rows=self.f.rows
        rows[0].pop("age_stage")
        self.f.file("rows.json",rows)
        for flags in (("--verify-only",), ()):
            code, result = self.raw(*flags)
            self.assertNotEqual(code, 0)
            self.assertRegex(result["error"], "掌柜冬装CH.*年龄")
        self.assertFalse(self.out.exists())

    def test_registered_draft_from_another_project_does_not_cover_visible_person(self):
        examples = SCRIPT.parents[2] / "gpt-image25-asset-workflow" / "examples"
        self.manifest.write_bytes((examples / "example_asset_manifest.json").read_bytes())
        fixtures.handoff.freeze(self.f.args)
        self.f.source.unlink()  # Only the portable packet is available to the image workstation.
        story = self.f.args.output / fixtures.handoff.MD
        for flags in (("--verify-only",), ()):
            code, result = self.cli(story, *flags)
            self.assertNotEqual(code, 0)
            self.assertIn("掌柜冬装CH", result["error"])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
