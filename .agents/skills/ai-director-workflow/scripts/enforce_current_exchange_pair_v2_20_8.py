#!/usr/bin/env python3
"""Enforce V2.20.8 semantic exchange-pair ownership on raw Seedance cards.

This pass may repair camera grammar and remove clean-single foreground leakage.
It never changes a visual owner, reaction performance, dialogue, or blocking.  A
wrong reaction owner is returned upstream instead of being silently renamed.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import current_exchange_pair_v2_20_8 as exchange_pair
import dialogue_action_reaction_v2_20_9 as reaction_impact
import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer
import rebalance_single_relation_coverage_v2_20_5 as balance


NAME = r"[\u4e00-\u9fffA-Za-z0-9_][\u4e00-\u9fffA-Za-z0-9_'’ \-]*?"
TAGGED_NAME = NAME + r"(?:@\[[^\]]+CH\])?"

AXIS_RE = re.compile(
    rf"当前交流轴为(?P<a>{TAGGED_NAME})"
    rf"—(?P<b>{TAGGED_NAME})的视线连线"
)
CAMERA_RE = re.compile(
    r"摄影机固定在该轴同一侧，从"
    rf"(?P<partner>{TAGGED_NAME})"
    r"靠近当前交流轴的一侧虚焦肩背外沿拍向"
    rf"(?P<owner>{TAGGED_NAME})；"
)
CLEAN_RELATION_LEAK_RE = re.compile(
    rf"[，,]?从{TAGGED_NAME}一侧保留少量关系前景；?"
)
OFFSCREEN_OWNER_RE = re.compile(
    rf"(?P<speaker>(?:OV|VO|OS)?{NAME})"
    r"(?:@\[[^\]]+CH\])?画外继续说："
)


def tagged(name: str, handles: dict[str, str]) -> str:
    return f"{name}@[{handles[name]}]" if name in handles else name


def is_clean_single(line: str) -> bool:
    head = re.split(r"[。；]", line, maxsplit=1)[0]
    return bool(
        balance.FOCAL_SINGLE_RE.search(line)
        and not balance.RELATION_SINGLE_RE.search(line)
        and not balance.MULTI_RELATION_RE.search(head)
    )


def is_relationship_single(line: str) -> bool:
    head = re.split(r"[。；]", line, maxsplit=1)[0]
    return bool(balance.RELATION_SINGLE_RE.search(line) and "关系单人" in head)


def audit_line(
    line: str,
    card_id: str,
    shot_no: int,
    ledger: dict,
    handles: dict[str, str],
    reaction_ledger: dict | None = None,
) -> list[dict]:
    failures: list[dict] = []
    pair = exchange_pair.pair_for_shot(ledger, card_id, shot_no)
    owner_token = balance.shot_owner(line, handles)
    owner = exchange_pair.plain_name(owner_token)
    relation = is_relationship_single(line)
    clean = is_clean_single(line)
    offscreen = OFFSCREEN_OWNER_RE.search(line)

    if clean and (
        CLEAN_RELATION_LEAK_RE.search(line)
        or "作为前景关系主人" in line
        or re.search(r"dirty\s*OTS", line, re.I)
    ):
        failures.append({
            "code": "CLEAN_SINGLE_RELATIONSHIP_LEAK",
            "card": card_id,
            "shot": shot_no,
        })

    if relation or offscreen:
        if not pair:
            failures.append({
                "code": "CURRENT_EXCHANGE_PAIR_MISSING",
                "card": card_id,
                "shot": shot_no,
            })
            return failures

    if relation and pair:
        axis = AXIS_RE.search(line)
        if not axis:
            failures.append({
                "code": "RELATION_SINGLE_AXIS_PAIR_UNSPECIFIED",
                "card": card_id,
                "shot": shot_no,
            })
        else:
            actual = {exchange_pair.plain_name(axis.group("a")), exchange_pair.plain_name(axis.group("b"))}
            if actual != set(pair):
                failures.append({
                    "code": "NONPARTICIPANT_RELATIONSHIP_LEAK",
                    "card": card_id,
                    "shot": shot_no,
                    "expected_pair": list(pair),
                    "actual_pair": sorted(actual),
                })
        if owner not in pair:
            failures.append({
                "code": "RELATION_VISUAL_OWNER_OUTSIDE_CURRENT_PAIR",
                "card": card_id,
                "shot": shot_no,
                "visual_owner": owner,
                "expected_pair": list(pair),
            })
        camera = CAMERA_RE.search(line)
        if camera:
            foreground = exchange_pair.plain_name(camera.group("partner"))
            target = exchange_pair.plain_name(camera.group("owner"))
            expected_partner = exchange_pair.partner_for_owner(pair, owner)
            if target != owner or foreground != expected_partner:
                failures.append({
                    "code": "RELATION_FOREGROUND_NOT_CURRENT_PARTNER",
                    "card": card_id,
                    "shot": shot_no,
                    "foreground": foreground,
                    "target": target,
                    "expected_pair": list(pair),
                })

    if offscreen and pair:
        speaker = exchange_pair.plain_name(offscreen.group("speaker"))
        expected_listener = exchange_pair.partner_for_owner(pair, speaker)
        authorized_impact_owner = bool(
            reaction_ledger
            and reaction_impact.authorized_reaction_shot(
                reaction_ledger, card_id, shot_no, owner, speaker
            )
        )
        if expected_listener != owner and not authorized_impact_owner:
            failures.append({
                "code": "NONPARTICIPANT_REACTION_OWNER",
                "card": card_id,
                "shot": shot_no,
                "audio_owner": speaker,
                "visual_owner": owner,
                "expected_listener": expected_listener,
            })

    return failures


def normalize_line(
    line: str,
    card_id: str,
    shot_no: int,
    ledger: dict,
    handles: dict[str, str],
) -> tuple[str, int]:
    changes = 0
    if is_clean_single(line):
        line, count = CLEAN_RELATION_LEAK_RE.subn("，", line)
        changes += count

    if is_relationship_single(line):
        pair = exchange_pair.pair_for_shot(ledger, card_id, shot_no)
        owner = exchange_pair.plain_name(balance.shot_owner(line, handles))
        if pair and owner in pair:
            partner = exchange_pair.partner_for_owner(pair, owner)
            assert partner is not None
            a, b = tagged(pair[0], handles), tagged(pair[1], handles)
            owner_token, partner_token = tagged(owner, handles), tagged(partner, handles)
            line, axis_count = AXIS_RE.subn(
                f"当前交流轴为{a}—{b}的视线连线", line, count=1
            )
            line, camera_count = CAMERA_RE.subn(
                f"摄影机固定在该轴同一侧，从{partner_token}靠近当前交流轴的一侧虚焦肩背外沿拍向{owner_token}；",
                line,
                count=1,
            )
            changes += axis_count + camera_count
    return line, changes


def enforce(
    cards_root: Path,
    ledger_path: Path,
    inventory_path: Path,
    apply: bool,
    reaction_ledger_path: Path | None = None,
) -> dict:
    ledger = exchange_pair.load_ledger(ledger_path)
    reaction_ledger = reaction_impact.load_ledger(reaction_ledger_path)
    registry = finalizer.parse_inventory(inventory_path.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    names = sorted(handles, key=lambda value: (-len(value), value))
    paths = sorted(cards_root.glob("EP*/*.raw.md"), key=balance.card_key)
    changes = 0
    failures: list[dict] = []

    for path in paths:
        card_id = path.name.removesuffix(".raw.md")
        card = path.read_text(encoding="utf-8")
        shots = cards.direct_shot_lines(card)
        mappings = cards.mapping_entries(card)
        expected_pairs = exchange_pair.expected_adjacent_exchange_pairs(mappings, shots, names)
        for index, line in enumerate(shots, start=1):
            normalized, count = normalize_line(line, card_id, index, ledger, handles)
            shots[index - 1] = normalized
            changes += count
        normalized_card = cards.replace_direct_shots(card, shots)
        for index, line in enumerate(shots, start=1):
            failures.extend(audit_line(line, card_id, index, ledger, handles, reaction_ledger))
            expected = expected_pairs[index - 1] if index - 1 < len(expected_pairs) else None
            actual = exchange_pair.pair_for_shot(ledger, card_id, index)
            record = exchange_pair.shot_record(ledger, card_id, index) or {}
            if expected and actual and set(expected) != set(actual) and not record.get("pair_override_reason"):
                failures.append({
                    "code": "CURRENT_EXCHANGE_PAIR_STALE_AFTER_BEAT_CHANGE",
                    "card": card_id,
                    "shot": index,
                    "expected_pair_from_adjacent_turns": list(expected),
                    "ledger_pair": list(actual),
                })
        if apply:
            path.write_text(normalized_card, encoding="utf-8")

    return {
        "workflow_version": "2.20.8",
        "policy": "CURRENT_EXCHANGE_PAIR_IS_ONLY_RELATIONSHIP_COVERAGE_SOURCE",
        "status": "PASS" if not failures else "FAIL",
        "cards": len(paths),
        "camera_grammar_repairs": changes,
        "hard_failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--exchange-ledger", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--reaction-ledger")
    parser.add_argument("--ledger")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    payload = enforce(
        Path(args.cards_root),
        Path(args.exchange_ledger),
        Path(args.inventory),
        args.apply,
        Path(args.reaction_ledger) if args.reaction_ledger else None,
    )
    if args.ledger:
        Path(args.ledger).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 63


if __name__ == "__main__":
    raise SystemExit(main())
