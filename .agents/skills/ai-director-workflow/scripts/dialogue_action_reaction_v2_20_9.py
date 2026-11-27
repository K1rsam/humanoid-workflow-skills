#!/usr/bin/env python3
"""Shared V2.20.9 dialogue-impact and action-reaction ledger helpers.

The semantic current exchange pair still owns OTS geometry.  This ledger owns
who may receive an impact/action reaction, why that reaction is justified, and
how strongly the character is allowed to respond.
"""
from __future__ import annotations

import json
from pathlib import Path

import current_exchange_pair_v2_20_8 as exchange_pair


ACTIVE = "ACTIVE"
SKIP = "SKIP"


def load_ledger(path: Path | None) -> dict:
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("REACTION_IMPACT_LEDGER_INVALID")
    return payload


def card_record(ledger: dict, card_id: str) -> dict | None:
    cards = ledger.get("cards")
    if not isinstance(cards, dict):
        return None
    record = cards.get(str(card_id))
    return record if isinstance(record, dict) else None


def card_status(ledger: dict, card_id: str) -> str | None:
    record = card_record(ledger, card_id)
    if not record:
        return None
    return str(record.get("status") or ACTIVE).upper()


def impact_claims(ledger: dict, card_id: str) -> list[dict]:
    record = card_record(ledger, card_id) or {}
    values = record.get("impact_claims", [])
    return [item for item in values if isinstance(item, dict)] if isinstance(values, list) else []


def preline_chains(ledger: dict, card_id: str) -> list[dict]:
    record = card_record(ledger, card_id) or {}
    values = record.get("preline_action_chains", [])
    return [item for item in values if isinstance(item, dict)] if isinstance(values, list) else []


def action_events(ledger: dict, card_id: str) -> list[dict]:
    record = card_record(ledger, card_id) or {}
    values = record.get("action_events", [])
    return [item for item in values if isinstance(item, dict)] if isinstance(values, list) else []


def command_lines(ledger: dict, card_id: str) -> list[dict]:
    record = card_record(ledger, card_id) or {}
    values = record.get("command_lines", [])
    return [item for item in values if isinstance(item, dict)] if isinstance(values, list) else []


def reaction_budgets(ledger: dict, card_id: str) -> list[dict]:
    record = card_record(ledger, card_id) or {}
    values = record.get("reaction_budgets", [])
    return [item for item in values if isinstance(item, dict)] if isinstance(values, list) else []


def coverage_shots(claim: dict) -> list[int]:
    value = claim.get("coverage_shots", [])
    if isinstance(value, int):
        value = [value]
    if not isinstance(value, list):
        return []
    result = []
    for item in value:
        try:
            number = int(item)
        except (TypeError, ValueError):
            continue
        if number > 0 and number not in result:
            result.append(number)
    return result


def plain_name(value: object) -> str:
    return exchange_pair.plain_name(str(value or ""))


def secondary_reaction_map(claim: dict) -> dict[str, str]:
    values = claim.get("authorized_secondary_reactions", [])
    result: dict[str, str] = {}
    if not isinstance(values, list):
        return result
    for item in values:
        if isinstance(item, str):
            result[plain_name(item)] = ""
        elif isinstance(item, dict):
            owner = plain_name(item.get("owner"))
            if owner:
                result[owner] = str(item.get("evidence") or "").strip()
    return result


def justified_reaction_roles(claim: dict) -> dict[str, str]:
    roles: dict[str, str] = {}
    for key, role in (
        ("direct_addressee", "DIRECT_ADDRESSEE"),
        ("dramatic_target", "DRAMATIC_TARGET"),
        ("action_target", "ACTION_TARGET"),
        ("dramatic_counterparty", "DRAMATIC_COUNTERPARTY"),
    ):
        name = plain_name(claim.get(key))
        if name:
            roles[name] = role
    for owner in secondary_reaction_map(claim):
        if owner:
            roles[owner] = "AUTHORIZED_SECONDARY_REACTION"
    return roles


def reaction_owner(claim: dict) -> str:
    return plain_name(claim.get("reaction_owner"))


def audio_owner(claim: dict) -> str:
    return plain_name(claim.get("audio_owner"))


def claims_covering_shot(ledger: dict, card_id: str, shot_no: int) -> list[dict]:
    return [claim for claim in impact_claims(ledger, card_id) if shot_no in coverage_shots(claim)]


def authorized_reaction_shot(
    ledger: dict,
    card_id: str,
    shot_no: int,
    visual_owner: str,
    speaker: str | None = None,
) -> bool:
    owner = plain_name(visual_owner)
    speaker_name = plain_name(speaker)
    for claim in claims_covering_shot(ledger, card_id, shot_no):
        if reaction_owner(claim) != owner:
            continue
        if speaker_name and audio_owner(claim) and audio_owner(claim) != speaker_name:
            continue
        if owner not in justified_reaction_roles(claim):
            continue
        return True
    return False


def validate_shape(ledger: dict) -> list[dict]:
    failures: list[dict] = []
    if str(ledger.get("workflow_version") or "") != "2.20.9":
        failures.append({"code": "REACTION_IMPACT_LEDGER_VERSION_MISMATCH"})
    cards = ledger.get("cards")
    if not isinstance(cards, dict) or not cards:
        failures.append({"code": "REACTION_IMPACT_LEDGER_EMPTY"})
        return failures
    for card_id, record in cards.items():
        if not isinstance(record, dict):
            failures.append({"code": "REACTION_IMPACT_LEDGER_CARD_INVALID", "card": card_id})
            continue
        status = str(record.get("status") or ACTIVE).upper()
        if status not in {ACTIVE, SKIP}:
            failures.append({"code": "REACTION_IMPACT_LEDGER_STATUS_INVALID", "card": card_id})
        if status == SKIP and not str(record.get("skip_reason") or "").strip():
            failures.append({"code": "REACTION_IMPACT_SKIP_REASON_MISSING", "card": card_id})
        physical = record.get("physical_presence")
        if status == ACTIVE and (not isinstance(physical, list) or not physical):
            failures.append({"code": "REACTION_PHYSICAL_PRESENCE_MISSING", "card": card_id})
        for claim in impact_claims(ledger, str(card_id)):
            claim_id = str(claim.get("claim_id") or "")
            if not claim_id:
                failures.append({"code": "REACTION_IMPACT_CLAIM_ID_MISSING", "card": card_id})
            owner = reaction_owner(claim)
            roles = justified_reaction_roles(claim)
            if str(claim.get("reaction_requirement") or "OPTIONAL").upper() == "REQUIRED" and not owner:
                failures.append({"code": "TARGETED_DIALOGUE_REACTION_OWNER_MISSING", "card": card_id, "claim": claim_id})
            if owner and owner not in roles:
                failures.append({
                    "code": "REACTION_OWNER_WITHOUT_DRAMATIC_CAUSE",
                    "card": card_id,
                    "claim": claim_id,
                    "reaction_owner": owner,
                })
            secondary = secondary_reaction_map(claim)
            for secondary_owner, evidence in secondary.items():
                if not evidence:
                    failures.append({
                        "code": "SECONDARY_REACTION_EVIDENCE_MISSING",
                        "card": card_id,
                        "claim": claim_id,
                        "reaction_owner": secondary_owner,
                    })
            if owner and isinstance(physical, list):
                physical_names = {plain_name(item) for item in physical}
                if owner not in physical_names:
                    failures.append({
                        "code": "REACTION_OWNER_NOT_PHYSICAL",
                        "card": card_id,
                        "claim": claim_id,
                        "reaction_owner": owner,
                    })
    return failures

