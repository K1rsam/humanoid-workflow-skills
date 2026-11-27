#!/usr/bin/env python3
"""Audit semantic exchange-pair ownership in finalized V2.20.8 cards."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import current_exchange_pair_v2_20_8 as exchange_pair
import dialogue_action_reaction_v2_20_9 as reaction_impact
import enforce_current_exchange_pair_v2_20_8 as policy
import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer


def card_key(path: Path) -> tuple:
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.stem))


def audit(
    project_root: Path,
    ledger_path: Path,
    inventory_path: Path,
    reaction_ledger_path: Path | None = None,
) -> dict:
    ledger = exchange_pair.load_ledger(ledger_path)
    reaction_ledger = reaction_impact.load_ledger(reaction_ledger_path)
    registry = finalizer.parse_inventory(inventory_path.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    names = sorted(handles, key=lambda value: (-len(value), value))
    paths = sorted(project_root.glob("episodes/EP*/cards/*.md"), key=card_key)
    failures: list[dict] = []
    relation_shots = 0
    offscreen_reaction_shots = 0

    for path in paths:
        card = path.read_text(encoding="utf-8")
        shot_lines = cards.direct_shot_lines(card)
        mappings = cards.mapping_entries(card)
        expected_pairs = exchange_pair.expected_adjacent_exchange_pairs(mappings, shot_lines, names)
        for index, line in enumerate(shot_lines, start=1):
            relation_shots += int(policy.is_relationship_single(line))
            offscreen_reaction_shots += int(bool(policy.OFFSCREEN_OWNER_RE.search(line)))
            failures.extend(
                policy.audit_line(
                    line, path.stem, index, ledger, handles, reaction_ledger
                )
            )
            expected = expected_pairs[index - 1] if index - 1 < len(expected_pairs) else None
            actual = exchange_pair.pair_for_shot(ledger, path.stem, index)
            record = exchange_pair.shot_record(ledger, path.stem, index) or {}
            if expected and actual and set(expected) != set(actual) and not record.get("pair_override_reason"):
                failures.append({
                    "code": "CURRENT_EXCHANGE_PAIR_STALE_AFTER_BEAT_CHANGE",
                    "card": path.stem,
                    "shot": index,
                    "expected_pair_from_adjacent_turns": list(expected),
                    "ledger_pair": list(actual),
                })

    return {
        "workflow_version": "2.20.8",
        "status": "PASS" if not failures else "FAIL",
        "formal_cards": len(paths),
        "relationship_single_shots": relation_shots,
        "offscreen_reaction_shots": offscreen_reaction_shots,
        "hard_failures": failures,
    }


def markdown(payload: dict) -> str:
    lines = [
        "# V2.20.8 当前交流对子审核",
        "",
        f"- 状态：{payload['status']}",
        f"- 正式卡：{payload['formal_cards']}",
        f"- 关系位单人镜：{payload['relationship_single_shots']}",
        f"- 画外续说反应镜：{payload['offscreen_reaction_shots']}",
        f"- HARD FAIL：{len(payload['hard_failures'])}",
        "",
    ]
    for issue in payload["hard_failures"]:
        lines.append(f"- `{issue['code']}` {json.dumps(issue, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("--exchange-ledger", required=True)
    parser.add_argument("--inventory")
    parser.add_argument("--reaction-ledger")
    parser.add_argument("--json")
    parser.add_argument("--markdown")
    args = parser.parse_args()
    root = Path(args.project_root)
    inventory = Path(args.inventory) if args.inventory else root / "state" / "asset_inventory.txt"
    payload = audit(
        root,
        Path(args.exchange_ledger),
        inventory,
        Path(args.reaction_ledger) if args.reaction_ledger else None,
    )
    if args.json:
        Path(args.json).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    if args.markdown:
        Path(args.markdown).write_text(markdown(payload), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 64


if __name__ == "__main__":
    raise SystemExit(main())
