import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from runtime_critical_path_gate import evaluate, evaluate_project, shot_runtime
from duration_gate import validate as legacy_validate


def beat(name, seconds, **kw):
    return dict(id=name, event_phase_id=name, kind="action", description=name,
                seconds=dict(floor=seconds, preferred=seconds, ceiling=seconds),
                evidence=dict(kind="DIRECTOR_ESTIMATE", basis="test phase"), **kw)


def plan(shots, selected=10):
    return dict(schema_version="1.0", scope="test", locked_card_ids=["1-1A"],
                cards=[dict(id="1-1A", cap_seconds=30, selected_seconds=selected, shots=shots)])


def strict_plan(shots, selected=10):
    value = plan(shots, selected)
    value["minimum_necessary_card_count"] = 1
    value["card_boundary_reasons"] = []
    return value


class RuntimeTests(unittest.TestCase):
    def test_parallel_uses_max(self):
        s = dict(id=1, beats=[beat("voice", 9), beat("panel", 3, start_with="voice", concurrency_reason="same trigger")])
        result = shot_runtime(s)
        self.assertEqual(result["runtime"]["preferred"], 9)
        self.assertEqual(result["serial_sum_preferred"], 12)

    def test_certified_late_overlap_preserves_the_offset(self):
        shot = dict(id=1, beats=[
            beat("voice", 2),
            beat("action", 1.2, start_with="voice", start_offset_seconds=1.5,
                 concurrency_reason="动作由台词后半句触发"),
        ])
        self.assertEqual(2.7, shot_runtime(shot)["runtime"]["preferred"])
        shot["beats"][1]["start_offset_seconds"] = -0.5
        with self.assertRaisesRegex(ValueError, "INVALID_CONCURRENCY_OFFSET"):
            shot_runtime(shot)

    def test_decimal_allocations_pass_without_rounding_the_shot_floors(self):
        p = plan([
            dict(id=1, allocated_seconds=1.35, beats=[beat("who", 1.35)]),
            dict(id=2, allocated_seconds=2.65, beats=[beat("reply", 2.65)]),
        ], 4)
        self.assertEqual("PASS", evaluate(p, pacing_v21=True)["status"])
        self.assertEqual("FAIL", evaluate(p)["status"])
        p["cards"][0]["shots"][1]["allocated_seconds"] = 2.66
        self.assertIn("SHOT_DURATION_SUM_MISMATCH", {
            issue["code"] for issue in evaluate(p, pacing_v21=True)["issues"]
        })

    def test_visual_review_candidates_do_not_force_a_cut(self):
        speech = beat("voice", 11.2, speaker="办事员", verbatim="这张表要在街道办登记，登记好再拿去办粮本。")
        speech["kind"] = "speech"
        p = plan([
            dict(id=1, allocated_seconds=11.2, beats=[speech]),
            dict(id=2, allocated_seconds=0.8, beats=[beat("reply", 0.8)]),
        ], 12)
        report = evaluate(p, pacing_v21=True)
        self.assertEqual("PASS", report["status"])
        self.assertEqual([["LONG_SHOT", "LONG_DIALOGUE_HOLD"], ["SUBSECOND_SHOT"]],
                         [item["reasons"] for item in report["visual_review_candidates"]])

    def test_sixteen_second_silent_hold_is_distinguished_from_grouped_shots(self):
        single = plan([dict(id=1, allocated_seconds=16, beats=[beat("continuous action", 16)])], 16)
        grouped = plan([
            dict(id=index, allocated_seconds=seconds, beats=[beat(f"phase-{index}", seconds)])
            for index, seconds in enumerate([4.25, 5.5, 6.25], 1)
        ], 16)
        single_report = evaluate(single, pacing_v21=True)
        grouped_report = evaluate(grouped, pacing_v21=True)
        self.assertEqual("PASS", single_report["status"])
        self.assertEqual("PASS", grouped_report["status"])
        self.assertEqual([], grouped_report["visual_review_candidates"])
        self.assertEqual([{"card": "1-1A", "shot": 1, "shot_count": 1, "reasons": ["LONG_SHOT"],
                           "shot_seconds": 16, "speech_seconds": 0}], single_report["visual_review_candidates"])

    def test_after_uses_sum(self):
        self.assertEqual(shot_runtime(dict(id=1, beats=[beat("brake", 1), beat("speak", 2, after=["brake"])]))["runtime"]["preferred"], 3)

    def test_short_response_no_fixed_two_second_minimum(self):
        s = dict(id=1, beats=[beat("response", .7), beat("expression", .5, start_with="response", concurrency_reason="same response")])
        self.assertEqual(shot_runtime(s)["runtime"]["preferred"], .7)

    def test_description_length_does_not_change_time(self):
        b = beat("a", 2)
        s = dict(id=1, beats=[b])
        before = shot_runtime(s)["runtime"]
        b["description"] *= 10000
        self.assertEqual(shot_runtime(s)["runtime"], before)

    def test_cycle(self):
        s = dict(id=1, beats=[beat("a", 2, after=["b"]), beat("b", 3, after=["a"])])
        self.assertEqual(evaluate(plan([s]))["status"], "FAIL")

    def test_unknown_dependency(self):
        self.assertEqual(evaluate(plan([dict(id=1, beats=[beat("a", 2, after=["missing"])])]))["status"], "FAIL")

    def test_implicit_parallel_rejected(self):
        self.assertEqual(evaluate(plan([dict(id=1, beats=[beat("a", 2), beat("b", 3)])]))["status"], "FAIL")

    def test_false_parallel_resource_conflict(self):
        a = beat("a", 2, exclusive_resources=["right_hand"])
        b = beat("b", 1, start_with="a", concurrency_reason="attempt", exclusive_resources=["right_hand"])
        with self.assertRaisesRegex(ValueError, "INCOMPATIBLE"):
            shot_runtime(dict(id=1, beats=[a, b]))

    def test_precedence_and_sync_conflict(self):
        s = dict(id=1, beats=[beat("a", 2), beat("b", 1, after=["a"], start_with="a", concurrency_reason="bad")])
        with self.assertRaisesRegex(ValueError, "CONTRADICTS"):
            shot_runtime(s)

    def test_same_phase_not_counted_again_after_cut(self):
        r = evaluate(plan([dict(id=1, beats=[beat("same", 2)]), dict(id=2, beats=[beat("same", 2)])], 4))
        self.assertIn("EVENT_PHASE_COUNTED_TWICE", [i["code"] for i in r["issues"]])

    def test_arithmetic_correct_but_not_playable(self):
        b = beat("a", 35)
        r = evaluate(plan([dict(id=1, allocated_seconds=30, beats=[b])], 30))
        self.assertEqual(r["status"], "FAIL")
        self.assertIn("SHOT_BELOW_RUNTIME_FLOOR", [i["code"] for i in r["issues"]])

    def test_preferred_shortfall_is_not_fabricated_hard_floor(self):
        b = beat("a", 30)
        b["seconds"] = dict(floor=25, preferred=33, ceiling=38)
        r = evaluate(plan([dict(id=1, beats=[b])], 30))
        self.assertEqual(r["status"], "NEEDS_REVIEW")
        self.assertFalse(r["automatic_resplit"])

    def test_feedback_is_not_treated_as_measurement(self):
        p = plan([dict(id=1, beats=[beat("a", 30)])], 30)
        p["feedback"] = dict(kind="USER_ESTIMATE", total_required_range=[32, 35], basis="user judged after watching")
        r = evaluate(p)
        self.assertEqual(r["status"], "NEEDS_REVIEW")
        self.assertEqual(r["feedback"]["kind"], "USER_ESTIMATE")

    def test_fake_measurement_rejected(self):
        b = beat("a", 5)
        b["evidence"]["kind"] = "VIDEO_MEASURED"
        self.assertEqual(evaluate(plan([dict(id=1, beats=[b])], 5))["status"], "FAIL")

    def test_card_ids_stay_locked(self):
        p = plan([dict(id=1, beats=[beat("a", 5)])], 5)
        p["locked_card_ids"] = ["1-1A", "1-1B"]
        self.assertEqual(evaluate(p)["status"], "FAIL")

    def test_strict_contract_requires_locked_ids_minimum_count_and_split_reasons(self):
        p = strict_plan([dict(id=1, beats=[beat("a", 5)])], 5)
        self.assertEqual("PASS", evaluate(p, strict_contract=True)["status"])
        for key, code in (
            ("locked_card_ids", "LOCKED_CARD_IDS_MISSING"),
            ("minimum_necessary_card_count", "MINIMUM_NECESSARY_CARD_COUNT_MISSING"),
            ("card_boundary_reasons", "CARD_BOUNDARY_REASONS_MISSING"),
        ):
            with self.subTest(key=key):
                broken = copy.deepcopy(p)
                if key == "card_boundary_reasons":
                    broken["cards"].append(dict(id="1-1B", cap_seconds=30, selected_seconds=5,
                                                shots=[dict(id=1, beats=[beat("b", 5)])]))
                    broken["locked_card_ids"].append("1-1B")
                    broken["minimum_necessary_card_count"] = 2
                broken.pop(key)
                result = evaluate(broken, strict_contract=True)
                self.assertIn(code, [item["code"] for item in result["issues"]], result)

    def test_strict_multi_card_requires_exact_adjacent_boundary_reason(self):
        p = strict_plan([dict(id=1, beats=[beat("a", 5)])], 5)
        p["cards"].append(dict(id="1-1B", cap_seconds=30, selected_seconds=5,
                               shots=[dict(id=1, beats=[beat("b", 5)])]))
        p["locked_card_ids"] = ["1-1A", "1-1B"]
        p["minimum_necessary_card_count"] = 2
        p["card_boundary_reasons"] = [{
            "from_card": "1-1A", "to_card": "1-1B",
            "reason": "natural dialogue response boundary after the completed action",
        }]
        self.assertEqual("PASS", evaluate(p, strict_contract=True)["status"])
        p["card_boundary_reasons"][0]["to_card"] = "1-1C"
        codes = {item["code"] for item in evaluate(p, strict_contract=True)["issues"]}
        self.assertIn("CARD_BOUNDARY_REASON_COVERAGE_MISMATCH", codes)

    def test_no_cross_card_pooling(self):
        p = plan([dict(id=1, beats=[beat("a", 31)])], 30)
        p["locked_card_ids"].append("1-1B")
        p["cards"].append(dict(id="1-1B", cap_seconds=30, selected_seconds=30, hold_evidence="test", shots=[dict(id=1, beats=[beat("b", 20)])]))
        self.assertEqual(evaluate(p)["status"], "FAIL")

    def test_valid_graph_and_formal_hash_then_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "state").mkdir()
            f = root / "episodes/EP001/cards/1-1A.md"
            f.parent.mkdir(parents=True)
            f.write_text("抽卡时长：5秒\n【Seedance直接执行区｜整段复制】\n时长：5秒\n镜头1：动作\n", encoding="utf-8")
            p = plan([dict(id=1, allocated_seconds=5, beats=[beat("a", 5)])], 5)
            p["formal_sha256"] = {"1-1A": hashlib.sha256(f.read_bytes()).hexdigest()}
            (root / "state/temporal_beat_graph.json").write_text(json.dumps(p), encoding="utf-8")
            self.assertEqual(evaluate_project(root)["status"], "PASS")
            f.write_text(f.read_text(encoding="utf-8") + "changed", encoding="utf-8")
            self.assertEqual(evaluate_project(root)["status"], "FAIL")

    def test_strict_project_requires_fresh_persisted_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "state").mkdir()
            (root / "state/project_config.json").write_text(
                json.dumps({"workflow_version": "2.21.1", "runtime_feasibility_required": True}),
                encoding="utf-8",
            )
            formal = root / "episodes/EP001/cards/1-1A.md"
            formal.parent.mkdir(parents=True)
            formal.write_text(
                "抽卡时长：5秒\n【Seedance直接执行区｜整段复制】\n时长：5秒\n镜头1：动作\n",
                encoding="utf-8",
            )
            p = strict_plan([dict(id=1, allocated_seconds=5, beats=[beat("a", 5)])], 5)
            p["formal_sha256"] = {"1-1A": hashlib.sha256(formal.read_bytes()).hexdigest()}
            graph = root / "state/temporal_beat_graph.json"
            graph.write_text(json.dumps(p), encoding="utf-8")
            live = evaluate_project(root)
            self.assertEqual("PASS", live["status"], live)
            report = root / "state/runtime_feasibility_report.json"
            environment = os.environ.copy()
            environment["PYTHONIOENCODING"] = "utf-8"
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            script = Path(__file__).resolve().parents[1] / "scripts/runtime_critical_path_gate.py"
            missing_report = subprocess.run(
                [sys.executable, str(script), "--project", str(root)],
                capture_output=True, text=True, encoding="utf-8", env=environment,
            )
            self.assertNotEqual(0, missing_report.returncode)
            self.assertIn("RUNTIME_REPORT_PATH_REQUIRED", missing_report.stdout)
            persisted = subprocess.run(
                [sys.executable, str(script), "--project", str(root), "--report", str(report)],
                capture_output=True, text=True, encoding="utf-8", env=environment,
            )
            self.assertEqual(0, persisted.returncode, persisted.stderr or persisted.stdout)
            self.assertEqual("PASS", evaluate_project(root, require_stored_report=True)["status"])
            stored = json.loads(report.read_text(encoding="utf-8"))
            stored["gate_sha256"] = "0" * 64
            report.write_text(json.dumps(stored), encoding="utf-8")
            result = evaluate_project(root, require_stored_report=True)
            self.assertIn("RUNTIME_FEASIBILITY_REPORT_STALE", [item["code"] for item in result["issues"]])

    def test_nonfinite_and_reversed_range(self):
        for value in (float("nan"), float("inf"), -1, True):
            b = beat("a", 5)
            b["seconds"]["floor"] = value
            self.assertEqual(evaluate(plan([dict(id=1, beats=[b])], 5))["status"], "FAIL")

    def test_legacy_arithmetic_examples_preserved(self):
        root = Path(__file__).resolve().parent
        self.assertEqual(legacy_validate(json.loads((root / "duration_pass.json").read_text())), [])
        self.assertTrue(legacy_validate(json.loads((root / "duration_fail_15_plus_15.json").read_text())))

    def test_integer_rounding_cannot_hide_shortfall(self):
        p = plan([dict(id=1, beats=[beat("a", 1.5)]),dict(id=2, beats=[beat("b", 1.5)])], 3)
        self.assertIn("INTEGER_SHOT_FLOOR_EXCEEDS_CARD", [i["code"] for i in evaluate(p)["issues"]])

    def test_empty_formal_project_cannot_pass(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "state").mkdir()
            (root / "state/temporal_beat_graph.json").write_text(json.dumps(plan([dict(id=1, beats=[beat("a", 5)])], 5)), encoding="utf-8")
            self.assertEqual(evaluate_project(root)["status"], "FAIL")

    def test_invalid_root_type(self):
        self.assertEqual(evaluate([])["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
