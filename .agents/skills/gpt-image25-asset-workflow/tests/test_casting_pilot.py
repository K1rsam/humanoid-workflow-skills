"""Exercise V12 through the public router with synthetic PNGs and blocked transports."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1] / "scripts"), str(HERE.parents[2] / "humanoid-one-click" / "tests")]
from v12_cast_fixture import attach_design, alternate
import casting_pilot as pilot
import route_image
from image_state import save
from validate_records import file_digest, load


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.batch = self.root / "state" / "base_image_prompt_batch.json"
        self.work = self.root / "image-production"
        self.config = self.batch.with_name("project_config.json")
        self.key = "轮班掌柜CH"
        self.row = attach_design(dict(reference=self.key, age=56, age_stage="adult",
                                      figure_profile="general", depends_on=[]))
        self.queue = [self.row, dict(reference="日间店铺SC", depends_on=[], prompt="窗外可见河堤。")]
        self.a = dict(id="first-a", key=self.key)
        self.b = dict(id="first-b", key=self.key, alternate=alternate(self.row))
        self.plan = dict(handoff_version=12, asset_medium="live_action", image_route="split",
                         pilot=dict(samples=[self.a, self.b]))
        save(self.config, self.plan)
        save(self.batch, self.queue)
        self.calls = self.enterContext(patch.object(route_image, "dispatch", side_effect=self.fake_api))

    def fake_api(self, spec, prompt, args, output, job, previous, on_accepted):
        color = "teal" if args.pilot_id == "first-a" else "gray"
        Image.new("RGB", (1536, 864), color).save(output)
        return dict(status="completed", mode=spec["mode"], reference_sha256s=spec["reference_sha256s"],
                    model=spec["model"], sha256=file_digest(output))

    def invoke(self, key, *params):
        args = route_image.parser().parse_args([str(self.batch), "--key", key, "--work-dir",
                                                str(self.work), *params])
        return route_image.run(args)

    def decision(self):
        for name in ("first-a", "first-b"):
            self.invoke(self.key, "--pilot-id", name, "--execute")
        preview = pilot.prepare_preview(self.queue, self.plan, self.work)
        decision = load(preview["review_form"])
        self.assertFalse(decision["confirmed"])
        self.assertTrue(Path(preview["pages"][0]).is_file())
        decision.update(confirmed=True, user_confirmation="用掌柜的第二种方案", selected={self.key: "first-b"})
        for index, review in enumerate(decision["reviews"].values()):
            for field, note in zip(("thumbnail", "native", "cast", "continuity", "layout"),
                                   ("肩线宽度和外套体积都合适", "瞳孔清楚睫毛边缘自然", "颧骨走向与同事区别明显",
                                    "毛衣领口露出宽度连贯", "前两格肩线以上均在画外")):
                review[field] = dict(status="pass", location="左上角", observation=("甲" if not index else "乙") + note)
        return decision

    def test_locked_until_approval_and_retry_reuses_completed(self):
        with self.assertRaisesRegex(ValueError, "PILOT_APPROVAL_REQUIRED"):
            self.invoke("日间店铺SC", "--execute")
        dry = self.invoke(self.key, "--pilot-id", "first-b")
        self.assertIn("窄颧长脸", dry["imagegenArgs"]["prompt"])
        self.assertEqual(2, dry["forecast"]["pilot_planned"])
        self.calls.assert_not_called()
        decision = self.decision()
        self.invoke(self.key, "--pilot-id", "first-b", "--execute")
        self.assertEqual(2, self.calls.call_count)
        self.assertFalse((self.work / "receipts").exists())
        self.assertTrue((self.work / "forecast.json").is_file())
        pilot.approve(self.queue, self.plan, self.work, decision)
        selected = self.invoke(self.key, "--execute")
        self.assertEqual("reuse_review", selected["status"])
        self.assertEqual("first-b", selected["pilot_id"])
        self.assertEqual(2, self.calls.call_count)
        self.assertEqual(1, len(list((self.work / "receipts").glob("*.json"))))
        self.assertEqual("completed", self.invoke("日间店铺SC", "--route", "openai-1", "--execute")["status"])
        self.assertEqual(3, self.calls.call_count)
        self.assertTrue(pilot.verify_pilot(self.queue, self.plan, self.work)[0]["prompt"].startswith("16:9"))
        self.assertIn("方脸钝颌", load(self.batch)[0]["prompt"])
        self.assertIn("窄颧长脸", pilot.verify_pilot(self.queue, self.plan, self.work)[0]["prompt"])
        Path(selected["output"]).write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.invoke("日间店铺SC", "--execute")
        self.assertEqual(3, self.calls.call_count)

    def test_native_result_requires_matching_host_evidence(self):
        params = ("--pilot-id", "first-b", "--execute", "--route", "native")
        draft = self.invoke(self.key, *params)
        self.assertEqual("native_required", draft["status"])
        source, proof = self.root / "candidate.png", self.root / "host.json"
        Image.new("RGB", (160, 90), "teal").save(source)
        evidence = dict(status="completed", request_id="host-2", model="host",
                        output=source.name, sha256=file_digest(source), mode="t2i", reference_sha256s=[],
                        key=self.key, prompt_sha256=draft["prompt_sha256"])
        save(proof, dict(evidence, prompt_sha256="d"*64))
        with self.assertRaisesRegex(ValueError, "回执"):
            self.invoke(self.key, *params, "--native-receipt", str(proof))
        save(proof, evidence)
        self.assertEqual("completed", self.invoke(self.key, *params, "--native-receipt", str(proof))["status"])
        self.calls.assert_not_called()

    def test_quota_across_alternatives_and_unknown_job_are_not_retried(self):
        self.calls.side_effect = [dict(status=route_image.QUOTA), dict(status="unknown")]
        for variant in ("first-a", "first-b"):
            result = self.invoke(self.key, "--pilot-id", variant, "--execute")
            self.assertEqual(route_image.QUOTA, result["status"])
        self.calls.assert_called_once()
        resume = ("--pilot-id", "first-a", "--execute", "--resume-after-quota")
        self.assertEqual("unknown", self.invoke(self.key, *resume)["status"])
        self.assertEqual("review_required", self.invoke(self.key, *resume)["status"])
        self.assertEqual(2, self.calls.call_count)

    def test_no_empty_approval_and_no_wrong_pictures(self):
        decision = self.decision()
        for change in (dict(confirmed=False), dict(selected={}), dict(plan_sha256="f"*64), dict(reviews={})):
            with self.assertRaises(ValueError):
                pilot.approve(self.queue, self.plan, self.work, {**decision, **change})
        pilot.approve(self.queue, self.plan, self.work, decision)
        bad = self.root / "manifest.json"
        save(bad, dict(assets=[dict(asset_id=self.key, status="approved",
                                    final_image={"sha256": decision["reviews"]["first-a"]["sha256"]})]))
        with self.assertRaisesRegex(ValueError, "未入选"):
            pilot.verify_pilot(self.queue, self.plan, self.work, bad)
        broken = load(self.work / "pilot" / "approval.json")
        broken["selected"][self.key] = "first-a"
        save(self.work / "pilot" / "approval.json", broken)
        with self.assertRaisesRegex(ValueError, "改写"):
            self.invoke(self.key, "--execute")

    def test_guard_scope_and_signed_bootstrap(self):
        with self.assertRaises(ValueError):
            self.invoke("日间店铺SC", "--execute", "--pilot-id", "first-a")
        with self.assertRaises(ValueError):
            self.invoke(self.key, "--pilot-id", "first-a", "--execute", "--pair-q")
        extra = self.root / "other.png"
        Image.new("RGB", (160, 90), "red").save(extra)
        with self.assertRaisesRegex(ValueError, "未登记"):
            self.invoke(self.key, "--pilot-id", "first-a", "--execute", "--reference", str(extra))
        save(self.root / "handoff.json", dict(schema="humanoid-text-handoff/v12", files={
            "state/base_image_prompt_batch.json": file_digest(self.batch),
            "state/project_config.json": file_digest(self.config)}))
        save(self.config, {**self.plan, "image_route": "native"})
        with self.assertRaisesRegex(ValueError, "改写"):
            self.invoke(self.key, "--execute")
        save(self.config, dict(asset_medium="live_action"))
        with self.assertRaisesRegex(ValueError, "回退"):
            self.invoke(self.key, "--execute")
        self.calls.assert_not_called()

    def test_small_cast_related_state_and_no_cross_identity_overrides(self):
        child = attach_design(dict(self.row, reference="掌柜冬装CH", depends_on=[self.key]))
        self.queue.append(child)
        self.b["related"] = {child["reference"]: alternate(child)}
        self.plan["pilot"]["samples"].append(dict(id="winter", key=child["reference"]))
        pilot.validate_plan(self.queue, self.plan)
        rows = pilot.alternate_queue(self.queue, self.plan)
        self.assertEqual(rows[0]["casting_design"]["casting"], rows[-1]["casting_design"]["casting"])
        self.b["alternate"]["identity_id"] = "someone-else"
        with self.assertRaisesRegex(ValueError, "仅可替换"):
            pilot.validate_plan(self.queue, self.plan)

    def test_six_trials_two_pairs_different_people(self):
        people, items = [], []
        for i, role in enumerate(("lead", "main", "support", "antagonist")):
            one = copy.deepcopy(self.row)
            one.update(story_character_id=str(i), reference=f"同事{i}CH", role_tier=role)
            people.append(one)
            items.append(dict(id=f"actor-{i}", key=one["reference"]))
            if i < 2:
                items.append(dict(id=f"actor-{i}-b", key=one["reference"], alternate=alternate(one)))
        self.plan["pilot"]["samples"] = items
        self.assertEqual(6, len(pilot.validate_plan(people, self.plan)))
        items.pop()
        with self.assertRaisesRegex(ValueError, "6"):
            pilot.validate_plan(people, self.plan)


if __name__ == "__main__":
    unittest.main()
