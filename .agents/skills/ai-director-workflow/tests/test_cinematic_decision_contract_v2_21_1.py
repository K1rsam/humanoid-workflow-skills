import json
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from qa_cinematic_decision_contract_v2_21_1 import evaluate_project


class CinematicDecisionContractTests(unittest.TestCase):
    def make_project(self):
        temp = tempfile.TemporaryDirectory()
        project = Path(temp.name)
        state = project / "state"
        state.mkdir()
        (state / "shot_plan.json").write_text(json.dumps({"shots": [{"shot_uid": "S1"}, {"shot_uid": "S2"}]}), encoding="utf-8")
        return temp, project, state

    def valid(self):
        return {
            "status": "LOCKED",
            "style_authority": "VISUAL_BIBLE",
            "named_creator_references_analysis_only": True,
            "beats": [{
                "beat_id": "B1", "decision": "MULTI_SHOT", "shots": [
                    {"shot_uid": "S1", "narrative_job": "INFORMATION", "primary_information_owner": "A", "unique_value": "建立信息", "hold_or_cut_reason": "信息建立", "cut_trigger": "", "visible_control_tags": ["近景", "固定"], "reference_lock": {"mode": "T2V", "owns_blocking": False}},
                    {"shot_uid": "S2", "narrative_job": "EMOTION", "primary_information_owner": "B", "unique_value": "承接反应", "hold_or_cut_reason": "落句后切反应", "cut_trigger": "A落句", "visible_control_tags": ["反应近景", "侧光"], "reference_lock": {"mode": "NONE", "owns_blocking": False}},
                ]
            }]
        }

    def test_valid_contract_passes(self):
        temp, project, state = self.make_project()
        self.addCleanup(temp.cleanup)
        (state / "cinematic_decision_state.json").write_text(json.dumps(self.valid(), ensure_ascii=False), encoding="utf-8")
        self.assertEqual(evaluate_project(project)["status"], "PASS")
        self.assertEqual(evaluate_project(project, production_shot_uids=["S1", "S2"])["status"], "PASS")

    def test_production_requires_the_shot_plan(self):
        temp, project, state = self.make_project()
        self.addCleanup(temp.cleanup)
        (state / "shot_plan.json").unlink()
        (state / "cinematic_decision_state.json").write_text(json.dumps(self.valid()), encoding="utf-8")
        result = evaluate_project(project, production_shot_uids=["S1", "S2"])
        self.assertIn("CINEMATIC_SHOT_PLAN_MISSING", {issue["code"] for issue in result["issues"]})

    def test_compiled_shots_must_match_the_decisions(self):
        temp, project, state = self.make_project()
        self.addCleanup(temp.cleanup)
        (state / "cinematic_decision_state.json").write_text(json.dumps(self.valid()), encoding="utf-8")
        result = evaluate_project(project, production_shot_uids=["S1"])
        self.assertIn("CINEMATIC_PRODUCTION_SHOT_MISMATCH", {issue["code"] for issue in result["issues"]})

    def test_multi_shot_requires_visible_cut_trigger(self):
        temp, project, state = self.make_project()
        self.addCleanup(temp.cleanup)
        payload = self.valid()
        payload["beats"][0]["shots"][1]["cut_trigger"] = ""
        (state / "cinematic_decision_state.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        result = evaluate_project(project)
        self.assertIn("MULTI_SHOT_CUT_TRIGGER_MISSING", {x["code"] for x in result["issues"]})

    def test_reference_cannot_claim_blocking(self):
        temp, project, state = self.make_project()
        self.addCleanup(temp.cleanup)
        payload = self.valid()
        payload["beats"][0]["shots"][0]["reference_lock"] = {"mode": "I2V", "locked_fields": ["identity"], "owns_blocking": True}
        (state / "cinematic_decision_state.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        result = evaluate_project(project)
        self.assertIn("REFERENCE_IMAGE_FALSE_BLOCKING_OWNERSHIP", {x["code"] for x in result["issues"]})


if __name__ == "__main__":
    unittest.main()
