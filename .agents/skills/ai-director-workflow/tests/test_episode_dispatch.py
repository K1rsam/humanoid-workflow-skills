from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import episode_dispatch as work


class EpisodeDispatchTest(unittest.TestCase):
    def setUp(self):
        self.state = work.plan(1, 9, ["job-A", "job-B"], ["job-R"])
        self.rows = self.state["episodes"]
        self.issue = {"id": "f1", "finding": "片段3镜头2，收信人隔桌拿不到信"}

    def test_even_plan_and_sparse_episode_order(self):
        self.assertEqual([r["author"] for r in self.rows], ["job-A"] * 5 + ["job-B"] * 4)
        work.validate_lanes([(6, "B"), (1, "A"), (4, "a")])
        for pairs in ([(1, "A"), (1, "B")], [(1, "A"), (2, "B"), (3, "Ａ")], []):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                work.validate_lanes(pairs)

    def test_backlog_is_per_writer(self):
        for row in self.rows[:3]:
            row["status"] = "review"
        report = work.dispatch(self.state)
        self.assertEqual(report["paused_authors"], ["job-A"])
        self.assertEqual(report["pending_reviews"], 3)
        self.assertEqual([(a["episode"], a["action"]) for a in report["actions"]], [(6, "draft"), (1, "review")])
        self.rows[0].update(status="pass", reviewer="job-R")
        self.assertEqual(work.dispatch(self.state)["actions"][0]["episode"], 4)

    def test_fix_and_recheck_before_new_work(self):
        self.rows[0].update(status="review")
        self.rows[1].update(status="repair", reviewer="job-R", issues=[self.issue])
        report = work.dispatch(self.state)
        self.assertEqual(report["actions"][0], {"actor": "job-A", "episode": 2, "action": "repair"})
        self.rows[1].update(status="review")
        with self.assertRaisesRegex(ValueError, "未修"):
            work.dispatch(self.state)
        self.issue["fix"] = "来人把信推到桌边"
        self.assertEqual(work.dispatch(self.state)["actions"][-1], {"actor": "job-R", "episode": 2, "action": "recheck"})

    def test_multiple_findings_must_close_individually(self):
        issue = dict(self.issue, fix="来人把信推到桌边", resolution="手在桌边接住信，距离已足够")
        row = self.rows[0]
        row.update(status="pass", reviewer="job-R", issues=[issue])
        work.dispatch(self.state)
        for other in [issue, dict(self.issue, id="f2"), dict(issue, id="f2", resolution="通过")]:
            row["issues"] = [issue, other]
            with self.subTest(other=other), self.assertRaises(ValueError):
                work.dispatch(self.state)

    def test_isolate_roles_and_no_invented_reviewer(self):
        for field in ("finisher", "repairer", "reviewer"):
            self.rows[0][field] = "job-B"
            with self.subTest(field=field), self.assertRaises(ValueError):
                work.dispatch(self.state)
            del self.rows[0][field]
        self.state["reviewers"] = ["JOB-Ａ"]
        with self.assertRaisesRegex(ValueError, "独审"):
            work.dispatch(self.state)
        self.state["reviewers"] = []
        self.rows[0].update(status="review")
        self.assertFalse(any(a["action"] == "review" for a in work.dispatch(self.state)["actions"]))

    def test_cli_is_read_only_and_suggests_assistant(self):
        args = [sys.executable, "-B", "-X", "utf8", work.__file__]
        blob = subprocess.check_output(args + ["--plan", "2", "13", "--writers", *"ABCDEF", "--reviewers", "main"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_bytes(blob)
            report = json.loads(subprocess.check_output(args + [str(path)]))
            self.assertEqual(report["suggested_assistants"], 1)
            self.assertEqual([a["episode"] for a in report["actions"]], [2, 4, 6, 8, 10, 12])
            self.assertEqual(path.read_bytes(), blob)


if __name__ == "__main__":
    unittest.main()
