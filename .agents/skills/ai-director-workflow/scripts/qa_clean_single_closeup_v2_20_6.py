#!/usr/bin/env python3
"""Audit V2.20.6 clean-single close-ups and named relationship axes."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import enforce_clean_single_closeup_v2_20_6 as policy
import enforce_long_dialogue_reaction_cut as cards
import rebalance_single_relation_coverage_v2_20_5 as balance


def card_key(path: Path) -> tuple:
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.stem))


def audit(project_root: Path) -> dict:
    paths = sorted(project_root.glob("episodes/EP*/cards/*.md"), key=card_key)
    clean = 0
    relation = 0
    failures: list[dict] = []

    for path in paths:
        for index, line in enumerate(cards.direct_shot_lines(path.read_text(encoding="utf-8")), start=1):
            head = re.split(r"[。；]", line, maxsplit=1)[0]
            is_clean = bool(
                balance.FOCAL_SINGLE_RE.search(line)
                and not balance.RELATION_SINGLE_RE.search(line)
                and not balance.MULTI_RELATION_RE.search(head)
            )
            is_relation = bool(balance.RELATION_SINGLE_RE.search(line) and "关系单人" in head)
            if is_clean:
                clean += 1
                if "中近景" in head or "特写" in head or not re.search(r"单人(?:反应)?近景", head):
                    failures.append({"code": "CLEAN_SINGLE_NOT_CLOSEUP", "card": path.stem, "shot": index, "head": head})
                if not policy.CLEAN_RE.search(line):
                    failures.append({"code": "CLEAN_SINGLE_MARKER_MISSING", "card": path.stem, "shot": index})
            if is_relation:
                relation += 1
                if "当前交流轴为" not in line:
                    failures.append({"code": "RELATION_SINGLE_NAMED_AXIS_MISSING", "card": path.stem, "shot": index})
                elif not re.search(r"当前交流轴为[^；。]+—[^；。]+的视线连线", line):
                    failures.append({"code": "RELATION_SINGLE_AXIS_PAIR_UNSPECIFIED", "card": path.stem, "shot": index})

    return {
        "workflow_version": "2.20.6",
        "status": "PASS" if not failures else "FAIL",
        "formal_cards": len(paths),
        "clean_single_closeups": clean,
        "relationship_singles_with_named_axis": relation,
        "hard_failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    parser.add_argument("--report")
    args = parser.parse_args()
    payload = audit(Path(args.project_root))
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 62


if __name__ == "__main__":
    raise SystemExit(main())
