#!/usr/bin/env python3
"""Validate the narrative-first cinematic decision contract."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

VALID_DECISIONS = {"SINGLE_SHOT", "MULTI_SHOT"}
VALID_JOBS = {"INFORMATION", "EMOTION", "SPACE", "ACTION", "TRANSITION"}
VALID_REFERENCE_MODES = {"NONE", "T2V", "I2V", "START_FRAME", "START_END_FRAME"}


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _shot_uids(value):
    found = []

    def walk(item):
        if isinstance(item, dict):
            uid = item.get("shot_uid")
            if uid:
                found.append(str(uid))
            for child in item.values():
                walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)

    walk(value)
    return list(dict.fromkeys(found))


def evaluate_project(project: Path, *, production_shot_uids: list[str | None] | None = None) -> dict:
    state_dir = project / "state"
    contract_path = state_dir / "cinematic_decision_state.json"
    shot_plan_path = state_dir / "shot_plan.json"
    issues = []
    if not contract_path.is_file():
        return {"status": "FAIL", "issues": [{"code": "CINEMATIC_DECISION_STATE_MISSING"}]}
    try:
        data = _load(contract_path)
    except Exception as exc:
        return {"status": "FAIL", "issues": [{"code": "CINEMATIC_DECISION_STATE_INVALID_JSON", "detail": str(exc)}]}

    beats = data.get("beats")
    if data.get("status") != "LOCKED":
        issues.append({"code": "CINEMATIC_DECISION_NOT_LOCKED"})
    if data.get("style_authority") != "VISUAL_BIBLE":
        issues.append({"code": "CINEMATIC_STYLE_AUTHORITY_INVALID"})
    if data.get("named_creator_references_analysis_only") is not True:
        issues.append({"code": "NAMED_CREATOR_EXECUTION_BOUNDARY_UNCONFIRMED"})
    if not isinstance(beats, list) or not beats:
        issues.append({"code": "CINEMATIC_BEATS_MISSING"})
        beats = []

    seen_beats = set()
    seen_shots = []
    for index, beat in enumerate(beats, 1):
        where = str(beat.get("beat_id") or f"beat#{index}") if isinstance(beat, dict) else f"beat#{index}"
        if not isinstance(beat, dict):
            issues.append({"code": "CINEMATIC_BEAT_INVALID", "beat": where})
            continue
        if where in seen_beats:
            issues.append({"code": "CINEMATIC_BEAT_DUPLICATE", "beat": where})
        seen_beats.add(where)
        decision = beat.get("decision")
        shots = beat.get("shots")
        if decision not in VALID_DECISIONS:
            issues.append({"code": "SHOT_COUNT_DECISION_INVALID", "beat": where})
        if not isinstance(shots, list):
            issues.append({"code": "CINEMATIC_SHOTS_MISSING", "beat": where})
            continue
        if decision == "SINGLE_SHOT" and len(shots) != 1:
            issues.append({"code": "SINGLE_SHOT_COUNT_INVALID", "beat": where})
        if decision == "MULTI_SHOT" and len(shots) < 2:
            issues.append({"code": "MULTI_SHOT_COUNT_INVALID", "beat": where})
        for shot_index, shot in enumerate(shots, 1):
            if not isinstance(shot, dict):
                issues.append({"code": "CINEMATIC_SHOT_INVALID", "beat": where, "shot": shot_index})
                continue
            uid = str(shot.get("shot_uid") or "").strip()
            if not uid:
                issues.append({"code": "CINEMATIC_SHOT_UID_MISSING", "beat": where, "shot": shot_index})
            else:
                seen_shots.append(uid)
            if shot.get("narrative_job") not in VALID_JOBS:
                issues.append({"code": "NARRATIVE_JOB_INVALID", "beat": where, "shot": uid or shot_index})
            for field in ("primary_information_owner", "unique_value", "hold_or_cut_reason"):
                if not str(shot.get(field) or "").strip():
                    issues.append({"code": f"{field.upper()}_MISSING", "beat": where, "shot": uid or shot_index})
            tags = shot.get("visible_control_tags")
            if not isinstance(tags, list) or not 2 <= len(tags) <= 5 or any(not str(x).strip() for x in tags):
                issues.append({"code": "VISIBLE_CONTROL_TAGS_INVALID", "beat": where, "shot": uid or shot_index})
            if decision == "MULTI_SHOT" and shot_index > 1 and not str(shot.get("cut_trigger") or "").strip():
                issues.append({"code": "MULTI_SHOT_CUT_TRIGGER_MISSING", "beat": where, "shot": uid or shot_index})
            reference = shot.get("reference_lock")
            if not isinstance(reference, dict) or reference.get("mode") not in VALID_REFERENCE_MODES:
                issues.append({"code": "REFERENCE_LOCK_INVALID", "beat": where, "shot": uid or shot_index})
            elif reference.get("mode") not in {"NONE", "T2V"}:
                fields = reference.get("locked_fields")
                if not isinstance(fields, list) or not fields:
                    issues.append({"code": "REFERENCE_LOCK_FIELDS_MISSING", "beat": where, "shot": uid or shot_index})
                if reference.get("owns_blocking") is True:
                    issues.append({"code": "REFERENCE_IMAGE_FALSE_BLOCKING_OWNERSHIP", "beat": where, "shot": uid or shot_index})

    duplicates = sorted({uid for uid in seen_shots if seen_shots.count(uid) > 1})
    for uid in duplicates:
        issues.append({"code": "CINEMATIC_SHOT_DUPLICATE", "shot": uid})
    if shot_plan_path.is_file():
        try:
            expected = set(_shot_uids(_load(shot_plan_path)))
            actual = set(seen_shots)
            for uid in sorted(expected - actual):
                issues.append({"code": "CINEMATIC_SHOT_NOT_COVERED", "shot": uid})
            for uid in sorted(actual - expected):
                issues.append({"code": "CINEMATIC_SHOT_NOT_IN_SHOT_PLAN", "shot": uid})
        except Exception as exc:
            issues.append({"code": "SHOT_PLAN_CROSSCHECK_FAILED", "detail": str(exc)})
    elif production_shot_uids is not None:
        issues.append({"code": "CINEMATIC_SHOT_PLAN_MISSING"})
    if production_shot_uids is not None and (
        any(not isinstance(uid, str) or not uid for uid in production_shot_uids)
        or sorted(production_shot_uids) != sorted(seen_shots)
    ):
        issues.append({"code": "CINEMATIC_PRODUCTION_SHOT_MISMATCH"})
    return {"status": "FAIL" if issues else "PASS", "contract": str(contract_path), "issues": issues}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    result = evaluate_project(Path(args.project).resolve())
    if args.report:
        path = Path(args.report).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
