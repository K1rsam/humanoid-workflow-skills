#!/usr/bin/env python3
"""Validate V2.20.9 stimulus appraisal and escalation profiles for MAJOR roles."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def audit(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    characters = payload.get("characters", []) if isinstance(payload, dict) else []
    failures: list[dict] = []
    majors = 0
    for character in characters if isinstance(characters, list) else []:
        if not isinstance(character, dict) or str(character.get("tier") or "").upper() != "MAJOR":
            continue
        majors += 1
        name = str(character.get("name") or "")
        profiles = character.get("stimulus_appraisal_profiles")
        escalations = character.get("escalation_triggers")
        if not isinstance(profiles, list) or not profiles:
            failures.append({"code": "CHARACTER_STIMULUS_APPRAISAL_MISSING", "character": name})
            profiles = []
        if not isinstance(escalations, list) or not escalations:
            failures.append({"code": "CHARACTER_ESCALATION_TRIGGER_MISSING", "character": name})
            escalations = []

        response_modes = set()
        for index, profile in enumerate(profiles, start=1):
            if not isinstance(profile, dict):
                failures.append({"code": "CHARACTER_STIMULUS_APPRAISAL_INVALID", "character": name, "profile": index})
                continue
            required = ("stimulus_class", "perceived_stakes", "knowledge_state", "response_mode")
            missing = [key for key in required if not str(profile.get(key) or "").strip()]
            cues = profile.get("visible_cues")
            if missing or not isinstance(cues, list) or not any(str(item).strip() for item in cues):
                failures.append({
                    "code": "CHARACTER_STIMULUS_APPRAISAL_INVALID",
                    "character": name,
                    "profile": index,
                    "missing": missing,
                })
            response_modes.add(str(profile.get("response_mode") or ""))
        if len(profiles) > 1 and len(response_modes) <= 1:
            failures.append({"code": "CHARACTER_REACTION_MAGNITUDE_FLAT", "character": name})

        for index, trigger in enumerate(escalations, start=1):
            if not isinstance(trigger, dict):
                failures.append({"code": "CHARACTER_ESCALATION_TRIGGER_INVALID", "character": name, "trigger": index})
                continue
            required = ("trigger_class", "response_mode", "performance_delta")
            missing = [key for key in required if not str(trigger.get(key) or "").strip()]
            if missing:
                failures.append({
                    "code": "CHARACTER_ESCALATION_TRIGGER_INVALID",
                    "character": name,
                    "trigger": index,
                    "missing": missing,
                })

    if majors == 0:
        failures.append({"code": "MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING"})
    return {
        "workflow_version": "2.20.9",
        "status": "PASS" if not failures else "FAIL",
        "major_characters": majors,
        "hard_failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bible")
    parser.add_argument("--report")
    args = parser.parse_args()
    payload = audit(Path(args.bible))
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 67


if __name__ == "__main__":
    raise SystemExit(main())

