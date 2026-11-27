#!/usr/bin/env python3
"""Pre-finalizer V2.20.9 dialogue-impact/action-reaction hard gate.

Creative reaction ownership must already be planned in the semantic ledger.
This pass never invents a reaction, changes a visual owner, rewrites dialogue,
or extends runtime.  Missing creative coverage is returned upstream.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import dialogue_action_reaction_v2_20_9 as reaction
import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer
import rebalance_single_relation_coverage_v2_20_5 as balance


REACTION_LINE_RE = re.compile(r"单人反应近景|不说话、嘴唇保持静止")


def card_id_from_path(path: Path) -> str:
    return path.name.removesuffix(".raw.md") if path.name.endswith(".raw.md") else path.stem


def handles_from_inventory(inventory_path: Path) -> dict[str, str]:
    registry = finalizer.parse_inventory(inventory_path.read_text(encoding="utf-8"))
    return {item.surface: item.handle for item in registry if item.typ == "CH"}


def shot_at(shots: list[str], shot_no: int) -> str:
    return shots[shot_no - 1] if 0 < shot_no <= len(shots) else ""


def actual_owner(line: str, handles: dict[str, str]) -> str:
    return reaction.plain_name(balance.shot_owner(line, handles))


def cue_hits(line: str, cues: list[object]) -> tuple[int, list[str]]:
    normalized = [str(item).strip() for item in cues if str(item).strip()]
    missing = [cue for cue in normalized if cue not in line]
    return len(normalized) - len(missing), missing


def audit_impact_claim(
    card_id: str,
    claim: dict,
    shots: list[str],
    handles: dict[str, str],
    physical_presence: set[str],
) -> list[dict]:
    failures: list[dict] = []
    claim_id = str(claim.get("claim_id") or "")
    requirement = str(claim.get("reaction_requirement") or "OPTIONAL").upper()
    owner = reaction.reaction_owner(claim)
    audio_owner = reaction.audio_owner(claim)
    coverage = reaction.coverage_shots(claim)
    roles = reaction.justified_reaction_roles(claim)

    if owner and owner not in roles:
        failures.append({
            "code": "REACTION_OWNER_WITHOUT_DRAMATIC_CAUSE",
            "card": card_id,
            "claim": claim_id,
            "reaction_owner": owner,
        })
    if owner and owner not in physical_presence:
        failures.append({
            "code": "REACTION_OWNER_NOT_PHYSICAL",
            "card": card_id,
            "claim": claim_id,
            "reaction_owner": owner,
        })
    if requirement == "REQUIRED" and not coverage:
        failures.append({"code": "TARGETED_DIALOGUE_REACTION_MISSING", "card": card_id, "claim": claim_id})
        return failures

    appraisal = claim.get("stimulus_appraisal")
    if requirement == "REQUIRED":
        if not isinstance(appraisal, dict) or not all(
            str(appraisal.get(key) or "").strip()
            for key in ("perceived_stakes", "knowledge_state", "response_mode")
        ):
            failures.append({"code": "REACTION_APPRAISAL_MISSING", "card": card_id, "claim": claim_id})

    valid_coverage = False
    for shot_no in coverage:
        line = shot_at(shots, shot_no)
        if not line:
            failures.append({"code": "REACTION_COVERAGE_SHOT_MISSING", "card": card_id, "claim": claim_id, "shot": shot_no})
            continue
        line_owner = actual_owner(line, handles)
        if line_owner != owner:
            failures.append({
                "code": "REACTION_VISUAL_OWNER_DRIFT",
                "card": card_id,
                "claim": claim_id,
                "shot": shot_no,
                "expected": owner,
                "actual": line_owner,
            })
            continue
        reaction_timing = str(claim.get("reaction_timing") or "IMPACT").upper()
        speech_continues_under_reaction = reaction_timing in {"IMPACT", "HELD"}
        if audio_owner and audio_owner != owner and speech_continues_under_reaction:
            if f"{audio_owner}@" not in line and f"{audio_owner}画外继续说：" not in line:
                failures.append({
                    "code": "REACTION_AUDIO_OWNER_MISSING",
                    "card": card_id,
                    "claim": claim_id,
                    "shot": shot_no,
                    "audio_owner": audio_owner,
                })
            if "画外继续说：" not in line or "不说话、嘴唇保持静止" not in line:
                failures.append({
                    "code": "REACTION_LIP_SYNC_AMBIGUOUS",
                    "card": card_id,
                    "claim": claim_id,
                    "shot": shot_no,
                })
        required_cues = claim.get("required_visible_cues", [])
        minimum = int(claim.get("minimum_visible_cue_count") or (1 if required_cues else 0))
        hits, missing = cue_hits(line, required_cues if isinstance(required_cues, list) else [])
        if hits < minimum:
            failures.append({
                "code": "REACTION_APPRAISAL_DRIFT",
                "card": card_id,
                "claim": claim_id,
                "shot": shot_no,
                "missing_visible_cues": missing,
            })
        forbidden = claim.get("forbidden_visible_cues", [])
        forbidden_hits = [str(item) for item in forbidden if str(item) and str(item) in line] if isinstance(forbidden, list) else []
        if forbidden_hits:
            failures.append({
                "code": "REACTION_APPRAISAL_DRIFT",
                "card": card_id,
                "claim": claim_id,
                "shot": shot_no,
                "forbidden_visible_cues": forbidden_hits,
            })
        valid_coverage = True
    if requirement == "REQUIRED" and not valid_coverage and coverage:
        failures.append({"code": "TARGETED_DIALOGUE_REACTION_MISSING", "card": card_id, "claim": claim_id})
    return failures


def audit_preline_chain(card_id: str, chain: dict, shots: list[str], handles: dict[str, str]) -> list[dict]:
    failures: list[dict] = []
    chain_id = str(chain.get("chain_id") or "")
    shot_no = int(chain.get("final_shot") or 0)
    line = shot_at(shots, shot_no)
    speaker = reaction.plain_name(chain.get("dialogue_owner"))
    cues = [str(item) for item in chain.get("required_action_cues", []) if str(item)]
    if not line or not speaker or not cues:
        return [{"code": "PRELINE_ACTION_STATE_UNRESOLVED", "card": card_id, "chain": chain_id, "shot": shot_no}]

    plain_line = re.sub(r"@\[[^\]]+CH\]", "", line)
    dialogue_positions = [value for value in (plain_line.find(f"{speaker}："), plain_line.find(f"{speaker}:")) if value >= 0]
    dialogue_pos = min(dialogue_positions) if dialogue_positions else -1
    positions = [plain_line.find(cue) for cue in cues]
    if dialogue_pos < 0 or any(value < 0 for value in positions) or positions != sorted(positions) or any(value > dialogue_pos for value in positions):
        failures.append({
            "code": "PRELINE_ACTION_STATE_UNRESOLVED",
            "card": card_id,
            "chain": chain_id,
            "shot": shot_no,
            "required_order": cues + [f"{speaker}开口"],
        })

    if bool(chain.get("merge_required", True)) and shot_no > 1:
        previous = shot_at(shots, shot_no - 1)
        previous_owner = actual_owner(previous, handles)
        if previous_owner == speaker and any(cue in previous for cue in cues):
            failures.append({
                "code": "SAME_SUBJECT_PRELINE_JUMP_CUT",
                "card": card_id,
                "chain": chain_id,
                "action_shot": shot_no - 1,
                "dialogue_shot": shot_no,
            })
    return failures


def audit_action_event(card_id: str, event: dict, shots: list[str]) -> list[dict]:
    failures: list[dict] = []
    event_id = str(event.get("event_id") or "")
    action_shot = int(event.get("action_shot") or 0)
    action_line = shot_at(shots, action_shot)
    triggers = [str(item) for item in event.get("action_trigger_cues", []) if str(item)]
    if not action_line or (triggers and not any(cue in action_line for cue in triggers)):
        failures.append({"code": "ACTION_EVENT_TRIGGER_MISSING", "card": card_id, "event": event_id, "shot": action_shot})

    coverage = reaction.coverage_shots(event)
    maximum_delay = int(event.get("max_reaction_delay_shots") or 1)
    target = reaction.plain_name(event.get("action_target"))
    required_cues = event.get("required_visible_cues", [])
    found = False
    for shot_no in coverage:
        line = shot_at(shots, shot_no)
        if not line or shot_no < action_shot or shot_no > action_shot + maximum_delay:
            continue
        hits, _ = cue_hits(line, required_cues if isinstance(required_cues, list) else [])
        minimum = int(event.get("minimum_visible_cue_count") or (1 if required_cues else 0))
        if target and target in reaction.plain_name(line) and hits >= minimum:
            found = True
            break
        if target and target in line and hits >= minimum:
            found = True
            break
    if bool(event.get("reaction_required", True)) and not found:
        failures.append({
            "code": "ACTION_TARGET_REACTION_MISSING",
            "card": card_id,
            "event": event_id,
            "action_target": target,
            "action_shot": action_shot,
        })
    return failures


def audit_command(card_id: str, command: dict, shots: list[str]) -> list[dict]:
    shot_no = int(command.get("shot") or 0)
    line = shot_at(shots, shot_no)
    text = str(command.get("line_text") or "")
    cues = command.get("required_delivery_cues", [])
    cues = cues if isinstance(cues, list) else []
    hits, missing = cue_hits(line, cues)
    minimum = int(command.get("minimum_delivery_cue_count") or len(cues))
    if not line or (text and text not in line) or hits < minimum:
        return [{
            "code": "BOUNDARY_COMMAND_INTENSITY_UNDERSPECIFIED",
            "card": card_id,
            "shot": shot_no,
            "line_text": text,
            "missing_delivery_cues": missing,
        }]
    return []


def audit_budgets(card_id: str, ledger: dict) -> list[dict]:
    failures: list[dict] = []
    claims = {str(item.get("claim_id") or ""): item for item in reaction.impact_claims(ledger, card_id)}
    for budget in reaction.reaction_budgets(ledger, card_id):
        budget_id = str(budget.get("budget_id") or "")
        ids = [str(item) for item in budget.get("claim_ids", [])]
        selected = [claims[item] for item in ids if item in claims]
        coverage = sorted({shot for claim in selected for shot in reaction.coverage_shots(claim)})
        maximum_reactions = int(budget.get("max_reaction_shots") or len(selected))
        if len(coverage) > maximum_reactions:
            failures.append({
                "code": "REACTION_OVER_COVERAGE",
                "card": card_id,
                "budget": budget_id,
                "coverage_shots": coverage,
                "max_reaction_shots": maximum_reactions,
            })

        maximum_debt = int(budget.get("max_unanswered_impacts") or 2)
        events: list[tuple[int, str]] = []
        for claim in selected:
            source_shot = int(claim.get("source_shot") or 0)
            if source_shot:
                events.append((source_shot, "impact"))
            for shot_no in reaction.coverage_shots(claim):
                events.append((shot_no, "reaction"))
        debt = 0
        peak = 0
        for _, kind in sorted(events, key=lambda item: (item[0], 0 if item[1] == "impact" else 1)):
            if kind == "impact":
                debt += 1
                peak = max(peak, debt)
            else:
                debt = 0
        if peak > maximum_debt:
            failures.append({
                "code": "CONSECUTIVE_ATTACK_REACTION_DEBT",
                "card": card_id,
                "budget": budget_id,
                "peak_unanswered_impacts": peak,
                "max_unanswered_impacts": maximum_debt,
            })
    return failures


def audit_card(card_id: str, text: str, ledger: dict, handles: dict[str, str]) -> list[dict]:
    failures: list[dict] = []
    record = reaction.card_record(ledger, card_id)
    if not record:
        return [{"code": "REACTION_IMPACT_LEDGER_CARD_MISSING", "card": card_id}]
    status = reaction.card_status(ledger, card_id)
    if status == reaction.SKIP:
        return failures

    shots = cards.direct_shot_lines(text)
    physical_presence = {reaction.plain_name(item) for item in record.get("physical_presence", [])}
    claims = reaction.impact_claims(ledger, card_id)
    tracked_reaction_shots = {shot for claim in claims for shot in reaction.coverage_shots(claim)}

    for claim in claims:
        failures.extend(audit_impact_claim(card_id, claim, shots, handles, physical_presence))
    for chain in reaction.preline_chains(ledger, card_id):
        failures.extend(audit_preline_chain(card_id, chain, shots, handles))
    for event in reaction.action_events(ledger, card_id):
        failures.extend(audit_action_event(card_id, event, shots))
    for command in reaction.command_lines(ledger, card_id):
        failures.extend(audit_command(card_id, command, shots))
    failures.extend(audit_budgets(card_id, ledger))

    if not str(record.get("untracked_reaction_override_reason") or "").strip():
        for index, line in enumerate(shots, start=1):
            if REACTION_LINE_RE.search(line) and index not in tracked_reaction_shots:
                failures.append({
                    "code": "REACTION_OWNER_WITHOUT_DRAMATIC_CAUSE",
                    "card": card_id,
                    "shot": index,
                    "reason": "reaction shot is absent from V2.20.9 impact ledger",
                })
    return failures


def enforce(cards_root: Path, ledger_path: Path, inventory_path: Path, apply: bool = False) -> dict:
    ledger = reaction.load_ledger(ledger_path)
    failures = reaction.validate_shape(ledger)
    handles = handles_from_inventory(inventory_path)
    paths = sorted(cards_root.glob("EP*/*.raw.md"), key=balance.card_key)
    for path in paths:
        failures.extend(audit_card(card_id_from_path(path), path.read_text(encoding="utf-8"), ledger, handles))
    return {
        "workflow_version": "2.20.9",
        "policy": "DRAMATIC_IMPACT_AND_ACTION_REACTION_COVERAGE_PRECEDES_CAMERA_BALANCE",
        "status": "PASS" if not failures else "FAIL",
        "cards": len(paths),
        "mutations": 0,
        "apply_requested": bool(apply),
        "hard_failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--reaction-ledger", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--report")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    payload = enforce(Path(args.cards_root), Path(args.reaction_ledger), Path(args.inventory), args.apply)
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 65


if __name__ == "__main__":
    raise SystemExit(main())
