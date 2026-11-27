#!/usr/bin/env python3
"""Project-level entry point for scene continuity and editorial seam gates."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from cross_segment_edit_interface_gate import evaluate_ledger as evaluate_edit_ledger
from scene_frame_continuity_gate import evaluate_ledger as evaluate_continuity_ledger
from scene_frame_continuity_gate import validate_prompt


def _load(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _items(data, key="segments"):
    value = data.get(key, []) if isinstance(data, dict) else []
    return value if isinstance(value, list) else []


def _scene_id(segment):
    return str(
        segment.get("production_scene_id") or segment.get("scene_uid")
        or segment.get("scene_id") or segment.get("source_scene_id") or ""
    )


def _expected_same_scene_boundaries(segment_map):
    segments = _items(segment_map)
    total = 0
    for previous, current in zip(segments, segments[1:]):
        prev_episode = str(previous.get("episode_uid") or previous.get("episode_id") or "")
        cur_episode = str(current.get("episode_uid") or current.get("episode_id") or "")
        if prev_episode and cur_episode and prev_episode != cur_episode:
            continue
        if _scene_id(previous) and _scene_id(previous) == _scene_id(current):
            total += 1
    return total


def _edit_ledger(state: Path, segment_map, continuity):
    path = state / "edit_interface_ledger.json"
    if path.exists():
        return _load(path, {})
    if isinstance(segment_map, dict):
        value = segment_map.get("edit_interface_ledger") or segment_map.get("edit_interfaces")
        if isinstance(value, (list, dict)):
            return {"interfaces": value} if isinstance(value, list) else value
    if isinstance(continuity, dict):
        value = continuity.get("edit_interface_ledger") or continuity.get("edit_interfaces")
        if isinstance(value, (list, dict)):
            return {"interfaces": value} if isinstance(value, list) else value
    return {}


def _has_machine_continuity(data):
    if not isinstance(data, dict):
        return False
    for key in ("continuity_records", "records", "cards", "segments"):
        rows = data.get(key)
        if isinstance(rows, list) and any(
            isinstance(row, dict)
            and any(name in row for name in ("start_state", "canonical_start_state", "continuity_in"))
            for row in rows
        ):
            return True
    return False


def _walk_dicts(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_dicts(child)


def validate_reference_blocking_confirmations(*documents):
    """An empty scene plate cannot prove the current character formation."""
    issues = []
    seen = set()
    empty_scene_kinds = {
        "SCENE_IMAGE", "EMPTY_SCENE_IMAGE", "SCENE_ASSET", "EMPTY_PLATE",
        "LOCATION_IMAGE", "BACKGROUND_IMAGE", "空景", "场景图",
    }
    blockout_kinds = {"CHARACTER_BLOCKOUT", "BLOCKOUT", "MASTER_ANCHOR", "STAGING_BLOCKOUT"}
    for document in documents:
        for item in _walk_dicts(document):
            if "blocking_confirmation" not in item:
                continue
            marker = id(item)
            if marker in seen:
                continue
            seen.add(marker)
            if item.get("blocking_confirmation") is not True:
                continue
            kind = str(
                item.get("reference_kind") or item.get("asset_kind")
                or item.get("kind") or item.get("type") or ""
            ).upper()
            evidence = bool(
                item.get("contains_character_blockout")
                or item.get("character_blockout_evidence")
                or item.get("blocking_evidence")
                or item.get("canonical_blocking_match")
                or str(item.get("blocking_reference_type") or "").upper() in blockout_kinds
                or kind in blockout_kinds
            )
            if kind in empty_scene_kinds and not evidence:
                issues.append({
                    "code": "SCENE_ASSET_FALSE_BLOCKING_CONFIRMATION",
                    "reference_id": str(
                        item.get("reference_id") or item.get("asset_id")
                        or item.get("id") or "?"
                    ),
                })
    return issues


def _prompt_anchor_issues(prompt_plan, segment_map, required):
    if not required:
        return []
    scene_by_segment = {
        str(s.get("segment_uid") or s.get("segment_id") or ""): _scene_id(s)
        for s in _items(segment_map)
    }
    previous_scene = None
    issues = []
    for segment in _items(prompt_plan):
        sid = str(segment.get("segment_uid") or segment.get("segment_id") or "?")
        scene = scene_by_segment.get(sid) or _scene_id(segment)
        require_start = bool(scene and scene == previous_scene)
        units = segment.get("execution_units") or [{"direct_prompt": segment.get("direct_prompt", "")}]
        names = segment.get("character_names") or []
        for unit_index, unit in enumerate(units, 1):
            prompt = str(unit.get("direct_prompt") or "")
            for code in validate_prompt(
                prompt, require_fixed=True, require_start=require_start,
                character_names=unit.get("character_names") or names,
            ):
                issues.append({
                    "code": code, "segment_id": sid, "unit_index": unit_index,
                })
        previous_scene = scene
    return issues


def _first_appearance_landmark_issues(prompt_plan, required):
    """Validate explicit landmarks for characters when they first enter a card.

    The contract is opt-in so historical projects remain valid.  A STATION
    landmark must be visible on the station-lock line; a SHOT_LOCAL or
    ENTRY_PATH landmark must be visible on its declared shot line.
    """
    if not required:
        return []
    valid_modes = {"STATION", "SHOT_LOCAL", "ENTRY_PATH"}

    def canonical(item, allow_stable_key=False):
        if allow_stable_key and isinstance(item, str):
            parts = [part.strip() for part in item.split("|", 3)]
            if len(parts) != 4:
                return None
            character, shot_value, landmark, mode = parts
        elif isinstance(item, dict):
            character = str(item.get("character") or "").strip()
            shot_value = item.get("shot")
            landmark = str(item.get("landmark") or "").strip()
            mode = str(item.get("mode") or "").strip().upper()
        else:
            return None
        try:
            shot = int(shot_value)
        except (TypeError, ValueError):
            return None
        mode = str(mode).upper()
        if not character or shot < 1 or not landmark or mode not in valid_modes:
            return None
        return character, shot, landmark, mode

    def stable_key(value):
        return "|".join((value[0], str(value[1]), value[2], value[3]))

    issues = []
    for segment in _items(prompt_plan):
        sid = str(segment.get("segment_uid") or segment.get("segment_id") or "?")
        landmarks = segment.get("first_appearance_landmarks")
        if not isinstance(landmarks, list):
            issues.append({
                "code": "FIRST_APPEARANCE_LANDMARK_MISSING",
                "segment_id": sid,
                "reason": "FIRST_APPEARANCE_LANDMARK_ARRAY_REQUIRED",
            })
            continue

        expected = segment.get("first_appearance_expected")
        expected_keys = []
        if not isinstance(expected, list):
            issues.append({
                "code": "FIRST_APPEARANCE_LANDMARK_MISSING",
                "segment_id": sid,
                "reason": "FIRST_APPEARANCE_EXPECTED_ARRAY_REQUIRED",
            })
        else:
            for index, item in enumerate(expected, 1):
                value = canonical(item, allow_stable_key=True)
                if value is None:
                    issues.append({
                        "code": "FIRST_APPEARANCE_LANDMARK_MISSING",
                        "segment_id": sid,
                        "expected_index": index,
                        "reason": "FIRST_APPEARANCE_EXPECTED_FIELDS_INVALID",
                    })
                else:
                    expected_keys.append(stable_key(value))

        prompts = []
        direct_prompt = segment.get("direct_prompt")
        if isinstance(direct_prompt, str) and direct_prompt.strip():
            prompts.append(direct_prompt)
        units = segment.get("execution_units")
        if isinstance(units, list):
            for unit in units:
                if not isinstance(unit, dict):
                    continue
                text = unit.get("direct_prompt")
                if isinstance(text, str) and text.strip() and text not in prompts:
                    prompts.append(text)

        actual_keys = []
        valid_items = []
        for index, item in enumerate(landmarks, 1):
            value = canonical(item)
            if value is None:
                issues.append({
                    "code": "FIRST_APPEARANCE_LANDMARK_MISSING",
                    "segment_id": sid,
                    "entry_index": index,
                    "reason": "FIRST_APPEARANCE_LANDMARK_FIELDS_INVALID",
                })
                continue

            character, shot, landmark, mode = value
            actual_keys.append(stable_key(value))
            valid_items.append((index, character, shot, landmark, mode))

        if isinstance(expected, list) and sorted(actual_keys) != sorted(expected_keys):
            issues.append({
                "code": "FIRST_APPEARANCE_LANDMARK_MISSING",
                "segment_id": sid,
                "reason": "FIRST_APPEARANCE_EXPECTED_SET_MISMATCH",
                "expected": sorted(expected_keys),
                "actual": sorted(actual_keys),
            })

        for index, character, shot, landmark, mode in valid_items:
            matched = False
            for prompt in prompts:
                lines = prompt.splitlines()
                if mode == "STATION":
                    candidate_lines = [
                        line for line in lines
                        if line.lstrip().startswith(("站位锁定：", "站位锁定:"))
                    ]
                else:
                    prefixes = (f"镜头{shot}：", f"镜头{shot}:")
                    candidate_lines = [
                        line for line in lines if line.lstrip().startswith(prefixes)
                    ]
                if any(character in line and landmark in line for line in candidate_lines):
                    matched = True
                    break
            if not matched:
                issues.append({
                    "code": "FIRST_APPEARANCE_LANDMARK_MISSING",
                    "segment_id": sid,
                    "entry_index": index,
                    "character": character,
                    "shot": shot,
                    "landmark": landmark,
                    "mode": mode,
                    "reason": "FIRST_APPEARANCE_LANDMARK_DIRECT_PROMPT_MAPPING_MISSING",
                })
    return issues


def evaluate_project(project_root: str | Path) -> dict:
    root = Path(project_root)
    state = root / "state"
    cfg = _load(state / "project_config.json", {}) or {}
    segment_map = _load(state / "segment_map.json", {}) or {}
    continuity = _load(state / "continuity_ledger.json", {}) or {}
    prompt_plan = _load(state / "prompt_plan.json", {}) or {}
    references = _load(state / "reference_target_plan.json", {}) or {}
    asset_context = _load(state / "asset_context.json", {}) or {}
    scene_asset_ledger = _load(state / "scene_asset_ledger.json", {}) or {}
    edit_ledger = _edit_ledger(state, segment_map, continuity)
    expected = _expected_same_scene_boundaries(segment_map)
    strict_mode = str(
        cfg.get("strict_mode") or cfg.get("workflow_strict_mode")
        or cfg.get("workflow_version") or cfg.get("base_workflow_version")
        or cfg.get("platform_profile_version") or ""
    ).upper()
    required = bool(cfg.get("machine_continuity_gates_required")) or "2.21.1" in strict_mode
    first_appearance_required = cfg.get("first_appearance_landmarks_required") is True
    asset_issues = validate_reference_blocking_confirmations(
        references, asset_context, scene_asset_ledger,
    )
    blocking_confirmation_present = any(
        "blocking_confirmation" in item
        for document in (references, asset_context, scene_asset_ledger)
        for item in _walk_dicts(document)
    )
    active = (
        required or first_appearance_required or _has_machine_continuity(continuity)
        or bool(edit_ledger) or blocking_confirmation_present
    )
    if not active:
        return {
            "status": "SKIP", "required": False, "issues": [],
            "reason": "NO_MACHINE_CONTINUITY_CONTRACT",
        }

    continuity_result = evaluate_continuity_ledger(
        continuity, require_records=required,
    )
    edit_result = evaluate_edit_ledger(
        edit_ledger,
        require_entries=required and expected > 0,
        expected_boundary_count=expected if required else None,
    )
    prompt_issues = _prompt_anchor_issues(prompt_plan, segment_map, required)
    first_appearance_issues = _first_appearance_landmark_issues(
        prompt_plan, first_appearance_required,
    )
    issues = (
        list(continuity_result.get("issues", []))
        + list(edit_result.get("issues", []))
        + prompt_issues
        + first_appearance_issues
        + asset_issues
    )
    return {
        "status": "PASS" if not issues else "FAIL",
        "required": required,
        "expected_same_scene_boundaries": expected,
        "continuity": continuity_result,
        "edit_interfaces": edit_result,
        "prompt_anchor_issues": prompt_issues,
        "first_appearance_landmarks_required": first_appearance_required,
        "first_appearance_landmark_issues": first_appearance_issues,
        "asset_blocking_issues": asset_issues,
        "issues": issues,
    }


def main():
    parser = argparse.ArgumentParser(description="Project continuity/edit-interface gate")
    parser.add_argument("--project", required=True)
    parser.add_argument("--report")
    args = parser.parse_args()
    result = evaluate_project(args.project)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] in {"PASS", "SKIP"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
