#!/usr/bin/env python3
"""Skill17 QA for the V2.20.4 ten-second semantic-hold policy."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import enforce_long_dialogue_reaction_cut as rule


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()

    root = Path(args.project).resolve()
    ledger_path = root / "state" / "long_dialogue_reaction_cut_ledger.json"
    if not ledger_path.exists():
        payload = {"status": "FAIL", "hard_failures": ["DIALOGUE_SEMANTIC_CUT_LEDGER_MISSING"]}
        print(json.dumps(payload, ensure_ascii=False))
        return 1

    ledger = json.loads(read(ledger_path))
    trigger = float(ledger.get("long_dialogue_threshold_seconds", 10.0))
    maximum = float(ledger.get("max_dialogue_visual_hold_seconds", 10.0))
    failures = list(ledger.get("hard_failures", []))
    checked = 0

    if abs(trigger - 10.0) > 0.01 or abs(maximum - 10.0) > 0.01:
        failures.append("DIALOGUE_HOLD_POLICY_NOT_10S")

    for entry in ledger.get("entries", []):
        uid = entry.get("atom_uid")
        if float(entry.get("preferred_seconds", 0)) <= trigger:
            failures.append(f"DIALOGUE_SEMANTIC_CUT_FALSE_POSITIVE:{uid}")
        shots = entry.get("coverage_shots", [])
        if len(shots) < 2:
            failures.append(f"DIALOGUE_VISUAL_HOLD_OVER_10S:{uid}")
        if not entry.get("reaction_shots"):
            failures.append(f"LONG_DIALOGUE_NO_LISTENER_CUT:{uid}")
        for shot in shots:
            card_id = shot.get("card_id")
            shot_no = shot.get("shot_no")
            if float(shot.get("preferred_seconds", 0)) > maximum + 0.01:
                failures.append(f"DIALOGUE_VISUAL_HOLD_OVER_10S:{card_id}:镜头{shot_no}")
            fragment = str(shot.get("spoken_fragment", ""))
            if not re.search(r"(?:……|[，。！？；、：,”\",!?;:—])$", fragment):
                failures.append(f"DIALOGUE_SEMANTIC_CUT_MISSING:{card_id}:镜头{shot_no}")
            card_path = next(iter(root.glob(f"episodes/EP*/cards/{card_id}.md")), None)
            if not card_path:
                failures.append(f"LONG_DIALOGUE_CARD_MISSING:{card_id}")
                continue
            lines = rule.direct_shot_lines(read(card_path))
            index = int(shot_no or 0) - 1
            line = lines[index] if 0 <= index < len(lines) else ""
            if shot.get("reaction_cut"):
                if not rule.explicit_offscreen_owner(line):
                    failures.append(f"LONG_DIALOGUE_AUDIO_OWNER_MISSING:{card_id}:镜头{shot_no}")
                if not rule.reaction_lips_are_protected(line):
                    failures.append(f"REACTION_LIP_SYNC_AMBIGUOUS:{card_id}:镜头{shot_no}")
                if not re.search(r"clean\s*single|单人反应中近景|单人近景", line, re.I):
                    failures.append(f"LONG_DIALOGUE_REACTION_NOT_CLEAN_SINGLE:{card_id}:镜头{shot_no}")
                if shot.get("trailing_action") and "台词落下后镜头立即转接并完整拍清：" not in line:
                    failures.append(f"LONG_DIALOGUE_TRAILING_ACTION_NOT_VISUALIZED:{card_id}:镜头{shot_no}")
            checked += 1

    unique = sorted(set(failures))
    payload = {
        "status": "PASS" if not unique else "FAIL",
        "workflow_version": "2.20.4",
        "dialogue_turns_over_10s": len(ledger.get("entries", [])),
        "coverage_shots_checked": checked,
        "reaction_shots": int(ledger.get("reaction_shots", 0)),
        "max_visual_hold_seconds": maximum,
        "hard_failures": unique,
        "skill17_gate": "PASS" if not unique else "BLOCKED",
    }
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not unique else 1


if __name__ == "__main__":
    raise SystemExit(main())
