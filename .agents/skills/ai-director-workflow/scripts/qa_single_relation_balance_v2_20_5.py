#!/usr/bin/env python3
"""QA the V2.20.5 clean-single / relationship-single coverage balance."""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer
import rebalance_single_relation_coverage_v2_20_5 as balance


CAMERA_RELATION_RE = re.compile(
    rf"从(?P<partner>{balance.TAGGED_NAME})"
    rf"[^\u3002\uff1b\n]{{0,120}}拍向(?P<owner>{balance.TAGGED_NAME})"
)


def formal_cards(project_root: Path) -> list[Path]:
    return sorted(project_root.glob("episodes/EP*/cards/*.md"), key=balance.card_key)


def audit(project_root: Path, inventory: Path) -> dict:
    registry = finalizer.parse_inventory(inventory.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    episodes: dict[str, dict[str, int]] = defaultdict(lambda: {"clean": 0, "relation": 0, "total": 0})
    issues: list[dict] = []

    for path in formal_cards(project_root):
        card = path.read_text(encoding="utf-8")
        episode = path.parents[1].name
        # Do not let the newly inserted relationship-camera clause prove its
        # own foreground person's presence.  Presence must be corroborated by
        # the station lock, on-camera dialogue, or a separate visible action.
        presence_evidence_card = CAMERA_RELATION_RE.sub("", card)
        physical = set(balance.physical_tokens(presence_evidence_card, handles))
        for index, line in enumerate(cards.direct_shot_lines(card), start=1):
            if not balance.FOCAL_SINGLE_RE.search(line):
                continue
            head = re.split(r"[。；]", line, maxsplit=1)[0]
            if balance.MULTI_RELATION_RE.search(head):
                continue
            episodes[episode]["total"] += 1
            is_relation = bool(balance.RELATION_SINGLE_RE.search(line))
            episodes[episode]["relation" if is_relation else "clean"] += 1

            if not is_relation:
                if re.search(r"dirty\s*OTS|作为前景关系主人", line, re.I):
                    issues.append({"code": "CLEAN_SINGLE_RELATION_CONTAMINATION", "card": path.stem, "shot": index})
                continue

            if not re.search(r"固定dirty\s*OTS", line, re.I):
                issues.append({"code": "RELATION_SINGLE_CAMERA_GRAMMAR_MISSING", "card": path.stem, "shot": index})
            if re.search(r"clean\s*single|不带任何人物前景肩", line, re.I):
                issues.append({"code": "RELATION_SINGLE_CLEAN_CONTRADICTION", "card": path.stem, "shot": index})
            if line.count("作为前景关系主人") != 1:
                issues.append({"code": "RELATION_SINGLE_FOREGROUND_OWNER_COUNT", "card": path.stem, "shot": index})

            relation = CAMERA_RELATION_RE.search(line)
            owner = balance.shot_owner(line, handles)
            if not relation:
                issues.append({"code": "RELATION_SINGLE_PAIR_UNSPECIFIED", "card": path.stem, "shot": index})
                continue
            partner = relation.group("partner")
            target = relation.group("owner")
            if partner == target or (owner and target != owner):
                issues.append({"code": "RELATION_SINGLE_PAIR_OWNER_DRIFT", "card": path.stem, "shot": index})
            if partner not in physical:
                issues.append({"code": "RELATION_SINGLE_NONPHYSICAL_PARTNER", "card": path.stem, "shot": index, "partner": partner})

    clean = sum(item["clean"] for item in episodes.values())
    relation = sum(item["relation"] for item in episodes.values())
    for episode, item in sorted(episodes.items()):
        item["difference"] = abs(item["clean"] - item["relation"])
        if item["difference"] > 1:
            issues.append({"code": "SINGLE_RELATION_EPISODE_BALANCE_MISMATCH", "episode": episode, **item})
    if abs(clean - relation) > 1:
        issues.append({"code": "SINGLE_RELATION_GLOBAL_BALANCE_MISMATCH", "clean": clean, "relation": relation})

    return {
        "workflow_version": "2.20.5",
        "status": "PASS" if not issues else "FAIL",
        "formal_cards": len(formal_cards(project_root)),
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
        "# V2.20.5 单人净景/关系位平衡审核",
        "",
        f"- 状态：{payload['status']}",
        f"- 正式卡：{payload['formal_cards']}",
        f"- 净单人位：{payload['clean_single_shots']}",
        f"- 关系位单人镜：{payload['relation_single_shots']}",
        f"- 总主拍单人镜：{payload['total_focal_single_shots']}",
        f"- 全剧比例：{payload['clean_ratio']:.1%} / {payload['relation_ratio']:.1%}",
        "",
        "| 集数 | 净单人位 | 关系位单人镜 | 差值 |",
        "|---|---:|---:|---:|",
    ]
    for episode, item in payload["episodes"].items():
        lines.append(f"| {episode} | {item['clean']} | {item['relation']} | {item['difference']} |")
    lines.extend(["", f"HARD FAIL：{len(payload['hard_failures'])}"])
    for issue in payload["hard_failures"]:
        lines.append(f"- `{issue['code']}` {json.dumps(issue, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--json")
    parser.add_argument("--markdown")
    args = parser.parse_args()
    payload = audit(Path(args.project_root), Path(args.inventory))
    if args.json:
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        Path(args.markdown).write_text(markdown(payload), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 59


if __name__ == "__main__":
    raise SystemExit(main())
