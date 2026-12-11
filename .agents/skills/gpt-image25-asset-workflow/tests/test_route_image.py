"""Offline integration tests through the public queue, approval and resume entry point."""
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import api_transport
import dreamina_transport
import route_image
from submission_checks import verify_execution_receipts
from validate_records import file_digest


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.batch = self.root / "base_image_prompt_batch.json"
        self.config = self.root / "project_config.json"
        self.manifest = self.root / "asset_manifest.json"
        self.work = self.root / "制作中的候选"
        self.ch = "小林常服CH"
        self.day, self.night = "茶室日景SC", "茶室夜景SC"
        self.rows = [
            dict(reference=self.ch, prompt="小林，短发蓝衫。", age=25, depends_on=[]),
            dict(reference=self.day, prompt="窗外河堤。", depends_on=[]),
            dict(reference=self.night, prompt="同一茶室，灯火映在河面。", depends_on=[self.day]),
            dict(reference="海港系统面板PR", prompt="镶贝母的边框，船锚纹，上栏潮位，底栏时间。", depends_on=[]),
        ]
        self.write(self.batch, self.rows)
        self.write(self.config, dict(asset_medium="2d", image_route="split"))
        self.board = self.root / "已审日景.png"
        Image.new("RGB", (160, 90), "teal").save(self.board)
        self.image = dict(path=self.board.name, sha256=file_digest(self.board))
        self.write(self.manifest, dict(assets=[dict(asset_id=self.day, status="approved", final_image=self.image)]))
        self.http = self.enterContext(patch.object(api_transport, "_request", side_effect=AssertionError("network")))
        self.cli = self.enterContext(patch.object(dreamina_transport, "_invoke", side_effect=AssertionError("CLI")))
        self.enterContext(patch.object(api_transport, "_secret", return_value="sk-fake-offline-key"))

    def write(self, path, data):
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def invoke(self, key, *extra):
        args = route_image.parser().parse_args([str(self.batch), "--key", key, "--manifest", str(self.manifest),
                                                "--work-dir", str(self.work), *extra])
        return route_image.run(args)

    def test_offline_preview_and_legacy_config(self):
        ch = self.invoke(self.ch)
        self.assertEqual(("openai-1", "1536x864", "high"), (ch["route"], ch["size"], ch["quality"]))
        self.assertIn("25岁", ch["imagegenArgs"]["prompt"])
        panel = self.invoke("海港系统面板PR")
        self.assertEqual(("seedream_5.5", "1.5K", False),
                         (panel["model"], panel["size"], panel["transparent_background"]))
        self.assertEqual("reuse_review", self.invoke(self.day, "--execute")["status"])
        self.assertEqual("i2i", self.invoke(self.night)["mode"])
        self.assertEqual("native", route_image.select_route("CH", "B")["route"])
        self.assertEqual("seedream", route_image.select_route("SC", "B")["route"])
        self.assertEqual("native", route_image.select_route("PR", "A")["route"])
        self.assertEqual("openai-2", route_image.select_route("CH", {"CH": "openai-2"})["route"])
        self.write(self.config, dict(asset_medium="live_action", image_route="DEFERRED"))
        with self.assertRaisesRegex(ValueError, "尚未选"):
            self.invoke(self.ch, "--execute")
        self.http.assert_not_called()
        self.cli.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_signed_reference_is_required_and_decoded(self):
        self.rows[0]["reference_assets"] = ["本人"]
        self.write(self.config, dict(asset_medium="2d", reference_assets=[dict(id="本人", **self.image)]))
        self.write(self.batch, self.rows)
        with self.assertRaisesRegex(ValueError, "未传入"):
            self.invoke(self.ch)
        with self.assertRaises(ValueError):
            self.invoke(self.ch, "--reference", str(self.config))
        ready = self.invoke(self.ch, "--reference", str(self.board))
        self.assertEqual([self.image["sha256"]], ready["reference_sha256s"])

    def test_quota_stops_even_with_explicit_slot_and_allows_selected_fallback(self):
        with patch.object(api_transport, "generate", return_value={"status": route_image.QUOTA}) as submit:
            for _ in range(2):
                result = self.invoke(self.ch, "--route", "openai-1", "--execute")
                self.assertEqual(route_image.QUOTA, result["status"])
                self.assertEqual("dreamina-pro", result["choices"][0]["route"])
            submit.assert_called_once()
        with patch.object(dreamina_transport, "generate", return_value={"status": "approval_required"}) as alternative:
            self.invoke(self.ch, "--execute", "--canvas-id", "test", "--route", "dreamina-pro")
            self.assertEqual("jm_image_model_lib_s", alternative.call_args.kwargs["model"])
            self.assertEqual("1K", alternative.call_args.kwargs["size"])

    def test_unknown_official_job_blocks_repost_and_route_change(self):
        self.http.side_effect = TimeoutError()
        self.assertEqual("unknown", self.invoke(self.ch, "--execute")["status"])
        self.assertEqual("review_required", self.invoke(self.ch, "--execute")["status"])
        with self.assertRaisesRegex(ValueError, "上次请求"):
            self.invoke(self.ch, "--execute", "--route", "native")
        self.http.assert_called_once()

    def test_grsai_poll_recovers_after_credential_failure_without_second_post(self):
        self.http.side_effect = [(b'{"id":"job-12","status":"running"}', None), TimeoutError(), TimeoutError()]
        with patch.object(api_transport.time, "sleep"):
            self.invoke(self.ch, "--execute", "--route", "grsai")
            with patch.object(api_transport, "_secret", side_effect=ValueError()):
                self.assertEqual("pending", self.invoke(self.ch, "--execute", "--route", "grsai")["status"])
            self.invoke(self.ch, "--execute", "--route", "grsai")
        self.assertEqual(["POST", "GET", "GET"], [c.args[0].get_method() for c in self.http.call_args_list])
        self.assertIn("job-12", self.http.call_args_list[-1].args[0].full_url)

    def test_dreamina_terminal_failure_allows_revision(self):
        with patch.object(dreamina_transport, "generate", side_effect=[
            dict(status="pending", resumable=True, task_id="original"),
            dict(status="error", phase="failed", code="GENERATION_FAILED"),
            dict(status="approval_required"),
        ]):
            args = ("--execute", "--canvas-id", "tea-house")
            self.assertEqual("pending", self.invoke(self.night, *args)["status"])
            self.assertEqual("error", self.invoke(self.night, *args)["status"])
            self.assertEqual("approval_required", self.invoke(self.night, *args, "--revision", "2")["status"])

    def test_direct_parent_bytes_reach_edits_and_receipt_is_reusable(self):
        encoded = base64.b64encode(self.board.read_bytes()).decode()
        self.http.side_effect = [(json.dumps(dict(data=[dict(b64_json=encoded)])).encode(), "req_2")]
        args = ("--execute", "--route", "openai-1")
        first = self.invoke(self.night, *args)
        self.assertEqual("completed", first["status"])
        self.assertEqual("SIZE_OR_ALPHA_REVIEW_REQUIRED", first["candidate_review"])
        self.assertEqual(first, self.invoke(self.night, *args))
        self.http.assert_called_once()
        request = self.http.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/images/edits"))
        self.assertIn(self.board.read_bytes(), request.data)
        report = verify_execution_receipts(self.rows, self.work / "receipts", require_all_derived=True,
                                           manifest_path=self.manifest)
        self.assertEqual(1, report["derived_receipts_verified"])
        self.board.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.invoke(self.night, *args)

    def test_q_strip_uses_approved_board_and_separate_route(self):
        self.write(self.manifest, dict(assets=[dict(asset_id=self.ch, status="approved", final_image=self.image)]))
        q = self.invoke(self.ch, "--pair-q")
        self.assertEqual(("1:3", "auto", 4, "i2i"), (q["size"], q["quality"], q["slot"], q["mode"]))
        self.assertEqual({self.ch: self.image["sha256"]}, q["parent_sha256s"])


if __name__ == "__main__":
    unittest.main()
