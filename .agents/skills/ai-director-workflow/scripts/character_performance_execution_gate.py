#!/usr/bin/env python3
"""Validate character-state coverage and executable per-shot performance directions."""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path


GENERIC_DIRECTIONS = {
    "按原文语气与当前刺激执行",
    "自然表演",
    "自然反应",
    "按角色设定表演",
}
REQUIRED_BIBLE_FIELDS = {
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
REQUIRED_SPEECH_FIELDS = {
    "tempo",
    "volume",
    "line_ending",
    "stress_strategy",
    "pause_strategy",
}
AUDIO_ONLY_MODES = {"PHONE_AUDIO", "ADJACENT_OS_AUDIO", "NARRATION_AUDIO"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def nonempty(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, tuple, set)):
        return bool(value)
    return True


def add_error(errors: list[dict], code: str, **details: object) -> None:
    errors.append({"code": code, **details})


def state_asset_key(value: object) -> str:
    return str((value or {}).get("asset_key") or "").strip() if isinstance(value, dict) else ""


def check_direct_prompt_selection(project: Path, row: dict, uid: str, errors: list[dict]) -> int:
    """Verify selected cues against their own rendered shot, without a label quota."""
    selection = row.get("direct_prompt_selection")
    if not isinstance(selection, dict):
        add_error(errors, "DIRECT_PROMPT_SELECTION_MISSING", shot_uid=uid)
        return 0
    mode = selection.get("mode")
    if mode not in {"EXPLICIT", "ALREADY_EXPRESSED"}:
        add_error(errors, "DIRECT_PROMPT_SELECTION_MODE_INVALID", shot_uid=uid)
        return 0
    if not nonempty(selection.get("source_refs")) or not str(selection.get("reason") or "").strip():
        add_error(errors, "DIRECT_PROMPT_SELECTION_EVIDENCE_MISSING", shot_uid=uid)
    relative = Path(str(selection.get("raw_file") or ""))
    candidate = (project / relative).resolve()
    root = (project / "raw_cards").resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        add_error(errors, "DIRECT_PROMPT_SELECTION_RAW_FILE_INVALID", shot_uid=uid)
        return 0
    text = candidate.read_text(encoding="utf-8")
    execution = re.split(r"【Seedance直接执行区[^】]*】", text, maxsplit=1)
    if len(execution) != 2:
        add_error(errors, "DIRECT_PROMPT_EXECUTION_ZONE_MISSING", shot_uid=uid)
        return 0
    number = selection.get("shot_number")
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        add_error(errors, "DIRECT_PROMPT_SELECTION_SHOT_NUMBER_INVALID", shot_uid=uid)
        return 0
    matches = re.findall(rf"(?m)^镜头{number}：[ \t]*(.*)$", execution[1])
    if len(matches) != 1:
        add_error(errors, "DIRECT_PROMPT_SELECTION_SHOT_NOT_UNIQUE", shot_uid=uid)
        return 0
    body = re.sub(r"@\[[^\]]+\]", "", matches[0])
    cues = selection.get("cues") if mode == "EXPLICIT" else selection.get("evidence_text")
    if not isinstance(cues, list) or not cues or any(not isinstance(cue, str) or not cue.strip() for cue in cues):
        add_error(errors, "DIRECT_PROMPT_SELECTED_CUES_MISSING", shot_uid=uid)
        return 0
    for cue in cues:
        plain = re.sub(r"@\[[^\]]+\]", "", cue)
        if plain not in body:
            add_error(errors, "DIRECT_PROMPT_SELECTED_CUE_NOT_IN_SHOT", shot_uid=uid, cue=cue)
        if plain in GENERIC_DIRECTIONS:
            add_error(errors, "GENERIC_PERFORMANCE_PHRASE_IN_DIRECT_PROMPT", shot_uid=uid, phrase=plain)
    return len(cues) if mode == "EXPLICIT" else 0


def evaluate_project(project: Path) -> dict:
    project = project.resolve()
    state = project / "state"
    errors: list[dict] = []
    required_paths = {
        "performance_plan": state / "performance_plan.json",
        "shot_plan": state / "shot_plan.json",
        "character_state_manifest": state / "character_state_manifest.json",
    }
    for label, path in required_paths.items():
        if not path.is_file():
            add_error(errors, "PERFORMANCE_EXECUTION_FILE_MISSING", file=label)
    if errors:
        return {"status": "FAIL", "metrics": {}, "errors": errors}

    performance = load(required_paths["performance_plan"])
    shot_plan = load(required_paths["shot_plan"])
    manifest = load(required_paths["character_state_manifest"])
    bibles = performance.get("characters") if isinstance(performance.get("characters"), list) else []
    performance_rows = performance.get("shots") if isinstance(performance.get("shots"), list) else []
    shots = shot_plan.get("shots") if isinstance(shot_plan.get("shots"), list) else []
    manifest_characters = manifest.get("characters") if isinstance(manifest.get("characters"), list) else []

    if str(performance.get("status") or "").upper() not in {"LOCKED", "PASS", "READY"}:
        add_error(errors, "PERFORMANCE_PLAN_NOT_LOCKED", status=performance.get("status"))

    manifest_ids: set[str] = set()
    manifest_state_keys: dict[str, set[str]] = {}
    default_state_count = 0
    other_state_count = 0
    for item in manifest_characters:
        character_id = str(item.get("character_id") or "").strip()
        if not character_id:
            add_error(errors, "CHARACTER_STATE_ID_MISSING")
            continue
        if character_id in manifest_ids:
            add_error(errors, "CHARACTER_STATE_DUPLICATE_CHARACTER", character=character_id)
        manifest_ids.add(character_id)
        default_state = item.get("default_state") if isinstance(item.get("default_state"), dict) else {}
        default_key = state_asset_key(default_state)
        all_states = item.get("all_states") if isinstance(item.get("all_states"), list) else []
        other_states = item.get("other_states") if isinstance(item.get("other_states"), list) else []
        keys = {state_asset_key(row) for row in all_states if state_asset_key(row)}
        manifest_state_keys[character_id] = keys
        if not default_key:
            add_error(errors, "CHARACTER_DEFAULT_STATE_MISSING", character=character_id)
        else:
            default_state_count += 1
            if default_key not in keys:
                add_error(errors, "CHARACTER_DEFAULT_STATE_NOT_IN_ALL_STATES", character=character_id, asset=default_key)
        other_state_count += len(other_states)
        for row in all_states:
            asset_key = state_asset_key(row)
            if not asset_key:
                add_error(errors, "CHARACTER_STATE_ASSET_KEY_MISSING", character=character_id)
            if not nonempty(row.get("state_type")):
                add_error(errors, "CHARACTER_STATE_TYPE_MISSING", character=character_id, asset=asset_key)
            if not nonempty(row.get("identity")) or not nonempty(row.get("visual_definition")):
                add_error(errors, "CHARACTER_STATE_VISUAL_DEFINITION_MISSING", character=character_id, asset=asset_key)
        for row in other_states:
            key = state_asset_key(row)
            if key and key not in keys:
                add_error(errors, "CHARACTER_OTHER_STATE_NOT_IN_ALL_STATES", character=character_id, asset=key)
        for row in (item.get("usage") or []) + (item.get("audio_only_usage") or []):
            key = str(row.get("asset_key") or "").strip()
            if key and key not in keys:
                add_error(errors, "CHARACTER_STATE_USAGE_UNREGISTERED", character=character_id, asset=key)

    for transition in manifest.get("transitions") or []:
        character_id = str(transition.get("character_id") or "").strip()
        known = manifest_state_keys.get(character_id, set())
        start = str(transition.get("from_asset_key") or "").strip()
        end = str(transition.get("to_asset_key") or "").strip()
        if not character_id or start not in known or end not in known or start == end:
            add_error(errors, "CHARACTER_STATE_TRANSITION_INVALID", character=character_id, start=start, end=end)
        if not nonempty(transition.get("basis")):
            add_error(errors, "CHARACTER_STATE_TRANSITION_BASIS_MISSING", character=character_id, start=start, end=end)

    bible_ids: set[str] = set()
    signatures_by_character: dict[str, tuple[str, ...]] = {}
    for bible in bibles:
        name = str(bible.get("name") or "").strip()
        character_id = str(bible.get("character_id") or name).strip()
        if not character_id:
            add_error(errors, "PERFORMANCE_BIBLE_CHARACTER_ID_MISSING", bible=name)
            continue
        bible_ids.add(character_id)
        if bible.get("tier") == "MAJOR":
            for field in REQUIRED_BIBLE_FIELDS:
                if not nonempty(bible.get(field)):
                    add_error(errors, "PERFORMANCE_BIBLE_FIELD_MISSING", character=character_id, field=field)
            speech = bible.get("speech_profile") if isinstance(bible.get("speech_profile"), dict) else {}
            for field in REQUIRED_SPEECH_FIELDS:
                if not nonempty(speech.get(field)):
                    add_error(errors, "PERFORMANCE_BIBLE_SPEECH_FIELD_MISSING", character=character_id, field=field)
        signature = (
            str(bible.get("public_mask") or "").strip(),
            str((bible.get("speech_profile") or {}).get("tempo") or "").strip(),
            str((bible.get("speech_profile") or {}).get("line_ending") or "").strip(),
        )
        if all(signature) and character_id not in signatures_by_character:
            signatures_by_character[character_id] = signature

    for character_id in sorted(manifest_ids - bible_ids):
        add_error(errors, "CHARACTER_PERFORMANCE_BIBLE_MISSING", character=character_id)

    signature_counts = Counter(signatures_by_character.values())
    distinct_signatures = len(signature_counts)
    character_signature_count = len(signatures_by_character)
    if character_signature_count >= 3:
        if distinct_signatures < 2:
            add_error(errors, "CHARACTER_BIBLES_NOT_DISTINCT", characters=character_signature_count, distinct=distinct_signatures)
        dominant = max(signature_counts.values(), default=0)
        if dominant > max(2, math.ceil(character_signature_count * 0.75)):
            add_error(errors, "CHARACTER_BIBLE_TEMPLATE_DOMINATES", characters=character_signature_count, dominant=dominant)

    rows_by_uid: dict[str, dict] = {}
    for row in performance_rows:
        uid = str(row.get("shot_uid") or "").strip()
        if not uid:
            add_error(errors, "PERFORMANCE_ROW_SHOT_UID_MISSING")
        elif uid in rows_by_uid:
            add_error(errors, "PERFORMANCE_ROW_DUPLICATE", shot_uid=uid)
        else:
            rows_by_uid[uid] = row

    selected_prompt_cue_count = 0
    dialogue_count = 0
    visible_dialogue_count = 0
    stimulus_bridge_count = 0
    impact_reaction_count = 0
    category_counts: Counter[str] = Counter()
    varied: dict[str, set[str]] = defaultdict(set)
    for shot in shots:
        uid = str(shot.get("shot_uid") or "").strip()
        row = rows_by_uid.get(uid)
        if row is None:
            add_error(errors, "PERFORMANCE_ROW_MISSING", shot_uid=uid)
            row = shot
        performance_value = str(row.get("performance") or shot.get("performance") or "").strip()
        if not performance_value or performance_value in GENERIC_DIRECTIONS:
            add_error(errors, "GENERIC_OR_EMPTY_PERFORMANCE", shot_uid=uid, value=performance_value)
        character = str(row.get("character") or shot.get("audio_owner") or shot.get("visual_owner") or "").strip()
        if character:
            varied[character].add(performance_value)
        category = str(row.get("category") or shot.get("performance_category") or "none").strip() or "none"
        category_counts[category] += 1
        bridge = str(row.get("stimulus_bridge") or shot.get("performance_stimulus_bridge") or "").strip()
        if bridge:
            stimulus_bridge_count += 1
        audio_owner = str(shot.get("audio_owner") or "").strip()
        if audio_owner:
            dialogue_count += 1
            selected_prompt_cue_count += check_direct_prompt_selection(project, row, uid, errors)
            vocal = str(row.get("vocal_cue") or shot.get("performance_vocal_cue") or "").strip()
            if not vocal:
                add_error(errors, "DIALOGUE_VOCAL_CUE_MISSING", shot_uid=uid, character=audio_owner)
            if str(shot.get("delivery_mode") or "") not in AUDIO_ONLY_MODES:
                visible_dialogue_count += 1
                visible = str(row.get("visible_cue") or shot.get("performance_visible_cue") or "").strip()
                if not visible:
                    add_error(errors, "VISIBLE_DIALOGUE_CUE_MISSING", shot_uid=uid, character=audio_owner)
        reaction_subject = str(row.get("reaction_subject") or shot.get("reaction_subject") or "").strip()
        if reaction_subject:
            impact_reaction_count += 1
            if not nonempty(row.get("reaction_timing") or shot.get("reaction_timing")):
                add_error(errors, "REACTION_TIMING_MISSING", shot_uid=uid, character=reaction_subject)

    shot_uids = {str(shot.get("shot_uid") or "").strip() for shot in shots}
    for uid in sorted(set(rows_by_uid) - shot_uids):
        add_error(errors, "PERFORMANCE_ROW_ORPHAN", shot_uid=uid)

    raw_paths = sorted((project / "raw_cards").rglob("*.raw.md"))
    raw_text = "\n".join(path.read_text(encoding="utf-8") for path in raw_paths)
    prompt_cue_count = len(re.findall(r"(?<!声音)表演：|声音表演：", raw_text))
    for phrase in GENERIC_DIRECTIONS:
        if phrase in raw_text:
            add_error(errors, "GENERIC_PERFORMANCE_PHRASE_IN_DIRECT_PROMPT", phrase=phrase)
    # Header counts are diagnostic only; actual selection is checked per shot above.
    if dialogue_count >= 4 and stimulus_bridge_count == 0:
        add_error(errors, "STIMULUS_RESPONSE_BRIDGES_MISSING")
    impact_categories = sum(category_counts.get(key, 0) for key in ("boundary", "evidence", "hurt"))
    if impact_categories and impact_reaction_count == 0:
        add_error(errors, "IMPACT_REACTION_SUBJECTS_MISSING")
    if len(shots) >= 20 and len(category_counts) < 3:
        add_error(errors, "PERFORMANCE_CATEGORY_VARIETY_LOW", categories=dict(category_counts))

    metrics = {
        "character_state_characters": len(manifest_ids),
        "default_states": default_state_count,
        "other_states": other_state_count,
        "performance_bibles": len(bibles),
        "distinct_character_signatures": distinct_signatures,
        "shots_checked": len(shots),
        "dialogue_shots_checked": dialogue_count,
        "visible_dialogue_shots_checked": visible_dialogue_count,
        "direct_prompt_performance_cues": selected_prompt_cue_count,
        "performance_header_count_diagnostic_only": prompt_cue_count,
        "stimulus_response_bridges": stimulus_bridge_count,
        "impact_reaction_subjects": impact_reaction_count,
        "performance_categories": dict(category_counts),
        "characters_with_varied_directions": sum(len(values) > 1 for values in varied.values()),
    }
    return {"status": "PASS" if not errors else "FAIL", "metrics": metrics, "errors": errors}


def write_report(project: Path, result: dict, report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    metrics = result.get("metrics") or {}
    lines = [
        "# 人物状态与情绪执行审计",
        "",
        f"- 状态：{result.get('status')}",
        f"- 人物状态：{metrics.get('character_state_characters', 0)}人；默认状态{metrics.get('default_states', 0)}份；其他状态{metrics.get('other_states', 0)}份",
        f"- 表演圣经：{metrics.get('performance_bibles', 0)}份；人物差异签名{metrics.get('distinct_character_signatures', 0)}种",
        f"- 逐镜检查：{metrics.get('shots_checked', 0)}镜；对白{metrics.get('dialogue_shots_checked', 0)}镜",
        f"- 直接执行表演提示：{metrics.get('direct_prompt_performance_cues', 0)}条",
        f"- 刺激—反应桥：{metrics.get('stimulus_response_bridges', 0)}处；冲击反应对象：{metrics.get('impact_reaction_subjects', 0)}处",
        "",
    ]
    if result.get("errors"):
        lines.extend(["## 错误", ""])
        lines.extend(f"- {json.dumps(item, ensure_ascii=False)}" for item in result["errors"])
    human = project / "reports" / "人物状态与情绪执行审计.md"
    human.parent.mkdir(parents=True, exist_ok=True)
    human.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Character-state and emotion execution gate")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    project = args.project.resolve()
    result = evaluate_project(project)
    report = args.report or (project / "state" / "character_performance_execution_gate.json")
    write_report(project, result, report)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
