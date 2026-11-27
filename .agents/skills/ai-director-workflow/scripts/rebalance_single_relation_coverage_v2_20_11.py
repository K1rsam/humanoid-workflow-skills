#!/usr/bin/env python3
"""Rebalance focal singles to clean close-up : relationship single = 4 : 1."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import enforce_long_dialogue_reaction_cut as cards
import rebalance_single_relation_coverage_v2_20_10 as previous
import rebalance_single_relation_coverage_v2_20_5 as legacy


def round_fifth(total: int) -> int:
    """Nearest integer to total / 5; fifths never produce an exact .5 tie."""
    return (total + 2) // 5


def episode_targets(totals: dict[str, int]) -> tuple[dict[str, int], int]:
    global_total = sum(totals.values())
    global_target = round_fifth(global_total)
    targets = {episode: total // 5 for episode, total in totals.items()}
    extras = global_target - sum(targets.values())
    ranked = sorted(totals, key=lambda episode: (-(totals[episode] % 5), episode))
    for episode in ranked[:extras]:
        targets[episode] += 1
    return targets, global_target


def rebalance(cards_root: Path, inventory: Path, apply: bool) -> dict:
    paths, episodes, _handles = previous.collect(cards_root, inventory)
    totals = {episode: len(items) for episode, items in episodes.items()}
    targets, global_relation_target = episode_targets(totals)
    retained: set[tuple[Path, int]] = set()
    episode_stats: dict[str, dict] = {}
    failures: list[dict] = []

    for episode, items in sorted(episodes.items()):
        existing_relation = sum(item["relation"] for item in items)
        try:
            keep = previous.choose_retained_relations(items, targets[episode])
        except RuntimeError as exc:
            failures.append(
                {
                    "code": "RELATION_SINGLE_PRESERVATION_SHORTFALL",
                    "episode": episode,
                    "detail": str(exc),
                }
            )
            continue
        retained.update(keep)
        episode_stats[episode] = {
            "focal_single_shots": len(items),
            "existing_clean_single_shots": len(items) - existing_relation,
            "existing_relation_single_shots": existing_relation,
            "target_clean_single_shots": len(items) - targets[episode],
            "target_relation_single_shots": targets[episode],
            "converted_relation_to_clean": existing_relation - targets[episode],
            "target_ratio_clean_to_relation": "4:1 nearest feasible integer",
        }
    if failures:
        return {
            "workflow_version": "2.20.11",
            "policy": "CLEAN_CLOSEUP_TO_CURRENT_PAIR_RELATION_SINGLE_4_TO_1",
            "status": "FAIL",
            "hard_failures": failures,
        }

    converted_records: list[dict] = []
    for path in paths:
        card = path.read_text(encoding="utf-8")
        shot_lines = cards.direct_shot_lines(card)
        for item in episodes.get(path.parent.name, []):
            if item["path"] != path or not item["relation"]:
                continue
            if (path, item["index"]) in retained:
                continue
            shot_lines[item["index"]] = previous.clean_line(
                shot_lines[item["index"]], item["owner"]
            )
            converted_records.append(
                {
                    "episode": path.parent.name,
                    "card": item["card"],
                    "shot": item["shot"],
                    "visual_owner": item["owner"],
                    "change": "RELATION_SINGLE_TO_CLEAN_CLOSEUP",
                }
            )
        if apply:
            path.write_text(cards.replace_direct_shots(card, shot_lines), encoding="utf-8")

    clean = sum(total - targets[episode] for episode, total in totals.items())
    relation = sum(targets.values())
    if relation != global_relation_target or clean + relation != sum(totals.values()):
        failures.append(
            {
                "code": "SINGLE_RELATION_4_TO_1_GLOBAL_MISMATCH",
                "clean": clean,
                "relation": relation,
                "target_relation": global_relation_target,
            }
        )
    return {
        "workflow_version": "2.20.11",
        "policy": "CLEAN_CLOSEUP_TO_CURRENT_PAIR_RELATION_SINGLE_4_TO_1",
        "status": "PASS" if not failures else "FAIL",
        "rounding_policy": "GLOBAL_NEAREST_ONE_FIFTH_THEN_EPISODE_LARGEST_REMAINDER",
        "clean_single_shots": clean,
        "relation_single_shots": relation,
        "total_focal_single_shots": clean + relation,
        "clean_ratio": round(clean / max(1, clean + relation), 6),
        "relation_ratio": round(relation / max(1, clean + relation), 6),
        "converted_relation_to_clean": len(converted_records),
        "retained_relationship_singles": relation,
        "episodes": episode_stats,
        "converted_shots": converted_records,
        "hard_failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--ledger")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    payload = rebalance(Path(args.cards_root), Path(args.inventory), args.apply)
    if args.ledger:
        Path(args.ledger).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 69


if __name__ == "__main__":
    raise SystemExit(main())
