import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from generated_video_review_gate_v2_21_1 import evaluate_payload, render_markdown


class GeneratedVideoReviewGateTests(unittest.TestCase):
    def valid(self):
        return {
            "mode": "SINGLE",
            "decision": "READY",
            "media_validation_status": "MEDIA_CONTINUITY_VALIDATED",
            "reviewed_media": [{
                "media_id": "M1", "path": "21.mp4", "duration_seconds": 30,
                "evidence": {"basis": "VIDEO_DIRECT", "coverage_start_seconds": 0, "coverage_end_seconds": 30}
            }],
            "issues": []
        }

    def test_complete_ready_review_passes(self):
        self.assertEqual(evaluate_payload(self.valid())["status"], "PASS")

    def test_insufficient_evidence_never_becomes_ready(self):
        payload = self.valid()
        payload["reviewed_media"][0]["evidence"] = {"basis": "INSUFFICIENT_EVIDENCE"}
        payload["decision"] = "INSUFFICIENT_EVIDENCE"
        payload["media_validation_status"] = "MEDIA_CONTINUITY_UNVERIFIED"
        result = evaluate_payload(payload)
        report = render_markdown(payload, result)
        self.assertEqual(result["status"], "PASS")
        self.assertIn("证据不足", report)
        self.assertNotIn("全部可直接发布", report)

    def test_open_high_issue_blocks_validated_ready(self):
        payload = self.valid()
        payload["issues"] = [{
            "media_id": "M1", "time_range": "00:03-00:04", "category": "IDENTITY",
            "severity": "HIGH", "confidence": 0.9, "observation": "人物面部漂移",
            "impact": "身份不连续", "recommendation": "重生成本段", "remediation_method": "REGENERATE_SEGMENT",
            "acceptance_checks": ["前后帧身份一致"], "status": "OPEN"
        }]
        result = evaluate_payload(payload)
        codes = {x["code"] for x in result["issues"]}
        self.assertIn("MEDIA_VALIDATION_STATUS_FALSE_CLAIM", codes)
        self.assertIn("MEDIA_READY_WITHOUT_COMPLETE_EVIDENCE", codes)


if __name__ == "__main__":
    unittest.main()
