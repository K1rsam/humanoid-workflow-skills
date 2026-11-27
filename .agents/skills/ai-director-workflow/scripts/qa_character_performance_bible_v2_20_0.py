#!/usr/bin/env python3
"""Validate V2.20.0 persistent Character Performance Bible."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_PROFILE = {
    "public_mask",
    "private_pressure",
    "speech_profile",
    "gaze_baseline",
    "microexpression_palette",
    "microaction_palette",
    "relationship_modes",
    "stage_arc",
    "forbidden_drift",
}
REQUIRED_SPEECH = {"tempo", "volume", "line_ending", "stress_strategy", "pause_strategy"}
GENERIC_REACTIONS = {
    "视线短暂停住，呼吸略收，反应克制且不抢台词",
    "眼神复杂",
    "微微一愣",
}


def nonempty(value: object) -> bool:
    return bool(value) and (not isinstance(value, str) or bool(value.strip()))


def validate(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    failures: list[str] = []
    if data.get("workflow_version") != "2.20.0":
        failures.append("PERFORMANCE_BIBLE_VERSION_MISMATCH")
    characters = data.get("characters")
    if not isinstance(characters, list) or not characters:
        return failures + ["MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING"]
    seen = set()
    for item in characters:
        name = str(item.get("name", "")).strip()
        if not name:
            failures.append("PERFORMANCE_BIBLE_CHARACTER_NAME_MISSING")
            continue
        if name in seen:
            failures.append(f"PERFORMANCE_BIBLE_DUPLICATE_CHARACTER:{name}")
        seen.add(name)
        if item.get("tier") != "MAJOR":
            continue
        for key in REQUIRED_PROFILE:
            if not nonempty(item.get(key)):
                failures.append(f"MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING:{name}:{key}")
        speech = item.get("speech_profile", {})
        for key in REQUIRED_SPEECH:
            if not nonempty(speech.get(key)):
                failures.append(f"CHARACTER_VOICE_GENERIC:{name}:{key}")
        if not item.get("relationship_modes"):
            failures.append(f"RELATIONSHIP_MODE_MISSING:{name}")
        visible = [
            str(entry.get("visible_behavior", "")).strip().rstrip("。")
            for key in ("microexpression_palette", "microaction_palette")
            for entry in item.get(key, [])
        ]
        if any(value in GENERIC_REACTIONS for value in visible):
            failures.append(f"CHARACTER_VOICE_GENERIC:{name}:generic_reaction_template")
        if len(visible) != len(set(visible)):
            failures.append(f"PERFORMANCE_PALETTE_REPETITION:{name}")
        for key in ("microexpression_palette", "microaction_palette"):
            for entry in item.get(key, []):
                if not entry.get("trigger") or not entry.get("visible_behavior"):
                    failures.append(f"MICROACTION_WITHOUT_TRIGGER:{name}:{key}")
    return sorted(set(failures))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bible")
    parser.add_argument("--report")
    args = parser.parse_args()
    path = Path(args.bible)
    failures = validate(path) if path.exists() else ["MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING"]
    payload = {"workflow_version": "2.20.0", "status": "PASS" if not failures else "FAIL", "hard_failures": failures}
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 51


if __name__ == "__main__":
    raise SystemExit(main())
