#!/usr/bin/env python3
"""Shared V2.20.8 current-exchange-pair ledger helpers.

The ledger is semantic coverage state, not canonical blocking.  A character can
remain physically present without belonging to the active exchange pair.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


TAG_RE = re.compile(r"@\[[^\]]+CH\]")
VOICE_RE = re.compile(r"^(?:OV|VO|OS)|(?:OV|VO|OS)$")
OFFSCREEN_RE = re.compile(
    r"(?P<speaker>(?:OV|VO|OS)?[\u4e00-\u9fffA-Za-z0-9_][\u4e00-\u9fffA-Za-z0-9_'’ \-]*?)"
    r"(?:@\[[^\]]+CH\])?画外继续说："
)


def plain_name(value: str | None) -> str:
    text = TAG_RE.sub("", str(value or "")).strip()
    return VOICE_RE.sub("", text).strip()


def load_ledger(path: Path | None) -> dict:
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("CURRENT_EXCHANGE_PAIR_LEDGER_INVALID")
    return payload


def _card_table(ledger: dict) -> dict:
    table = ledger.get("cards")
    if isinstance(table, dict):
        return table
    segments = ledger.get("segments")
    if isinstance(segments, dict):
        return segments
    if isinstance(segments, list):
        result = {}
        for item in segments:
            if not isinstance(item, dict):
                continue
            card_id = str(item.get("card_id") or item.get("display_segment_id") or "")
            if card_id:
                result[card_id] = item
        return result
    return {}


def shot_record(ledger: dict, card_id: str, shot_no: int) -> dict | None:
    card = _card_table(ledger).get(str(card_id))
    if not isinstance(card, dict):
        return None
    shots = card.get("shots", card.get("shot_pairs", {}))
    if isinstance(shots, list):
        for item in shots:
            if isinstance(item, dict) and int(item.get("shot_no", -1)) == int(shot_no):
                return item
        return None
    if isinstance(shots, dict):
        item = shots.get(str(shot_no), shots.get(shot_no))
        return item if isinstance(item, dict) else None
    return None


def pair_for_shot(ledger: dict, card_id: str, shot_no: int) -> tuple[str, str] | None:
    record = shot_record(ledger, card_id, shot_no)
    if not record:
        return None
    pair = record.get("current_exchange_pair", record.get("pair"))
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        return None
    left, right = (plain_name(pair[0]), plain_name(pair[1]))
    if not left or not right or left == right:
        return None
    return left, right


def partner_for_owner(pair: tuple[str, str], owner: str) -> str | None:
    owner = plain_name(owner)
    if owner == pair[0]:
        return pair[1]
    if owner == pair[1]:
        return pair[0]
    return None


def require_pair(ledger: dict, card_id: str, shot_no: int) -> tuple[str, str]:
    pair = pair_for_shot(ledger, card_id, shot_no)
    if not pair:
        raise RuntimeError(f"CURRENT_EXCHANGE_PAIR_MISSING:{card_id}:镜头{shot_no}")
    return pair


def dialogue_speaker(
    mapping_text: str,
    direct_line: str,
    names: list[str],
    previous_speaker: str | None = None,
    previous_mapping: str = "",
) -> str | None:
    offscreen = OFFSCREEN_RE.search(direct_line)
    if offscreen:
        return plain_name(offscreen.group("speaker"))

    plain = TAG_RE.sub("", mapping_text)
    colon_positions = [value for value in (plain.find("："), plain.find(":")) if value >= 0]
    if colon_positions:
        prefix = plain[:min(colon_positions)]
        positioned = []
        for name in names:
            for match in re.finditer(re.escape(name), prefix):
                positioned.append((match.start(), -len(name), name))
        if positioned:
            return sorted(positioned)[-1][2]

    if previous_speaker and previous_mapping.rstrip().endswith(("，", ",", "；", ";", "：", ":", "—")):
        return previous_speaker
    return None


def expected_adjacent_exchange_pairs(
    mappings: list[str], direct_lines: list[str], names: list[str]
) -> list[tuple[str, str] | None]:
    speakers: list[str | None] = []
    previous_speaker: str | None = None
    previous_mapping = ""
    for index, mapping in enumerate(mappings):
        direct = direct_lines[index] if index < len(direct_lines) else ""
        speaker = dialogue_speaker(mapping, direct, names, previous_speaker, previous_mapping)
        speakers.append(speaker)
        if speaker:
            previous_speaker = speaker
        previous_mapping = mapping

    result: list[tuple[str, str] | None] = []
    for index, speaker in enumerate(speakers):
        if not speaker:
            result.append(None)
            continue
        partner = next(
            (candidate for candidate in reversed(speakers[:index]) if candidate and candidate != speaker),
            None,
        )
        if not partner:
            partner = next(
                (candidate for candidate in speakers[index + 1:] if candidate and candidate != speaker),
                None,
            )
        result.append((speaker, partner) if partner else None)
    return result
