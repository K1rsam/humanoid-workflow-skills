"""Offline budget tests. Neither provider calls nor release credentials are needed."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cost_forecast import forecast
from route_image import digest
from validate_records import file_digest


class BudgetTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.args = SimpleNamespace(batch=root / "batch.json", config=root / "project_config.json",
                                    manifest=None, work_dir=root / "project", pilot_id=None)
        self.rows = [dict(reference=k) for k in ("男主CH", "女主CH", "配角CH", "对手CH", "女主礼服CH",
                                                  "街道SC", "发票PR")]
        self.pilot = [dict(id=f"s{i}", key=k) for i, k in enumerate(
            ["男主CH", "男主CH", "女主CH", "女主CH", "对手CH", "女主礼服CH"])]
        self.config = dict(image_route="split", pilot=dict(samples=self.pilot))
        self.write(self.args.batch, self.rows)
        self.write(self.args.config, self.config)

    def write(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")

    def test_forecast_without_billing_or_duplicate_winners(self):
        result = forecast(self.args, {})
        self.assertEqual((7, 4, 3), (result["planned_assets"], result["pilot_covered"], result["new_assets"]))
        self.assertEqual((6, 9), (result["pilot_new"], result["projected_requests"]))
        self.assertEqual({"即梦积分": 8}, result["estimated_by_unit"])
        self.assertEqual(7, result["unpriced_requests"])
        self.assertFalse(self.args.work_dir.exists())

    def test_target_override_repair_and_pair_units(self):
        self.config["image_settings"] = {"forecast_rates": {"openai-1": {"amount": 0.11, "unit": "USD"}}}
        self.write(self.args.config, self.config)
        result = forecast(self.args, dict(key="配角CH", route="dreamina-pro", revision=2))
        self.assertEqual({"即梦积分": 14, "USD": 0.66}, result["estimated_by_unit"])
        self.assertEqual(1, result["repairs"])
        self.assertEqual("repair", result["current"]["phase"])
        q = forecast(self.args, dict(key="配角CH", route="grsai", pair_q=True))
        self.assertEqual(1, q["pair_q"])
        self.assertEqual({"即梦积分": 8, "Grsai积分": 600, "USD": 0.77}, q["estimated_by_unit"])

    def test_hash_checks_for_manifest(self):
        image = self.args.batch.with_name("approved.png")
        Image.new("RGB", (16, 9), "teal").save(image)
        self.args.manifest = image.with_name("manifest.json")
        self.write(self.args.manifest, {"assets": [
            dict(asset_id="街道SC", status="approved", final_image=dict(path=image.name, sha256=file_digest(image)))]})
        result = forecast(self.args, {}, verify_reuse=True)
        self.assertEqual(1, result["reusable"])
        self.assertEqual({"即梦积分": 4}, result["estimated_by_unit"])
        image.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            forecast(self.args, {}, verify_reuse=True)

    def test_pilot_confirmation_and_job_resumption(self):
        spec = dict(key="男主CH", route="openai-1")
        self.args.pilot_id = "s0"
        pilot = self.args.work_dir / "pilot"
        path = pilot / "s0" / "jobs" / (digest(["男主CH", False]) + ".json")
        self.write(path, dict(status="pending", revision=1))
        result = forecast(self.args, spec)
        self.assertEqual(0, result["current"]["projected_new_requests"])
        self.assertEqual(5, result["pilot_new"])
        self.write(path, dict(status="completed", revision=1))
        repaired = forecast(self.args, dict(spec, revision=2))
        self.assertEqual(1, repaired["repairs"])
        self.assertEqual(5, repaired["pilot_new"])
        self.args.pilot_id = None
        self.write(pilot / "approval.json", {"selected": {
            "男主CH": "s0", "女主CH": "s2", "对手CH": "s4", "女主礼服CH": "s5"}})
        path = self.args.work_dir / "jobs" / (digest(["街道SC", False]) + ".json")
        self.write(path, dict(status="unknown", revision=1))
        approved = forecast(self.args, dict(key="街道SC", route="seedream"))
        self.assertEqual(0, approved["pilot_new"])
        self.assertEqual(1, approved["awaiting_check"])
        self.assertEqual(0, approved["current"]["projected_new_requests"])
        self.assertEqual(2, approved["projected_requests"])

    def test_invalid_rates_are_not_silently_counted(self):
        self.config["image_settings"] = {"forecast_rates": {"openai-1": {"amount": -1, "unit": "USD"}}}
        self.write(self.args.config, self.config)
        with self.assertRaisesRegex(ValueError, "非负单价"):
            forecast(self.args, {})


if __name__ == "__main__":
    unittest.main()
