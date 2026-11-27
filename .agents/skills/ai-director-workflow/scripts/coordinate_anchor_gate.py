#!/usr/bin/env python3
"""V2.13 deterministic cross-card coordinate/state handoff gate."""
import json, sys
from pathlib import Path

COORD_EPS = 1e-6
FIELD_CODES = {
    "ground_contact_anchor": "CROSS_CARD_GROUND_CONTACT_RESET",
    "pose": "CROSS_CARD_POSE_RESET",
    "body_facing": "CROSS_CARD_BODY_FACING_RESET",
    "contact_state": "CROSS_CARD_CONTACT_RESET",
    "held_props": "CROSS_CARD_PROP_RESET",
    "left_hand_state": "CROSS_CARD_PROP_HAND_RESET",
    "right_hand_state": "CROSS_CARD_PROP_HAND_RESET",
    "physical_capability": "CROSS_CARD_PHYSICAL_STATE_RESET",
    "gaze_target": "CROSS_CARD_GAZE_RESET",
    "gaze_quality": "CROSS_CARD_GAZE_RESET",
    "motion_state": "CROSS_CARD_MOTION_RESET",
    "motion_vector": "CROSS_CARD_MOTION_RESET",
    "action_phase": "CROSS_CARD_ACTION_PHASE_RESET",
}


def norm(v):
    if v is None:
        return None
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def fail(errors, code, msg):
    errors.append(f"{code}: {msg}")


def field_changed(a, b, field):
    # Only enforce optional fields when they exist in either state.
    if field not in a and field not in b:
        return False
    return norm(a.get(field)) != norm(b.get(field))


def check_pair(data):
    errors = []
    a = data["segment_a_end"]
    b = data["segment_b_start"]
    if a.get("scene_frame_id") != b.get("scene_frame_id"):
        fail(errors, "CROSS_CARD_SCENE_FRAME_RESET", "scene coordinate frame changed across continuous cards")

    ach = a.get("characters", {})
    bch = b.get("characters", {})
    for uid, av in ach.items():
        if uid not in bch:
            fail(errors, "CROSS_CARD_CHARACTER_DROP", f"{uid} missing at B start")
            continue
        bv = bch[uid]
        legal_move = bool(bv.get("position_change_reason") and bv.get("movement_path"))
        ax, az = av.get("world_x"), av.get("world_z")
        bx, bz = bv.get("world_x"), bv.get("world_z")
        if None in (ax, az, bx, bz):
            fail(errors, "MISSING_WORLD_COORDINATE", f"{uid} missing world_x/world_z")
        else:
            moved = abs(float(ax)-float(bx)) > COORD_EPS or abs(float(az)-float(bz)) > COORD_EPS
            if moved and not legal_move:
                fail(errors, "CROSS_CARD_WORLD_POSITION_RESET", f"{uid} A.end=({ax},{az}) B.start=({bx},{bz}) without legal movement")

        if field_changed(av, bv, "relation_topology") and not legal_move:
            fail(errors, "CROSS_CARD_RELATION_TOPOLOGY_RESET", f"{uid} relation topology changed")

        for field, code in FIELD_CODES.items():
            if field_changed(av, bv, field):
                # body facing / gaze / motion may legally change only if the change is explicitly visible/planned.
                if field in {"body_facing", "gaze_target", "gaze_quality", "motion_state", "motion_vector"} and legal_move:
                    continue
                fail(errors, code, f"{uid} {field} changed from {av.get(field)!r} to {bv.get(field)!r}")

    if data.get("world_changed_only_to_preserve_screen_side"):
        fail(errors, "SCREEN_WORLD_CONFLATION", "world position was changed only to preserve screen-side composition")
    if data.get("unsupported_scene_anchor"):
        fail(errors, "UNSUPPORTED_SCENE_ANCHOR", "model-facing anchor uses scene geometry not supported by screenplay")
    if data.get("anchor_over_specification"):
        fail(errors, "ANCHOR_OVER_SPECIFICATION", "anchor is more specific than screenplay evidence")
    return errors


def main():
    if len(sys.argv) != 2:
        print("usage: coordinate_anchor_gate.py fixture.json", file=sys.stderr)
        return 2
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    errors = check_pair(data)
    if errors:
        print("FAIL")
        for e in errors:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
