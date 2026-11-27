#!/usr/bin/env python3
"""Audit V2.20.10 clean close-up : relationship single = 2 : 1."""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer
import qa_single_relation_balance_v2_20_5 as legacy_qa
import rebalance_single_relation_coverage_v2_20_5 as legacy
import rebalance_single_relation_coverage_v2_20_10 as policy


def formal_cards(project_root: Path) -> list[Path]:
    return sorted(project_root.glob("episodes/EP*/cards/*.md"), key=legacy.card_key)


def audit(project_root: Path, inventory: Path, ratio_ledger: Path | None) -> dict:
    registry = finalizer.parse_inventory(inventory.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    episodes: dict[str, dict[str, int]] = defaultdict(
        lambda: {"clean": 0, "relation": 0, "total": 0}
    )
    issues: list[dict] = []

    for path in formal_cards(project_root):
        card = path.read_text(encoding="utf-8")
        episode = path.parents[1].name
        presence_card = legacy_qa.CAMERA_RELATION_RE.sub("", card)
        physical = set(legacy.physical_tokens(presence_card, handles))
        for index, line in enumerate(cards.direct_shot_lines(card), start=1):
            if not policy.is_focal_single(line):
                continue
            episodes[episode]["total"] += 1
            relation = bool(legacy.RELATION_SINGLE_RE.search(line))
            episodes[episode]["relation" if relation else "clean"] += 1
            if not relation:
                if policy.PROHIBITED_CLEAN_RE.search(line):
                    issues.append(
                        {"code": "CLEAN_SINGLE_RELATIONSHIP_LEAK", "card": path.stem, "shot": index}
                    )
                continue

            if not re.search(r"固定dirty\s*OTS", line, re.I):
                issues.append(
                    {"code": "RELATION_SINGLE_CAMERA_GRAMMAR_MISSING", "card": path.stem, "shot": index}
                )
            if line.count("作为前景关系主人") != 1:
                issues.append(
                    {"code": "RELATION_SINGLE_FOREGROUND_OWNER_COUNT", "card": path.stem, "shot": index}
                )
            relation_match = legacy_qa.CAMERA_RELATION_RE.search(line)
            owner = legacy.shot_owner(line, handles)
            if not relation_match:
                issues.append(
                    {"code": "RELATION_SINGLE_PAIR_UNSPECIFIED", "card": path.stem, "shot": index}
                )
                continue
            partner = relation_match.group("partner")
            target = relation_match.group("owner")
            if partner == target or (owner and target != owner):
                issues.append(
                    {"code": "RELATION_SINGLE_PAIR_OWNER_DRIFT", "card": path.stem, "shot": index}
                )
            if partner not in physical:
                issues.append(
                    {
                        "code": "RELATION_SINGLE_NONPHYSICAL_PARTNER",
                        "card": path.stem,
                        "shot": index,
                        "partner": partner,
                    }
                )

    totals = {episode: item["total"] for episode, item in episodes.items()}
    computed_targets, global_target = policy.episode_targets(totals)
    ledger = {}
    if ratio_ledger and ratio_ledger.exists():
        ledger = json.loads(ratio_ledger.read_text(encoding="utf-8"))
    ledger_episodes = ledger.get("episodes", {}) if isinstance(ledger, dict) else {}

    for episode, item in sorted(episodes.items()):
        expected = int(
            ledger_episodes.get(episode, {}).get(
                "target_relation_single_shots", computed_targets[episode]
            )
        )
        item["target_clean"] = item["total"] - expected
        item["target_relation"] = expected
        item["ratio_error"] = abs(item["clean"] - 2 * item["relation"])
        if item["relation"] != expected:
            issues.append(
                {
                    "code": "SINGLE_RELATION_2_TO_1_EPISODE_TARGET_MISMATCH",
                    "episode": episode,
                    **item,
                }
            )

    clean = sum(item["clean"] for item in episodes.values())
    relation = sum(item["relation"] for item in episodes.values())
    if relation != global_target or clean + relation != sum(totals.values()):
        issues.append(
            {
                "code": "SINGLE_RELATION_2_TO_1_GLOBAL_MISMATCH",
                "clean": clean,
                "relation": relation,
                "target_relation": global_target,
            }
        )

    return {
        "workflow_version": "2.20.10",
        "status": "PASS" if not issues else "FAIL",
        "formal_cards": len(formal_cards(project_root)),
        "rounding_policy": "GLOBAL_NEAREST_ONE_THIRD_THEN_EPISODE_LARGEST_REMAINDER",
        "clean_single_shots": clean,
        "relation_single_shots": relation,
        "total_focal_single_shots": clean + relation,
        "clean_ratio": round(clean / max(1, clean + relation), 6),
        "relation_ratio": round(relation / max(1, clean + relation), 6),
        "episodes": dict(sorted(episodes.items())),
        "hard_failures": issues,
    }


def markdown(payload: dict) -> str:
    lines = [
        "# V2.20.10 单人近景/关系位 2:1 审核",
        "",
        f"- 状态：{payload['status']}",
        f"- 正式卡：{payload['formal_cards']}",
        f"- 净单人近景：{payload['clean_single_shots']}",
        f"- 当前交流对子关系位：{payload['relation_single_shots']}",
        f"- 总主拍单人镜：{payload['total_focal_single_shots']}",
        f"- 实际比例：{payload['clean_ratio']:.2%} / {payload['relation_ratio']:.2%}",
        "",
        "| 集数 | 净单人近景 | 关系位 | 目标净单人 | 目标关系位 |",
        "|---|---:|---:|---:|---:|",
    ]
    for episode, item in payload["episodes"].items():
        lines.append(
            f"| {episode} | {item['clean']} | {item['relation']} | "
            f"{item['target_clean']} | {item['target_relation']} |"
        )
    lines.extend(["", f"HARD FAIL：{len(payload['hard_failures'])}"])
    for issue in payload["hard_failures"]:
        lines.append(f"- `{issue['code']}` {json.dumps(issue, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--ratio-ledger")
    parser.add_argument("--json")
    parser.add_argument("--markdown")
    args = parser.parse_args()
    payload = audit(
        Path(args.project_root),
        Path(args.inventory),
        Path(args.ratio_ledger) if args.ratio_ledger else None,
    )
    if args.json:
        Path(args.json).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    if args.markdown:
        Path(args.markdown).write_text(markdown(payload), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 68


if __name__ == "__main__":
    raise SystemExit(main())
