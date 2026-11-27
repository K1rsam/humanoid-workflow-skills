#!/usr/bin/env python3
"""Run the V2.20.4 shot-logic checks as one final read-only gate."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(script: str, project: Path) -> dict:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), str(project)],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )
    try:
        payload = json.loads(result.stdout.strip())
    except json.JSONDecodeError:
        payload = {"status": "FAIL", "hard_failures": [f"QA_OUTPUT_INVALID:{script}"]}
    payload["exit_code"] = result.returncode
    if result.returncode and not payload.get("hard_failures"):
        payload["hard_failures"] = [f"QA_NONZERO_EXIT:{script}:{result.returncode}"]
        payload["status"] = "FAIL"
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    project = Path(args.project).resolve()
    checks = {
        "group_emotion_coverage": run("qa_group_emotion_coverage_v2_20_3.py", project),
        "single_closeup_shot_logic": run("qa_single_closeup_shot_logic_v2_20_4.py", project),
        "long_dialogue_semantic_hold": run("qa_long_dialogue_semantic_hold_v2_20_4.py", project),
    }
    failures = sorted({failure for result in checks.values() for failure in result.get("hard_failures", [])})
    payload = {
        "workflow_version": "2.20.4",
        "status": "PASS" if not failures else "FAIL",
        "checks": checks,
        "hard_failures": failures,
        "skill17_gate": "PASS" if not failures else "BLOCKED",
    }
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 57


if __name__ == "__main__":
    raise SystemExit(main())
