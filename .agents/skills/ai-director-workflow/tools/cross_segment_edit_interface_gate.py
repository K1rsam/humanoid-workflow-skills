#!/usr/bin/env python3
"""Deterministic cross-segment editorial seam checks for V2.17.0."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


SHOT_SIZE_RANK = {
    "EWS": 1, "WS": 2, "LS": 2, "FS": 3,
    "MLS": 4, "MS": 5, "MCU": 6, "CU": 7, "ECU": 8,
    "大全景": 1, "远景": 2, "全景": 3, "中远景": 4,
    "中景": 5, "中近景": 6, "近景": 7, "特写": 8,
}


def similar_scale(a, b) -> bool:
    if a == b:
        return True
    ra = SHOT_SIZE_RANK.get(str(a).upper(), SHOT_SIZE_RANK.get(str(a)))
    rb = SHOT_SIZE_RANK.get(str(b).upper(), SHOT_SIZE_RANK.get(str(b)))
    return ra is not None and rb is not None and abs(ra - rb) <= 1


MACHINE_SHOT_FIELDS = ("visual_owner", "shot_size", "camera_angle_deg", "motion_state")
BOUNDARY_MODES = {"MATCH_CONTINUE", "EDITORIAL_CUT", "SCENE_BREAK"}


def _scene_id(value):
    return str(
        value.get("production_scene_id") or value.get("scene_uid")
        or value.get("scene_id") or value.get("source_scene_id") or ""
    )


def _truth(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "no", "off"}
    return bool(value)


def _angle(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def evaluate(
    outgoing: dict,
    incoming: dict,
    interface: dict | None,
    *,
    require_machine_fields: bool = False,
) -> dict:
    errors = []
    if not interface:
        errors.append("EDIT_INTERFACE_UNDESIGNED")
        return {"status": "FAIL", "errors": errors}

    boundary_mode = str(interface.get("boundary_mode") or "").upper()
    if boundary_mode and boundary_mode not in BOUNDARY_MODES:
        errors.append("EDIT_INTERFACE_BOUNDARY_MODE_INVALID")
    if require_machine_fields and not boundary_mode:
        errors.append("EDIT_INTERFACE_BOUNDARY_MODE_MISSING")

    out_scene, in_scene = _scene_id(outgoing), _scene_id(incoming)
    if "same_scene" in interface:
        same_scene_boundary = _truth(interface.get("same_scene"))
    elif out_scene and in_scene:
        same_scene_boundary = out_scene == in_scene
    else:
        same_scene_boundary = boundary_mode != "SCENE_BREAK"
    if boundary_mode == "SCENE_BREAK" and same_scene_boundary:
        errors.append("EDIT_INTERFACE_BOUNDARY_MODE_SCENE_MISMATCH")
    if boundary_mode == "MATCH_CONTINUE" and not same_scene_boundary:
        errors.append("EDIT_INTERFACE_BOUNDARY_MODE_SCENE_MISMATCH")

    if require_machine_fields:
        missing = [
            f"outgoing.{field}" for field in MACHINE_SHOT_FIELDS
            if outgoing.get(field) in (None, "")
        ] + [
            f"incoming.{field}" for field in MACHINE_SHOT_FIELDS
            if incoming.get(field) in (None, "")
        ]
        if not outgoing.get("terminal_canonical_state_hash"):
            missing.append("outgoing.terminal_canonical_state_hash")
        if not incoming.get("start_canonical_state_hash"):
            missing.append("incoming.start_canonical_state_hash")
        if missing:
            errors.append("EDIT_INTERFACE_MACHINE_FIELDS_MISSING")
        if same_scene_boundary:
            outgoing_side = outgoing.get("camera_side") or interface.get("outgoing_camera_side")
            incoming_side = incoming.get("camera_side") or interface.get("incoming_camera_side")
            if not outgoing_side or not incoming_side:
                errors.append("EDIT_INTERFACE_CAMERA_SIDE_MISSING")
            elif str(outgoing_side) != str(incoming_side) and not interface.get("camera_side_change_reason"):
                errors.append("EDIT_INTERFACE_CAMERA_SIDE_BREAK")

    if incoming.get("reenacts_previous_completed_action"):
        errors.append("CROSS_CARD_REENACTMENT")

    if incoming.get("world_state_changed_for_edit"):
        errors.append("EDIT_INTERFACE_WORLD_STATE_BREAK")

    same_subject = outgoing.get("visual_owner") == incoming.get("visual_owner")
    same_scale = similar_scale(outgoing.get("shot_size"), incoming.get("shot_size"))
    angle_delta = abs(_angle(incoming.get("camera_angle_deg")) - _angle(outgoing.get("camera_angle_deg"))) % 360
    angle_delta = min(angle_delta, 360-angle_delta)
    same_angle = angle_delta < 20
    frozen = outgoing.get("motion_state") == "STATIC" and incoming.get("motion_state") == "STATIC"
    has_exception = bool(interface.get("same_subject_exception_reason"))
    mask = interface.get("visual_discontinuity_mask_method")

    if boundary_mode != "SCENE_BREAK" and same_subject and same_scale and same_angle and not has_exception:
        errors.append("CROSS_CARD_SAME_SUBJECT_SAME_SCALE")
    if boundary_mode != "SCENE_BREAK" and same_subject and same_scale and same_angle and frozen and not mask and not has_exception:
        errors.append("CROSS_CARD_FROZEN_POSE_RESTART")

    if interface.get("padding_only"):
        errors.append("EDIT_BRIDGE_PADDING")

    terminal_hash = outgoing.get("terminal_canonical_state_hash")
    start_hash = incoming.get("start_canonical_state_hash")
    hashes_differ = terminal_hash and start_hash and terminal_hash != start_hash
    if boundary_mode == "MATCH_CONTINUE" and hashes_differ:
        errors.append("EDIT_INTERFACE_WORLD_STATE_BREAK")
    elif boundary_mode == "EDITORIAL_CUT" and hashes_differ:
        explicit_change = bool(
            interface.get("scene_change") or interface.get("time_change")
            or interface.get("scene_time_change_reason")
        )
        if not explicit_change:
            errors.append("EDIT_INTERFACE_WORLD_STATE_BREAK")
    elif boundary_mode not in BOUNDARY_MODES and hashes_differ:
        # Backward-compatible direct calls retain the legacy safety behavior.
        errors.append("EDIT_INTERFACE_WORLD_STATE_BREAK")

    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "metrics": {
            "same_subject": same_subject,
            "same_scale": same_scale,
            "angle_delta": angle_delta,
            "frozen": frozen,
            "mask_method": mask,
            "boundary_mode": boundary_mode or None,
            "same_scene": same_scene_boundary,
        },
    }


def _entries(data):
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if not isinstance(data, dict):
        return []
    for key in ("interfaces", "edit_interfaces", "edit_interface_ledger", "boundaries"):
        value = data.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []


def evaluate_ledger(data, *, require_entries=False, expected_boundary_count=None) -> dict:
    entries = _entries(data)
    issues = []
    if require_entries and not entries:
        issues.append({"code": "EDIT_INTERFACE_LEDGER_MISSING"})
    if expected_boundary_count is not None and len(entries) < int(expected_boundary_count):
        issues.append({
            "code": "EDIT_INTERFACE_BOUNDARY_COVERAGE_INCOMPLETE",
            "expected": int(expected_boundary_count),
            "actual": len(entries),
        })
    if expected_boundary_count is not None and len(entries) > int(expected_boundary_count):
        issues.append({
            "code": "EDIT_INTERFACE_BOUNDARY_COVERAGE_AMBIGUOUS",
            "expected": int(expected_boundary_count),
            "actual": len(entries),
        })

    seen_boundaries = set()
    for index, entry in enumerate(entries, 1):
        boundary_id = str(
            entry.get("boundary_id")
            or f"{entry.get('from_segment_id', '?')}->{entry.get('to_segment_id', '?')}"
            or index
        )
        if boundary_id in seen_boundaries:
            issues.append({"code": "EDIT_INTERFACE_BOUNDARY_DUPLICATED", "boundary_id": boundary_id})
        seen_boundaries.add(boundary_id)
        outgoing = entry.get("outgoing") or entry.get("outgoing_shot") or {}
        incoming = entry.get("incoming") or entry.get("incoming_shot") or {}
        interface = dict(entry.get("interface") or entry.get("edit_interface") or {})
        for key in (
            "boundary_mode", "same_scene", "scene_change", "time_change",
            "scene_time_change_reason", "outgoing_camera_side",
            "incoming_camera_side", "camera_side_change_reason",
        ):
            if key in entry and key not in interface:
                interface[key] = entry[key]
        result = evaluate(
            outgoing, incoming, interface, require_machine_fields=True,
        )
        for code in result.get("errors", []):
            issues.append({"code": code, "boundary_id": boundary_id})
    return {
        "status": "PASS" if not issues else "FAIL",
        "boundary_count": len(entries),
        "issues": issues,
    }


def main():
    parser = argparse.ArgumentParser(description="Cross-segment edit-interface ledger gate")
    parser.add_argument("ledger")
    parser.add_argument("--required", action="store_true")
    parser.add_argument("--expected-boundaries", type=int)
    parser.add_argument("--report")
    args = parser.parse_args()
    data = json.loads(Path(args.ledger).read_text(encoding="utf-8"))
    result = evaluate_ledger(
        data,
        require_entries=args.required,
        expected_boundary_count=args.expected_boundaries,
    )
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
