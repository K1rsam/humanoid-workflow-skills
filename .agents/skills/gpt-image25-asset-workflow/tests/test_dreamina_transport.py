"""Offline Dreamina CLI contract tests. No real uploads or submissions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dreamina_transport as transport
from image_state import JobBusy, job_lock, save


class FakeCanvas:
    def __init__(self):
        self.calls = []
        self.nodes = {}
        self.lost_response = False
        self.failed = False
        self.bad_download = False
        self.drop_refs = False
        self.price = 4
        self.embed_resources = True
        self.no_item_cost = False

    def __call__(self, command, **kwargs):
        args = command[1:]
        self.calls.append(args)
        def value(key):
            return args[args.index("--" + key) + 1]

        if args[:2] == ["resource", "upload"]:
            data = {"resourceId": value("resource-id")}
        elif args[:3] == ["node", "create", "image"]:
            node = {"nodeId": value("node-id")}
            if "--resource-id" in args:
                node["resources"] = [{"resourceId": value("resource-id")}]
            else:
                refs = [args[i + 1].removeprefix("node:") for i, a in enumerate(args) if a == "--ref"]
                if self.drop_refs:
                    refs.clear()
                node["generation"] = {k: value(k) for k in ("mode", "prompt", "ratio", "model", "resolution")}
                node["generation"].update(
                    outputCount=int(value("count")), references=[dict(kind="node", id=ref) for ref in refs])
                node["upstreamNodeIds"] = refs
                if self.embed_resources:
                    for row in node["generation"]["references"]:
                        row["resource"] = self.nodes[row["id"]]["resources"][0]
                for key in ("quality", "background"):
                    if "--" + key in args:
                        node["generation"][key] = value(key)
                self.size = (1536, 864) if value("resolution") == "1K" else (1920, 1080)
            self.nodes[node["nodeId"]] = node
            data = {"node": node}
        elif args[:2] == ["node", "show"]:
            data = {"nodes": [{"result": "FOUND", "node": self.nodes[args[i + 1]]}
                              for i, arg in enumerate(args) if arg == "--node-id"]}
        elif args[:2] == ["node", "quote"]:
            data = dict(items=[dict(nodeId=value("node-id"), maxCredits=self.price)],
                        totalMaxCredits=self.price, confirmationRequired=True, confirmable=True)
            if self.no_item_cost:
                data["items"][0].pop("maxCredits")
        elif args[:2] == ["node", "confirm"]:
            data = dict(creditConfirmationToken="sensitive-token")
        elif args[:2] == ["node", "run"]:
            self.submit_id = value("submit-id")
            if self.lost_response:
                raise subprocess.TimeoutExpired(command, 90)
            data = {"items": [dict(nodeId=value("node-id"), submitId=self.submit_id, state="accepted")]}
        elif args[:2] == ["operation", "wait"]:
            state = "failed" if self.failed else "succeeded"
            data = dict(state=state, operationRef=self.submit_id, resources=[dict(resourceId="final", state=state)])
        elif args[:2] == ["resource", "download"]:
            output = Path(value("output"))
            Image.new("RGB", self.size, "silver").save(output, format="JPEG")
            data = dict(resourceId="final", size=output.stat().st_size,
                        sha256="bad" if self.bad_download else transport.file_digest(output))
        else:
            raise AssertionError("Unknown CLI invocation")
        body = json.dumps(dict(ok=True, data=data)).encode("utf-8")
        return subprocess.CompletedProcess(command, 0, stdout=body, stderr=b"")

    def count(self, group, verb):
        return sum(args[:2] == [group, verb] for args in self.calls)


class DreaminaTransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ref = self.root / "门厅-白天.png"
        Image.new("RGB", (160, 90), "gray").save(self.ref)
        self.kw = dict(prompt="保持门厅结构，改为夜晚。", references=[self.ref],
                       output=self.root / "候选.png", model="seedream_5.5", size="1.5K", quality="",
                       canvas_id="one", state_dir=self.root / "state", job_key="A1",
                       cli="mock-canvas", credit_ceiling=4)
        self.canvas = FakeCanvas()
        mock = patch.object(transport.subprocess, "run", side_effect=self.canvas)
        mock.start()
        self.addCleanup(mock.stop)

    def execute(self, **kwargs):
        return transport.generate(execute=True, **{**self.kw, **kwargs})

    def test_dry_run_and_hash_mismatch_have_no_side_effects(self):
        plan = transport.generate(**self.kw)
        self.assertEqual((plan["status"], plan["mode"]), ("dry_run", "i2i"))
        self.assertEqual(self.execute(reference_sha256s=["bad"])["code"], "REFERENCE_HASH_MISMATCH")
        self.assertFalse(self.kw["state_dir"].exists())
        self.assertFalse(self.canvas.calls)

    def test_job_lock_releases_on_error_and_failed_save_preserves_record(self):
        path = self.root / "job.json"
        lock = path.with_suffix(".lock")
        save(path, {"task": "first"})
        with self.assertRaises(TypeError):
            with job_lock(lock):
                with self.assertRaises(JobBusy):
                    with job_lock(lock):
                        self.fail("overlapping writer")
                save(path, {"task": object()})
        with job_lock(lock):
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"task": "first"})
            self.assertFalse(list(self.root.glob("*.tmp")))

    def test_scene_reference_bound_cached_and_download_verified(self):
        job = self.execute()
        self.assertEqual(job["status"], "completed")
        self.assertEqual(job["reference_sha256s"], [transport.file_digest(self.ref)])
        self.assertEqual(job["sha256"], transport.file_digest(self.kw["output"]))
        with Image.open(self.kw["output"]) as image:
            self.assertEqual((image.format, image.size), ("PNG", (1920, 1080)))
        saved = self.canvas.nodes[job["node_id"]]["generation"]
        self.assertEqual(saved["mode"], "i2i")
        self.assertIn("{{node:" + job["reference_ids"][0] + "}}", saved["prompt"])
        self.assertNotIn("quality", saved)
        self.assertNotIn("background", saved)
        self.assertEqual(self.execute()["status"], "completed")
        self.assertEqual(self.canvas.count("node", "run"), 1)
        self.assertEqual(self.execute(prompt="改为清晨。")["code"], "JOB_KEY_CONFLICT")
        self.assertEqual(self.execute(job_key="A2", output=self.root / "2.png")["status"], "completed")
        self.assertEqual(self.canvas.count("resource", "upload"), 1)
        self.assertEqual(self.canvas.count("node", "show"), 0)
        self.assertEqual(self.execute(job_key="A3", canvas_id="two", output=self.root / "3.png")["status"], "completed")
        self.assertEqual(self.canvas.count("resource", "upload"), 2)

    def test_credit_approval_preserves_draft_and_identities(self):
        self.canvas.price = 6
        opts = dict(model="jm_image_model_lib_s", quality="high", size="1536x864")
        paused = self.execute(**opts)
        self.assertEqual((paused["status"], paused["quote_max_credits"]), ("approval_required", 6))
        self.assertEqual(self.execute(**opts, credit_ceiling=None)["status"], "approval_required")
        self.assertEqual(self.canvas.count("node", "run"), 0)
        approved = self.execute(**opts, credit_ceiling=6)
        self.assertEqual(approved["status"], "completed")
        self.assertEqual(approved["task_id"], paused["task_id"])
        self.assertEqual(approved["node_id"], paused["node_id"])
        self.assertEqual(self.canvas.count("node", "create"), 2)
        self.assertEqual(self.canvas.nodes[approved["node_id"]]["generation"]["quality"], "high")

    def test_ambiguous_submission_resumes_by_id_only(self):
        self.canvas.lost_response = True
        receipt = self.execute()
        self.assertEqual(receipt["status"], "pending")
        self.assertNotIn("sensitive-token", json.dumps(receipt))
        for path in self.kw["state_dir"].rglob("*.json"):
            self.assertNotIn("sensitive-token", path.read_text(encoding="utf-8"))
        recovered = self.execute()
        self.assertEqual(recovered["status"], "completed")
        self.assertEqual(self.canvas.count("node", "run"), 1)
        self.assertEqual(self.canvas.calls[-2][:3], ["operation", "wait", receipt["task_id"]])

    def test_download_retries_never_resubmit(self):
        self.canvas.bad_download = True
        paused = self.execute()
        self.assertEqual((paused["code"], paused["status"]), ("DOWNLOAD_MISMATCH", "pending"))
        self.assertTrue(paused["resumable"])
        self.assertFalse(self.kw["output"].exists())
        self.canvas.bad_download = False
        self.assertEqual(self.execute()["status"], "completed")
        self.assertEqual(self.canvas.count("node", "run"), 1)
        self.assertEqual(self.canvas.count("resource", "download"), 2)

    def test_older_draft_uses_one_batched_show_and_complete_total(self):
        self.canvas.embed_resources = False
        self.canvas.no_item_cost = True
        extra = self.root / "门厅-远景.png"
        Image.new("RGB", (160, 90), "blue").save(extra)
        result = self.execute(references=[self.ref, extra])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["quote_max_credits"], 4)
        self.assertEqual(self.canvas.count("node", "show"), 1)
        self.assertEqual(self.canvas.count("resource", "upload"), 2)

    def test_cached_reference_cannot_point_to_a_changed_resource(self):
        first = self.execute()
        self.canvas.nodes[first["reference_ids"][0]]["resources"][0]["resourceId"] = "swapped"
        second = self.execute(job_key="A2", output=self.root / "2.png")
        self.assertEqual(second["code"], "REFERENCE_NODE_CHANGED")
        self.assertEqual(self.canvas.count("node", "run"), 1)

    def test_draft_must_retain_references(self):
        self.canvas.drop_refs = True
        self.assertEqual(self.execute()["code"], "DRAFT_SETTINGS_OR_REFERENCES_MISMATCH")
        self.assertEqual(self.canvas.count("node", "run"), 0)

    def test_submitted_failure_does_not_resubmit(self):
        self.canvas.failed = True
        for _ in range(2):
            job = self.execute(references=[], transparent_background=True)
            self.assertEqual(job["status"], "error")
        saved = self.canvas.nodes[job["node_id"]]["generation"]
        self.assertEqual((saved["mode"], saved["background"]), ("t2i", "transparent"))
        self.assertEqual(self.canvas.count("node", "run"), 1)
        self.assertFalse(self.kw["output"].exists())


if __name__ == "__main__":
    unittest.main()
