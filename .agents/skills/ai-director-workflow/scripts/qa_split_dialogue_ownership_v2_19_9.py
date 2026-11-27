#!/usr/bin/env python3
"""Final Skill17 QA for split-dialogue continuation ownership."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import enforce_split_dialogue_owner as owner
import finalize_seedance_prompt as finalizer


EXEC_MARKER = "【Seedance直接执行区｜整段复制】"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    errors: list[str] = []
    ledger_path = root / "state" / "split_dialogue_owner_ledger.json"
    if not ledger_path.exists():
        print(json.dumps({"status": "FAIL", "errors": ["SPLIT_DIALOGUE_LEDGER_MISSING"]}, ensure_ascii=False))
        return 1
    ledger = json.loads(read(ledger_path))
    inventory_candidates = sorted((root / "state").glob("asset_inventory_v2_19_9.txt"))
    if not inventory_candidates:
        inventory_candidates = sorted((root / "_tmp").glob("asset_inventory_v2_19_9.txt"))
    if not inventory_candidates:
        errors.append("SPLIT_DIALOGUE_INVENTORY_MISSING")
        inventory_path = None
    else:
        inventory_path = inventory_candidates[0]

    raw_root = root / "_tmp" / "raw_cards"
    atoms_path = root / "state" / "script_atoms.json"
    discovered = []
    if inventory_path and raw_root.exists() and atoms_path.exists():
        discovered = owner.discover(raw_root, atoms_path, inventory_path)
        expected_keys = {(item.card_id, item.shot_no, item.speaker, item.fragment) for item in discovered}
        ledger_keys = {
            (str(item["card_id"]), int(item["shot_no"]), str(item["speaker"]), str(item["fragment"]))
            for item in ledger.get("entries", [])
        }
        missing = expected_keys - ledger_keys
        extra = ledger_keys - expected_keys
        errors.extend(f"SPLIT_DIALOGUE_LEDGER_OMISSION:{item[0]}:镜头{item[1]}" for item in sorted(missing))
        errors.extend(f"SPLIT_DIALOGUE_LEDGER_DRIFT:{item[0]}:镜头{item[1]}" for item in sorted(extra))

    checked = 0
    for item in ledger.get("entries", []):
        sid = str(item["card_id"])
        shot_no = int(item["shot_no"])
        speaker = str(item["speaker"])
        label = str(item["owner_label"])
        fragment = str(item["fragment"])
        card_path = next(iter(root.glob(f"episodes/EP*/cards/{sid}.md")), None)
        if not card_path:
            errors.append(f"SPLIT_DIALOGUE_CARD_MISSING:{sid}")
            continue
        card = read(card_path)
        if EXEC_MARKER not in card:
            errors.append(f"SPLIT_DIALOGUE_EXEC_ZONE_MISSING:{sid}")
            continue
        audit, direct = card.split(EXEC_MARKER, 1)
        shot_line = next((line for line in direct.splitlines() if line.startswith(f"镜头{shot_no}：")), "")
        compact = owner.compact(shot_line)
        expected = label + fragment
        occurrence = owner.Occurrence(
            atom_uid=str(item.get("atom_uid", "")), card_id=sid, card_path="",
            shot_no=shot_no, fragment=fragment, atom_start=int(item.get("atom_start", 0)),
            speaker=speaker, voice_mark=str(item.get("voice_mark", "")), owner_label=label,
        )
        if not owner.owner_present(compact, occurrence):
            plain = finalizer.TAG_RE.sub("", compact)
            plain_expected = finalizer.TAG_RE.sub("", expected)
            if plain_expected in plain:
                if not plain.startswith(plain.split(plain_expected, 1)[0] + plain_expected):
                    errors.append(f"SPLIT_DIALOGUE_OWNER_DRIFT:{sid}:镜头{shot_no}:{speaker}")
                else:
                    errors.append(f"SPLIT_DIALOGUE_SPEAKER_MISSING:{sid}:镜头{shot_no}:{speaker}")
            else:
                errors.append(f"SPLIT_DIALOGUE_SPEAKER_MISSING:{sid}:镜头{shot_no}:{speaker}")
            continue
        body_start = compact.find(fragment)
        body = compact[body_start:body_start + len(fragment)] if body_start >= 0 else ""
        if finalizer.TAG_RE.search(body):
            errors.append(f"SPLIT_DIALOGUE_BODY_TAG_CONTAMINATION:{sid}:镜头{shot_no}")
        # Audit must remain verbatim; the compiler-only owner tag may not leak.
        if label in audit:
            errors.append(f"SPLIT_DIALOGUE_OWNER_LEAK_IN_AUDIT:{sid}:镜头{shot_no}")
        checked += 1

    if ledger.get("hard_failures"):
        errors.extend(f"SPLIT_DIALOGUE_LEDGER_HARD_FAIL:{value}" for value in ledger["hard_failures"])
    if int(ledger.get("required_continuations", -1)) != len(ledger.get("entries", [])):
        errors.append("SPLIT_DIALOGUE_LEDGER_COUNT_MISMATCH")

    result = {
        "status": "PASS" if not errors else "FAIL",
        "required_continuations": len(ledger.get("entries", [])),
        "checked_continuations": checked,
        "discovered_continuations": len(discovered),
        "hard_failures": errors,
        "skill17_gate": "PASS" if not errors else "BLOCKED",
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
