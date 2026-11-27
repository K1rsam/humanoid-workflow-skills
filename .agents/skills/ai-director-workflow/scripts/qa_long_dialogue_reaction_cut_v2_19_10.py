#!/usr/bin/env python3
"""Final Skill17 QA for the 10-second long-dialogue reaction-cut rule."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import enforce_long_dialogue_reaction_cut as rule


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    ledger_path = root / "state" / "long_dialogue_reaction_cut_ledger.json"
    if not ledger_path.exists():
        print(json.dumps({"status": "FAIL", "hard_failures": ["LONG_DIALOGUE_LEDGER_MISSING"]}, ensure_ascii=False))
        return 1
    ledger = json.loads(read(ledger_path))
    failures = list(ledger.get("hard_failures", []))
    checked = 0
    for entry in ledger.get("entries", []):
        if float(entry.get("preferred_seconds", 0)) <= 10.0:
            failures.append(f"LONG_DIALOGUE_LEDGER_FALSE_POSITIVE:{entry.get('atom_uid')}")
        shots = entry.get("coverage_shots", [])
        if len(shots) < 2:
            failures.append(f"LONG_DIALOGUE_UNCUT_OVER_10S:{entry.get('atom_uid')}")
        if not entry.get("reaction_shots"):
            failures.append(f"LONG_DIALOGUE_NO_LISTENER_CUT:{entry.get('atom_uid')}")
        for shot in shots:
            if float(shot.get("preferred_seconds", 0)) > 10.01:
                failures.append(f"LONG_DIALOGUE_UNCUT_OVER_10S:{shot.get('card_id')}:镜头{shot.get('shot_no')}")
            card_path = next(iter(root.glob(f"episodes/EP*/cards/{shot.get('card_id')}.md")), None)
            if not card_path:
                failures.append(f"LONG_DIALOGUE_CARD_MISSING:{shot.get('card_id')}")
                continue
            card = read(card_path)
            lines = rule.direct_shot_lines(card)
            index = int(shot.get("shot_no", 0)) - 1
            line = lines[index] if 0 <= index < len(lines) else ""
            if shot.get("reaction_cut"):
                if not rule.explicit_offscreen_owner(line):
                    failures.append(f"LONG_DIALOGUE_AUDIO_OWNER_MISSING:{shot.get('card_id')}:镜头{shot.get('shot_no')}")
                if not rule.reaction_lips_are_protected(line):
                    failures.append(f"REACTION_LIP_SYNC_AMBIGUOUS:{shot.get('card_id')}:镜头{shot.get('shot_no')}")
                if shot.get("trailing_action") and "台词落下后镜头立即转接并完整拍清：" not in line:
                    failures.append(f"LONG_DIALOGUE_TRAILING_ACTION_NOT_VISUALIZED:{shot.get('card_id')}:镜头{shot.get('shot_no')}")
            checked += 1
    unique = sorted(set(failures))
    result = {
        "status": "PASS" if not unique else "FAIL",
        "long_dialogue_atoms": len(ledger.get("entries", [])),
        "coverage_shots_checked": checked,
        "reaction_shots": int(ledger.get("reaction_shots", 0)),
        "max_visual_hold_seconds": 10.0,
        "hard_failures": unique,
        "skill17_gate": "PASS" if not unique else "BLOCKED",
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not unique else 1


if __name__ == "__main__":
    raise SystemExit(main())
