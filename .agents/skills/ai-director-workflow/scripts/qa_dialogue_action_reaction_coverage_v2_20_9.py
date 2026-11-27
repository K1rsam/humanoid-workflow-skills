#!/usr/bin/env python3
"""Finalized-project QA for V2.20.9 dialogue/action reaction coverage."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import dialogue_action_reaction_v2_20_9 as reaction
import enforce_dialogue_action_reaction_coverage_v2_20_9 as policy
import finalize_seedance_prompt as finalizer


def card_key(path: Path) -> tuple:
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.stem))


def audit(project_root: Path, ledger_path: Path, inventory_path: Path) -> dict:
    ledger = reaction.load_ledger(ledger_path)
    failures = reaction.validate_shape(ledger)
    handles = policy.handles_from_inventory(inventory_path)
    paths = sorted(project_root.glob("episodes/EP*/cards/*.md"), key=card_key)
    active_cards = 0
    impact_claim_count = 0
    action_event_count = 0
    preline_chain_count = 0
    command_count = 0

    for path in paths:
        card_id = path.stem
        if reaction.card_status(ledger, card_id) == reaction.ACTIVE:
            active_cards += 1
        impact_claim_count += len(reaction.impact_claims(ledger, card_id))
        action_event_count += len(reaction.action_events(ledger, card_id))
        preline_chain_count += len(reaction.preline_chains(ledger, card_id))
        command_count += len(reaction.command_lines(ledger, card_id))
        failures.extend(policy.audit_card(card_id, path.read_text(encoding="utf-8"), ledger, handles))

    formal_ids = {path.stem for path in paths}
    ledger_ids = set((ledger.get("cards") or {}).keys()) if isinstance(ledger.get("cards"), dict) else set()
    for missing in sorted(ledger_ids - formal_ids):
        failures.append({"code": "REACTION_LEDGER_ORPHAN_CARD", "card": missing})

    return {
        "workflow_version": "2.20.9",
        "status": "PASS" if not failures else "FAIL",
        "formal_cards": len(paths),
        "active_cards": active_cards,
        "impact_claims": impact_claim_count,
        "preline_action_chains": preline_chain_count,
        "action_events": action_event_count,
        "boundary_commands": command_count,
        "hard_failures": failures,
    }


def markdown(payload: dict) -> str:
    lines = [
        "# V2.20.9 台词冲击与动作反应覆盖审核",
        "",
        f"- 状态：{payload['status']}",
        f"- 正式卡：{payload['formal_cards']}",
        f"- ACTIVE卡：{payload['active_cards']}",
        f"- 台词冲击声明：{payload['impact_claims']}",
        f"- 台词前动作链：{payload['preline_action_chains']}",
        f"- 直接动作事件：{payload['action_events']}",
        f"- 边界命令：{payload['boundary_commands']}",
        f"- HARD FAIL：{len(payload['hard_failures'])}",
        "",
    ]
    lines.extend(f"- `{item['code']}` {json.dumps(item, ensure_ascii=False)}" for item in payload["hard_failures"])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("--reaction-ledger", required=True)
    parser.add_argument("--inventory")
    parser.add_argument("--json")
    parser.add_argument("--markdown")
    args = parser.parse_args()
    root = Path(args.project_root)
    inventory = Path(args.inventory) if args.inventory else root / "state" / "asset_inventory.txt"
    payload = audit(root, Path(args.reaction_ledger), inventory)
    if args.json:
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        Path(args.markdown).write_text(markdown(payload), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 66


if __name__ == "__main__":
    raise SystemExit(main())

