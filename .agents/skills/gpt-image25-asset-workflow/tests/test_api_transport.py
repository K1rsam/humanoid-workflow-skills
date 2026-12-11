"""Offline transport tests. No provider access or machine credentials."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import api_transport as api


class ApiTransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.output = self.folder / "候选.png"
        self.parent = self.folder / "母版.png"
        Image.new("RGB", (16, 9), "teal").save(self.parent)
        self.png = self.parent.read_bytes()
        self.secret = "sk-testing-credential"
        self.enterContext(patch.dict(os.environ, {
            "CODEX_IMAGE_API_HOME": str(self.folder), "OPENAI_API_KEY": self.secret,
            "GRSAI_API_KEY": "test-grsai-token",
        }, clear=True))
        self.request = self.enterContext(patch.object(api, "_request", side_effect=AssertionError("unexpected request")))
        self.enterContext(patch.object(api.time, "sleep"))
        self.params = dict(prompt="室内一角", references=[], output=self.output, slot=1,
                           model="gpt-image-2.5-flare", size="1536x864", quality="high")
        self.success = {"data": [{"b64_json": base64.b64encode(self.png).decode()}],
                        "usage": {"input_tokens": 100, "output_tokens": 80}}

    def run_api(self, **overrides):
        return api.generate(**{**self.params, "execute": True, **overrides})

    def test_dry_run_requires_no_credentials_or_network(self):
        with patch.object(api, "_secret") as read_secret:
            result = api.generate(**self.params)
        self.assertEqual("dry_run", result["status"])
        read_secret.assert_not_called()
        self.request.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_official_edit_uploads_confirmed_bytes_and_saves_png(self):
        self.request.side_effect = [(json.dumps(self.success).encode(), "req_abc")]
        digest = hashlib.sha256(self.png).hexdigest()
        result = self.run_api(references=[self.parent], reference_sha256s=[digest])
        request = self.request.call_args.args[0]
        self.assertEqual(api.OPENAI + "/images/edits", request.full_url)
        self.assertIn(b'name="image[]"', request.data)
        self.assertIn(self.png, request.data)
        self.assertNotIn(self.parent.name.encode(), request.data)
        self.assertEqual("completed", result["status"])
        self.assertEqual("i2i", result["mode"])
        self.assertEqual([digest], result["reference_sha256s"])
        self.assertEqual("req_abc", result["task_id"])
        self.assertEqual([16, 9], result["dimensions"])
        self.assertEqual(self.png, self.output.read_bytes())
        self.assertEqual("OUTPUT_MUST_BE_NEW_PNG", self.run_api()["code"])
        self.request.assert_called_once()

    def test_no_post_for_missing_changed_or_duplicate_reference(self):
        self.assertEqual("UNREADABLE_REFERENCE", self.run_api(references=[self.folder / "missing.png"])["code"])
        self.assertEqual("REFERENCE_HASH_MISMATCH",
                         self.run_api(references=[self.parent], reference_sha256s=["0" * 64])["code"])
        self.assertEqual("REFERENCE_HASH_MISMATCH", self.run_api(references=[self.parent] * 2)["code"])
        self.request.assert_not_called()

    def test_quota_and_rate_limit_do_not_retry_or_reveal_secrets(self):
        for status, code, expected in ((429, "insufficient_quota", api.QUOTA),
                                       (429, "rate_limit_exceeded", "error"),
                                       (400, "billing_hard_limit_reached", api.QUOTA),
                                       (402, "billing", api.QUOTA),
                                       (503, "temporarily_unavailable", "unknown")):
            with self.subTest(code=code):
                raw = json.dumps({"error": {"code": code, "message": self.secret}}).encode()
                self.request.side_effect = urllib.error.HTTPError(api.OPENAI, status, "error", {}, io.BytesIO(raw))
                result = self.run_api()
                self.assertEqual(expected, result["status"])
                self.assertNotIn(self.secret, json.dumps(result))
                self.request.assert_called_once()
                self.assertEqual(api.OPENAI + "/images/generations", self.request.call_args.args[0].full_url)
                self.request.reset_mock()

    def test_grsai_q_strip_uses_own_credentials_and_polls_without_reposting(self):
        self.request.side_effect = [(b'{"status":"running","id":"job123"}', ""),
                                    (json.dumps(self.success).encode(), "")]
        accepted = []
        result = self.run_api(slot=4, size="1:3", quality="auto", model="gpt-image-2.5",
                              references=[self.parent], on_accepted=accepted.append)
        self.assertEqual("completed", result["status"])
        self.assertEqual(1, len(accepted))
        self.assertEqual(("pending", "job123", True),
                         (accepted[0]["status"], accepted[0]["task_id"], accepted[0]["resumable"]))
        post, poll = [call.args[0] for call in self.request.call_args_list]
        self.assertEqual(api.GRSAI + "/api/generate", post.full_url)
        self.assertEqual(api.GRSAI + "/api/result?id=job123", poll.full_url)
        self.assertEqual("GET", poll.get_method())
        self.assertEqual("Bearer test-grsai-token", post.headers["Authorization"])
        body = json.loads(post.data)
        self.assertEqual(("gpt-image-2.5", "auto", "1:3"), (body["model"], body["quality"], body["aspectRatio"]))
        self.assertEqual(self.png, base64.b64decode(body["images"][0].split(",")[1]))

    def test_selected_official_q_route_keeps_tall_size_and_low_quality(self):
        self.request.side_effect = [(json.dumps(self.success).encode(), "req_q")]
        result = self.run_api(slot=1, size="720x2160", quality="low", references=[self.parent])
        self.assertEqual("completed", result["status"])
        request = self.request.call_args.args[0]
        self.assertIn(b'name="size"\r\n\r\n720x2160\r\n', request.data)
        self.assertIn(b'name="quality"\r\n\r\nlow\r\n', request.data)
        self.assertEqual(api.OPENAI + "/images/edits", request.full_url)

    def test_failed_checkpoint_never_resubmits(self):
        self.request.side_effect = [(b'{"status":"running","id":"job123"}', "")]
        def disk_full(receipt):
            raise OSError("disk full")
        result = self.run_api(slot=4, on_accepted=disk_full)
        self.assertEqual("unknown", result["status"])
        self.assertEqual("job123", result["task_id"])
        self.assertTrue(result["resumable"])
        self.request.assert_called_once()

    def test_resume_only_gets_task_and_downloads_without_authorization(self):
        data = {"results": [{"url": "https://cdn.example.test/result.png?token=private"}]}
        self.request.side_effect = [(json.dumps(data).encode(), ""), (self.png, "")]
        with patch.object(api.socket, "getaddrinfo", return_value=[(None, None, None, None, ("8.8.8.8", 443))]):
            result = self.run_api(slot=4, resume_task_id="job123")
        self.assertEqual("completed", result["status"])
        query, download = [call.args[0] for call in self.request.call_args_list]
        self.assertEqual("GET", query.get_method())
        self.assertEqual("GET", download.get_method())
        self.assertNotIn("Authorization", download.headers)
        self.assertNotIn("private", json.dumps(result))

    def test_unknown_outcome_retains_accepted_task_id(self):
        self.request.side_effect = [(b'{"status":"running","id":"job123"}', ""), TimeoutError()]
        result = self.run_api(slot=4)
        self.assertEqual(("unknown", "job123", True), (result["status"], result["task_id"], result["resumable"]))
        self.assertFalse(self.output.exists())

    def test_incomplete_png_does_not_create_output(self):
        response = {"data": [{"b64_json": base64.b64encode(self.png[:30]).decode()}]}
        self.request.side_effect = [(json.dumps(response).encode(), "req_broken")]
        self.assertEqual("unknown", self.run_api()["status"])
        self.assertFalse(self.output.exists())
        self.request.assert_called_once()

    def test_wrong_profile_cannot_send_official_key_to_third_party(self):
        folder = self.folder / "credentials"
        folder.mkdir()
        config = folder / "image-api-profiles.json"
        row = {"slot": 2, "provider": "openai", "backend": "dpapi", "baseUrl": api.GRSAI}
        config.write_text(json.dumps({"profiles": [row]}), encoding="utf-8")
        with patch.object(api, "_decrypt") as decrypt:
            self.assertEqual("CREDENTIAL_UNAVAILABLE", self.run_api(slot=2)["code"])
        decrypt.assert_not_called()
        self.request.assert_not_called()

    def test_other_slot_never_uses_primary_key(self):
        self.assertEqual("CREDENTIAL_UNAVAILABLE", self.run_api(slot=3)["code"])
        self.request.assert_not_called()
        with patch.dict(os.environ, {"OPENAI_API_KEY_3": "sk-explicit-third"}):
            self.request.side_effect = [(json.dumps(self.success).encode(), "req_third")]
            self.assertEqual("completed", self.run_api(slot=3)["status"])
        self.assertEqual("Bearer sk-explicit-third", self.request.call_args.args[0].headers["Authorization"])

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI store")
    def test_saved_grsai_profile_uses_slot_four_blob(self):
        folder = self.folder / "credentials"
        folder.mkdir()
        profile = {"slot": 4, "provider": "grsai", "backend": "dpapi", "baseUrl": api.GRSAI,
                   "file": "image-api-key-4.dpapi"}
        (folder / "image-api-profiles.json").write_text(json.dumps({"profiles": [profile]}), encoding="utf-8")
        del os.environ["GRSAI_API_KEY"]
        self.request.side_effect = [(json.dumps(self.success).encode(), "")]
        with patch.object(api, "_decrypt", return_value="fake-sixteen-byte-token") as decrypt:
            self.assertEqual("completed", self.run_api(slot=4)["status"])
        decrypt.assert_called_once_with(folder / profile["file"])
        self.assertEqual("Bearer fake-sixteen-byte-token", self.request.call_args.args[0].headers["Authorization"])
