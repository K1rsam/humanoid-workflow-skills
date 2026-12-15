"""Offline replay of the live CLI boundary. The fixtures are not production approvals."""
import json
import shutil
from argparse import Namespace
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_text_handoff as fixture
from v12_cast_fixture import attach_design, alternate
from text_batch_evidence import episode_review_hashes
import release_audit
from image_craft import compile_prompt
from adoption_receipts import record_adoption
import validate_records as records

h = fixture.handoff
IMAGE = h.SKILLS / "gpt-image25-asset-workflow"
sys.path.insert(0, str(IMAGE / "tests"))
import test_casting_pilot as pilot_fixture
import test_visual_review_v12 as visual_fixture


class ProductionV12(unittest.TestCase):
    def setUp(self):
        self.f = f = fixture.TestHandoff()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.enterContext(patch.object(h, "ISSUE_SCHEMA", h.SCHEMA))
        row = attach_design(dict(f.rows[0], depends_on=[], figure_profile="general"))
        self.row = row
        self.key = key = row["reference"]
        self.cfg = dict(h.load(f.config), image_route="split", pilot=dict(samples=[
            dict(id="first-a", key=key), dict(id="first-b", key=key, alternate=alternate(row))]))
        f.rows = [row, f.rows[1]]
        f.file("rows.json", f.rows)
        f.file("config.json", self.cfg)
        f.args.cast_coverage = None
        parts = h.episode_parts(fixture.STORY)
        queue = h.working_queue(f.args, parts, f.coverage)
        review = f.review_data
        review["participants"]["finisher"] = review["participants"]["author"]
        review.update(episode_reviews=[dict(episode=1, body_sha256=episode_review_hashes(fixture.STORY, queue)[1],
                                          first_read="柜外珠响时，掌柜将右手指腹停在账页末行。",
                                          issues=[], cut_evidence=review.pop("cut_evidence"))])
        f.file("review.json", review)
        pending = h.preview_asset_plan(f.args)["casting_reviews"]
        f.file("asset_plan_review.json", [dict(ids=[r["id"]], witness=r["id"], excerpt="棉袄",
               reason="掌柜是成年值班人，棉袄厚领和银灰短发呼应核账的冬日。") for r in pending])

    def test_frozen_approval_does_not_follow_from_text(self):
        f = self.f
        receipt = h.freeze(f.args)
        folder = f.args.output
        self.assertEqual(receipt["schema"], "humanoid-text-handoff/v12")
        self.assertEqual(receipt["pilot"], {"status": "PLAN_VERIFIED_NOT_APPROVAL", "planned": 2})
        self.assertEqual(receipt, h.check_files(folder, receipt["sha256"]))
        manifest = f.file("manifest.json", dict(text_handoff_sha256=receipt["sha256"]))
        with self.assertRaisesRegex(ValueError, "PILOT_APPROVAL_REQUIRED"):
            release_audit.reviewed_queue(folder, manifest)
        self.assertEqual(h.freeze(f.args), receipt)

    def test_color_policy_is_bound_to_new_receipts(self):
        f = self.f
        f.file("config.json", dict(self.cfg, color_policy="off"))
        with self.assertRaisesRegex(ValueError, "不得关闭"):
            h.freeze(f.args)
        f.file("config.json", self.cfg)
        receipt = h.freeze(f.args)
        folder = f.args.output
        self.assertEqual(h.load(folder/h.CONFIG)["color_policy"], h.COLOR_POLICY)
        info = h.load(folder/h.MANIFEST)
        self.assertEqual(info["checks"].pop("color_name_prompt"), "PASS")
        (folder/h.MANIFEST).write_bytes(h.packed(info))
        with self.assertRaisesRegex(ValueError, "色彩核对策略"):
            h.check_files(folder)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            h.check_files(folder, receipt["sha256"])

    def test_only_reading_a_pre_policy_packet_can_warn_on_color(self):
        f = self.f
        key = "掌柜冬装红头绳CH"
        story = fixture.STORY.replace("掌柜冬装", key[:-2])
        f.file("locked.md", story)
        f.rows[0].update(reference=key, prompt=self.row["prompt"] + "红头绳。")
        f.file("rows.json", f.rows)
        f.coverage["cards"][0]["cast"][0]["ref"] = key
        f.coverage["identities"][0]["refs"] = [key]
        f.file("cast_coverage.json", f.coverage)
        for sample in self.cfg["pilot"]["samples"]:
            sample["key"] = key
        alt = self.cfg["pilot"]["samples"][1]["alternate"]
        alt["prompt"] += "白色头绳。"
        f.file("config.json", self.cfg)
        queue = h.working_queue(f.args, h.episode_parts(story), f.coverage)
        review = f.review_data
        review["episode_reviews"][0]["body_sha256"] = episode_review_hashes(story, queue)[1]
        review.update(storyboard_sha256=h.digest(f.story.read_bytes()), cast_sha256=h.cast_scope_hash(f.coverage, [1]))
        f.file("review.json", review)
        with self.assertRaisesRegex(ValueError, "COLOR_NAME_PROMPT_CONFLICT"):
            h.freeze(f.args)
        # Replay an old signed fixture with an actual B-plan conflict.
        alt["prompt"] = alt["prompt"].replace("白色头绳", "红头绳")
        f.file("config.json", self.cfg)
        h.freeze(f.args)
        folder = f.args.output
        config, info = h.load(folder/h.CONFIG), h.load(folder/h.MANIFEST)
        config.pop("color_policy")
        info["checks"].pop("color_name_prompt")
        old_b = config["pilot"]["samples"][1]["alternate"]
        old_b["prompt"] = old_b["prompt"].replace("红头绳", "白色头绳")
        def pack_old():
            (folder/h.CONFIG).write_bytes(h.packed(config))
            info["files"][h.CONFIG] = h.digest(h.packed(config))
            (folder/h.MANIFEST).write_bytes(h.packed(info))
            return h.digest(h.packed(info))
        digest = pack_old()
        audit = h.check_files(folder, digest)["legacy_color_audit"]
        self.assertEqual(audit["status"], "REVIEW_REQUIRED")
        self.assertEqual(audit["count"], 1)
        self.assertEqual(audit["warnings"][0]["sample_id"], "first-b")
        self.assertEqual(audit["warnings"][0]["reference"], key)
        with self.assertRaisesRegex(ValueError, "COLOR_NAME_PROMPT_CONFLICT"):
            h.check_files(folder, digest, for_production=True)
        old_b["prompt"] += "印上鲜红公章。"
        with self.assertRaisesRegex(ValueError, "PROHIBITED_RED_OR_EMBLEM_STAMP"):
            h.check_files(folder, pack_old())

    def test_changed_design_reopens_review(self):
        f = self.f
        f.rows[0]["prompt"] += "内搭衬衣。"
        f.file("rows.json", f.rows)
        with self.assertRaisesRegex(ValueError, "设计变化"):
            h.freeze(f.args)
        self.assertFalse(f.args.output.exists())

    def test_alternate_cannot_overwrite_original_identity(self):
        self.cfg["pilot"]["samples"][1]["alternate"]["story_character_id"] = "other"
        self.f.file("config.json", self.cfg)
        with self.assertRaisesRegex(ValueError, "仅可替换"):
            h.freeze(self.f.args)

    def test_approval_to_delivery_and_tampering(self):
        f = self.f
        receipt = h.freeze(f.args)
        folder = f.args.output
        t = pilot_fixture.PilotTests()
        self.addCleanup(t.doCleanups)
        t.setUp()
        t.key = self.key
        t.batch, t.config = folder / h.QUEUE, folder / h.CONFIG
        t.plan, t.queue = h.load(t.config), h.load(t.batch)
        decision = t.decision()
        pilot_fixture.pilot.approve(t.queue, t.plan, t.work, decision)
        chosen = t.invoke(t.key, "--execute")
        # Use a distinct scene transport fixture, never a byte-copy of either casting option.
        def scene_response(spec, prompt, args, output, job, previous, on_accepted):
            from PIL import Image
            Image.new("RGB", (1536, 864), "navy").save(output)
            return dict(status="completed", mode="t2i", reference_sha256s=[], model=spec["model"],
                        sha256=records.file_digest(output))
        t.calls.side_effect = scene_response
        scene = t.invoke("柜台日间SC", "--route", "openai-1", "--execute")
        q = visual_fixture.VisualReviewV12()
        self.addCleanup(q.doCleanups)
        q.setUp()
        manifest, char, asset = q.manifest, q.person, q.asset
        manifest.update(text_handoff_sha256=receipt["sha256"], pending_confirmations=[])
        char.update(story_character_id="keeper", identity_id="keeper-adult", hair_versions=["swept"],
                    canonical_name="掌柜冬装")
        manifest["costumes"][0].update(identity_id="keeper-adult", hair_version="swept")
        shutil.copyfile(chosen["output"], q.root/"角色-掌柜冬装.png")
        shutil.copyfile(scene["output"], q.root/"场景-柜台日间.png")
        q.master.update(path="角色-掌柜冬装.png", sha256=records.file_digest(Path(chosen["output"])),
                        hair_version="swept")
        for name in ("face_regions", "hair_regions", "collar_regions"):
            q.master[name] = [[int(v * 4.8) for v in box] for box in q.master[name]]
        asset["bindings"][0].update(identity_id="keeper-adult", hair_version="swept")
        asset.update(asset_id="C2", canonical_name="掌柜冬装", export_name="角色-掌柜冬装.png",
                     final_image=dict(path=q.master["path"], sha256=q.master["sha256"]))
        design = t.plan["pilot"]["samples"][1]["alternate"]["casting_design"]
        q.visual.update(sha256=q.master["sha256"], keep=design["keep"], change=design["change"])
        q.quality.update(asset_id="C2", bindings=asset["bindings"],
                         images=[dict(asset["final_image"], image_id="current")])
        q.save()
        sc = dict(asset, asset_id="S1", canonical_name="柜台日间", asset_kind="scene", stage="scene",
                  export_name="场景-柜台日间.png", bindings=[], quality_record="scene.json",
                  final_image=dict(path="场景-柜台日间.png", sha256=scene["sha256"]))
        manifest["assets"].append(sc)
        sq = dict(q.quality, asset_id="S1", asset_kind="scene", stage="scene", bindings=[], has_people=False,
                  images=[dict(sc["final_image"], image_id="current")], checks={})
        del sq["visual_review"]
        for name in records.CHECKS:
            applies = name in records.applicable_checks(sq)
            sq["checks"][name] = dict(status="pass" if applies else "na", note="虚构场景校验数据" + name,
                                      image_ids=["current"] if applies else [])
        (q.root / "scene.json").write_bytes(h.packed(sq))
        path = q.root / "manifest.json"
        path.write_bytes(h.packed(manifest))
        cmd = [sys.executable, "-B", "-X", "utf8", str(h.SCRIPTS / "export_delivery.py"),
               "--source", str(folder/h.MD), "--project-config", str(t.config), "--work-dir", str(t.work),
               "--title", "试验", "--output", str(q.root / "交付"), "--manifest", str(path)]
        def cli(*args):
            proc = subprocess.run(cmd + list(args), capture_output=True, encoding="utf-8")
            return json.loads(proc.stderr or proc.stdout)
        verified = cli("--verify-only")
        self.assertEqual(verified["status"], "PASS", verified)
        self.assertEqual(verified["execution_receipts"]["receipts_matched"], 2)
        self.assertEqual(cli()["images_written"], 2)
        self.assertEqual(cli()["images_written"], 0)
        current = pilot_fixture.pilot._receipt_path(t.work, "柜台日间SC")
        current.write_bytes(h.packed(dict(h.load(current), prompt_sha256="0"*64)))
        self.assertIn("提示词", cli("--verify-only")["error"])
        # Test a prior-season import. Keep the prior inspection and current acceptance separate.
        archived = q.root / "prior.json"
        archived.write_bytes(h.packed(sq))
        current.rename(t.work / "previous-test-receipt.json")
        args = Namespace(batch=t.batch, config=t.config, work_dir=t.work, key="柜台日间SC",
                         manifest=path, source_review=archived, input=Path(scene["output"]),
                         basis="复用旧店面，窗框与柜台的相对位置一致。")
        self.assertEqual(record_adoption(args)["mode"], "reuse")
        self.assertEqual(cli("--verify-only")["execution_receipts"]["effective_modes"]["reuse"], 1)
        archived.write_bytes(h.packed(dict(sq, passed=False)))
        self.assertIn("自证", cli("--verify-only")["error"])

    def test_derivatives_require_matches_to_adopted_masters(self):
        folder = self.f.root
        master = dict(reference="店铺日间SC", filename="场景-店铺日间.png", prompt="朝南木窗。", depends_on=[])
        variant = dict(reference="店铺雪天SC", filename="场景-店铺雪天.png", prompt="窗外积雪。", depends_on=["店铺日间SC"])
        assets, receipts, hashes = [], [], {}
        for row in (master, variant):
            key = row["reference"]
            image = folder / row["filename"]
            image.write_bytes(key.encode())  # Here only the byte linkage is under test.
            hashes[key] = records.file_digest(image)
            assets.append(dict(asset_id=key, export_name=image.name, status="approved",
                               final_image=dict(path=image.name, sha256=hashes[key])))
            parents = {dep:hashes[dep] for dep in row["depends_on"]}
            receipts.append(dict(key=key, medium="live_action", sha256=hashes[key], status="completed",
                      mode="i2i" if parents else "t2i", parent_sha256s=parents, reference_sha256s=list(parents.values()),
                      prompt_sha256=h.digest(compile_prompt(row, medium="live_action").encode())))
        path = self.f.file("manifest.json", dict(style={"medium":"live_action"}, assets=assets))
        def audit(entries):
            return release_audit.audit_production([master, variant], self.cfg, path, self.f.file("receipts.json", entries))
        self.assertEqual(audit(receipts)["derived_receipts_verified"], 1)
        for change in (dict(mode="t2i"), dict(parent_sha256s={}), dict(sha256="b"*64),
                       dict(reference_sha256s=[]), dict(endpoint="/v1/images/generations")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit([receipts[0], dict(receipts[1], **change)])
        with self.assertRaisesRegex(ValueError, "缺少实际"):
            audit(receipts[:1])


if __name__ == "__main__":
    unittest.main()
