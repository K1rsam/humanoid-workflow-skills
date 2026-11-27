#!/usr/bin/env python3
"""Audit the current V2.21.1 clean close-up : relationship single = 4 : 1.

The filename is retained for compatibility with existing launchers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer
import qa_single_relation_balance_v2_20_5 as legacy_qa
import rebalance_single_relation_coverage_v2_20_5 as legacy
import rebalance_single_relation_coverage_v2_20_10 as shared
import rebalance_single_relation_coverage_v2_20_11 as policy


FOREGROUND_PARTNER_RE = re.compile(
    rf"(?P<partner>{legacy.TAGGED_NAME})[^，。；\n]{{0,16}}(?:虚焦)?(?:肩外|肩背|前景肩|肩后|后脑|上臂)",
    re.I,
)
RELATION_CAMERA_RE = re.compile(r"dirty\s*OTS|过肩", re.I)
SAME_SIDE_AXIS_RE = re.compile(r"(?:交流|视线|人物)?轴(?:线)?[^，。；\n]{0,20}(?:同侧|不越轴)|同侧机位", re.I)


def token_from_tag(match: re.Match) -> str:
    handle_match = legacy.TAG_RE.search(match.group("partner"))
    return legacy.token_from_handle(handle_match.group("handle")) if handle_match else ""


def compact_relation_pair(line: str, handles: dict[str, str]) -> tuple[str | None, list[str], bool]:
    owner = legacy.shot_owner(line, handles)
    partners = []
    for match in FOREGROUND_PARTNER_RE.finditer(line):
        token = token_from_tag(match)
        if token and token not in partners:
            partners.append(token)
    grammar_ok = bool(RELATION_CAMERA_RE.search(line) and SAME_SIDE_AXIS_RE.search(line))
    return owner, partners, grammar_ok


def formal_cards(project_root: Path) -> list[Path]:
    return sorted(project_root.glob("episodes/EP*/cards/*.md"), key=legacy.card_key)


def audit(project_root: Path, inventory: Path, ratio_ledger: Path | None) -> dict:
    registry = finalizer.parse_inventory(inventory.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    episodes: dict[str, dict[str, int]] = defaultdict(
        lambda: {"clean": 0, "relation": 0, "total": 0}
    )
    issues: list[dict] = []
    paths = formal_cards(project_root)

    for path in paths:
        card = path.read_text(encoding="utf-8")
        episode = path.parents[1].name
        presence_card = legacy_qa.CAMERA_RELATION_RE.sub("", card)
        presence_card = FOREGROUND_PARTNER_RE.sub("", presence_card)
        physical = set(legacy.physical_tokens(presence_card, handles))
        for index, line in enumerate(cards.direct_shot_lines(card), start=1):
            if not shared.is_focal_single(line):
                continue
            episodes[episode]["total"] += 1
            relation = bool(legacy.RELATION_SINGLE_RE.search(line))
            episodes[episode]["relation" if relation else "clean"] += 1
            if not relation:
                if shared.PROHIBITED_CLEAN_RE.search(line):
                    issues.append(
                        {
                            "code": "CLEAN_SINGLE_RELATIONSHIP_LEAK",
                            "card": path.stem,
                            "shot": index,
                        }
                    )
                continue

            owner, compact_partners, grammar_ok = compact_relation_pair(line, handles)
            if not grammar_ok:
                issues.append(
                    {
                        "code": "RELATION_SINGLE_CAMERA_GRAMMAR_MISSING",
                        "card": path.stem,
                        "shot": index,
                    }
                )
            if len(compact_partners) != 1:
                issues.append(
                    {
                        "code": "RELATION_SINGLE_FOREGROUND_OWNER_COUNT",
                        "card": path.stem,
                        "shot": index,
                    }
                )
            relation_match = legacy_qa.CAMERA_RELATION_RE.search(line)
            if compact_partners:
                partner = compact_partners[0]
                target = owner
            elif relation_match:
                partner = relation_match.group("partner")
                target = relation_match.group("owner")
            else:
                issues.append(
                    {
                        "code": "RELATION_SINGLE_PAIR_UNSPECIFIED",
                        "card": path.stem,
                        "shot": index,
                    }
                )
                continue
            if not owner or not target or partner == target or target != owner:
                issues.append(
                    {
                        "code": "RELATION_SINGLE_PAIR_OWNER_DRIFT",
                        "card": path.stem,
                        "shot": index,
                    }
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
        item["ratio_error"] = abs(item["clean"] - 4 * item["relation"])
        if item["relation"] != expected:
            issues.append(
                {
                    "code": "SINGLE_RELATION_4_TO_1_EPISODE_TARGET_MISMATCH",
                    "episode": episode,
                    **item,
                }
            )

    clean = sum(item["clean"] for item in episodes.values())
    relation = sum(item["relation"] for item in episodes.values())
    if relation != global_target or clean + relation != sum(totals.values()):
        issues.append(
            {
                "code": "SINGLE_RELATION_4_TO_1_GLOBAL_MISMATCH",
                "clean": clean,
                "relation": relation,
                "target_relation": global_target,
            }
        )

    return {
        "workflow_version": "2.21.1",
        "status": "PASS" if not issues else "FAIL",
        "formal_cards": len(paths),
        "rounding_policy": "GLOBAL_NEAREST_ONE_FIFTH_THEN_EPISODE_LARGEST_REMAINDER",
        "clean_single_shots": clean,
        "relation_single_shots": relation,
        "total_focal_single_shots": clean + relation,
        "clean_ratio": round(clean / max(1, clean + relation), 6),
        "relation_ratio": round(relation / max(1, clean + relation), 6),
        "episodes": dict(sorted(episodes.items())),
        "formal_artifacts": [
            {"path": path.relative_to(project_root).as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in paths
        ],
        "hard_failures": issues,
    }


def markdown(payload: dict) -> str:
    lines = [
        "# V2.21.1 单人近景/关系位 4:1 审核",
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
