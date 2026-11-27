#!/usr/bin/env python3
"""QA speaker-first coverage, justified reaction cuts, and large-scale reduction."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import current_exchange_pair_v2_20_8 as exchange
import enforce_long_dialogue_reaction_cut as cards
import enforce_speaker_first_large_scale_v2_20_11 as policy
import finalize_seedance_prompt as finalizer
import rebalance_single_relation_coverage_v2_20_5 as balance


REACTION_RE = re.compile(r"单人反应|不说话、嘴唇保持静止")
OFFSCREEN_RE = re.compile(r"画外继续说：|(?:OV|VO|OS)[^：]{0,30}继续说：")


def protected_reaction_shots(long_ledger: dict, impact_ledger: dict) -> tuple[set[tuple[str, int]], set[tuple[str, int]]]:
    long_required = {
        (item["card_id"], int(item["shot_no"]))
        for entry in long_ledger.get("entries", [])
        for item in entry.get("coverage_shots", [])
        if item.get("reaction_cut")
    }
    impact_required = {
        (card_id, int(shot_no))
        for card_id, card in impact_ledger.get("cards", {}).items()
        for claim in card.get("impact_claims", [])
        if claim.get("reaction_requirement") == "REQUIRED"
        for shot_no in claim.get("coverage_shots", [])
    }
    return long_required, impact_required


def direct_contains_dialogue(line: str, speaker: str, body: str, handles: dict[str, str]) -> bool:
    if OFFSCREEN_RE.search(line):
        return True
    plain_line = exchange.TAG_RE.sub("", line)
    compact_line = re.sub(r"\s+", "", plain_line)
    compact_body = re.sub(r"\s+", "", body)
    if not compact_body:
        return False
    candidates = [compact_body]
    candidates.extend(
        part for part in re.split(r"[。！？!?；;]", compact_body) if len(part) >= 2
    )
    matched = next((part for part in candidates if part and part in compact_line), "")
    if not matched:
        return False
    body_pos = compact_line.find(matched)
    prefix = compact_line[:body_pos]
    if "：" not in prefix and ":" not in prefix:
        return False
    token = f"{speaker}@[{handles[speaker]}]" if speaker in handles else speaker
    return token in line or speaker in plain_line


def speaker_visible(line: str, speaker: str, handles: dict[str, str]) -> bool:
    owner = exchange.plain_name(balance.shot_owner(line, handles))
    if owner == speaker:
        return True
    token = f"{speaker}@[{handles[speaker]}]" if speaker in handles else speaker
    if f"以{token}为当前发言视觉中心" in line:
        return True
    if re.search(
        rf"以[^。；]{{0,120}}{re.escape(token)}[^。；]{{0,120}}(?:清晰发言主体|发言视觉中心)",
        line,
    ):
        return True
    if re.search(
        rf"(?:清晰发言主体|发言视觉中心)[^。；]{{0,120}}{re.escape(token)}",
        line,
    ):
        return True
    return False


def audit(
    project_root: Path,
    inventory: Path,
    long_ledger_path: Path,
    impact_ledger_path: Path,
    scale_ledger_path: Path,
) -> dict:
    registry = finalizer.parse_inventory(inventory.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    names = sorted(handles, key=lambda value: (-len(value), value))
    long_ledger = json.loads(long_ledger_path.read_text(encoding="utf-8"))
    impact_ledger = json.loads(impact_ledger_path.read_text(encoding="utf-8"))
    scale_ledger = json.loads(scale_ledger_path.read_text(encoding="utf-8"))
    long_required, impact_required = protected_reaction_shots(long_ledger, impact_ledger)
    justified = long_required | impact_required
    failures: list[dict] = []
    dialogue_shots = 0
    eligible_dialogue_turns = 0
    speaker_visible_shots = 0
    reaction_shots = 0
    in_speech_reactions = 0
    postline_reactions = 0
    large_shots = 0

    paths = sorted(project_root.glob("episodes/EP*/cards/*.md"), key=balance.card_key)
    for path in paths:
        card_id = path.stem
        card = path.read_text(encoding="utf-8")
        mappings = cards.mapping_entries(card)
        shots = cards.direct_shot_lines(card)
        for index, line in enumerate(shots, start=1):
            mapping = mappings[index - 1] if index - 1 < len(mappings) else ""
            turns = [turn for turn in policy.dialogue_turns(mapping, names) if not turn["voice"]]
            head = re.split(r"[。；]", line, maxsplit=1)[0]
            large_shots += int(bool(policy.LARGE_RE.search(head)))
            reaction = bool(REACTION_RE.search(line))
            reaction_shots += int(reaction)
            offscreen = bool(OFFSCREEN_RE.search(line))
            if reaction and offscreen:
                in_speech_reactions += 1
                if (card_id, index) not in justified:
                    failures.append(
                        {
                            "code": "UNJUSTIFIED_LISTENER_CUT_DURING_DIALOGUE",
                            "card": card_id,
                            "shot": index,
                        }
                    )
            elif reaction:
                postline_reactions += 1

            for turn in turns:
                speaker = turn["speaker"]
                spoken_body = turn["body"]
                has_direct_dialogue = direct_contains_dialogue(
                    line, speaker, spoken_body, handles
                )
                if not has_direct_dialogue:
                    continue
                dialogue_shots += 1
                if offscreen and (card_id, index) in justified:
                    continue
                eligible_dialogue_turns += 1
                if speaker_visible(line, speaker, handles):
                    speaker_visible_shots += 1
                else:
                    failures.append(
                        {
                            "code": "SPEAKER_VISUAL_COVERAGE_MISSING",
                            "card": card_id,
                            "shot": index,
                            "speaker": speaker,
                        }
                    )

    if reaction_shots == 0:
        failures.append({"code": "REACTION_COVERAGE_ELIMINATED"})
    expected_large = int(scale_ledger.get("final_large_scale_shots", -1))
    baseline_large = int(scale_ledger.get("baseline_large_scale_shots", -1))
    if large_shots != expected_large:
        failures.append(
            {
                "code": "LARGE_SCALE_LEDGER_MISMATCH",
                "actual": large_shots,
                "ledger": expected_large,
            }
        )
    # A zero baseline already means there are no nonessential large-scale
    # shots left to reduce.  Equality is a failure only when a reducible
    # baseline actually existed.
    if baseline_large > 0 and large_shots >= baseline_large:
        failures.append(
            {
                "code": "NONESSENTIAL_LARGE_SCALE_NOT_REDUCED",
                "baseline": baseline_large,
                "actual": large_shots,
            }
        )

    return {
        "workflow_version": "2.20.11",
        "status": "PASS" if not failures else "FAIL",
        "formal_cards": len(paths),
        "dialogue_shots": dialogue_shots,
        "speaker_visible_eligible_dialogue_turns": eligible_dialogue_turns,
        "long_or_impact_listener_cuts_during_dialogue": in_speech_reactions,
        "speaker_visible_eligible_dialogue_shots": speaker_visible_shots,
        "speaker_visible_eligible_rate": round(
            speaker_visible_shots / max(1, eligible_dialogue_turns), 6
        ),
        "reaction_shots": reaction_shots,
        "postline_reaction_shots": postline_reactions,
        "baseline_large_scale_shots": baseline_large,
        "final_large_scale_shots": large_shots,
        "hard_failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--long-ledger", required=True)
    parser.add_argument("--impact-ledger", required=True)
    parser.add_argument("--scale-ledger", required=True)
    parser.add_argument("--json")
    args = parser.parse_args()
    payload = audit(
        Path(args.project_root),
        Path(args.inventory),
        Path(args.long_ledger),
        Path(args.impact_ledger),
        Path(args.scale_ledger),
    )
    if args.json:
        Path(args.json).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 71


if __name__ == "__main__":
    raise SystemExit(main())
