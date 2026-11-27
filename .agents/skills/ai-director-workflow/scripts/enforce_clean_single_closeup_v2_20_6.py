#!/usr/bin/env python3
"""Force clean singles to close-ups and name each relationship-single axis."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import enforce_long_dialogue_reaction_cut as cards
import rebalance_single_relation_coverage_v2_20_5 as balance


CLEAN_RE = re.compile(r"clean\s*single", re.I)
RELATION_RE = re.compile(r"关系单人|dirty\s*OTS", re.I)
TAGGED_NAME = r"[\u4e00-\u9fffA-Za-z0-9_][\u4e00-\u9fffA-Za-z0-9_'’ \-]*?@\[[^\]]+CH\]"
AXIS_RE = re.compile(
    r"摄影机留在既定关系轴一侧，从"
    rf"(?P<partner>{TAGGED_NAME})"
    r"靠近当前交流轴的一侧虚焦肩背外沿拍向"
    rf"(?P<owner>{TAGGED_NAME})；"
)

CLOSEUP_REPLACEMENTS = (
    ("胸上单人反应中近景", "单人反应近景"),
    ("腰上单人反应中近景", "单人反应近景"),
    ("半身单人反应中近景", "单人反应近景"),
    ("胸上单人中近景", "单人近景"),
    ("腰上单人中近景", "单人近景"),
    ("半身单人中近景", "单人近景"),
    ("单人反应中近景", "单人反应近景"),
    ("单人中近景", "单人近景"),
    ("胸上单人反应近景", "单人反应近景"),
    ("腰上单人反应近景", "单人反应近景"),
    ("半身单人反应近景", "单人反应近景"),
    ("胸上单人近景", "单人近景"),
    ("腰上单人近景", "单人近景"),
    ("半身单人近景", "单人近景"),
    ("单人反应特写", "单人反应近景"),
    ("单人特写", "单人近景"),
)


def card_key(path: Path) -> tuple:
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.stem))


def normalize_shot(line: str) -> tuple[str, bool, bool]:
    changed_closeup = False
    changed_axis = False

    head = re.split(r"[。；]", line, maxsplit=1)[0]
    is_clean = bool(
        balance.FOCAL_SINGLE_RE.search(line)
        and not balance.RELATION_SINGLE_RE.search(line)
        and not balance.MULTI_RELATION_RE.search(head)
    )
    if is_clean:
        for source, target in CLOSEUP_REPLACEMENTS:
            if source in line:
                line = line.replace(source, target)
                changed_closeup = True
        if not CLEAN_RE.search(line):
            line, count = re.subn(
                r"(单人(?:反应)?近景)(，?)",
                r"\1，固定clean single\2",
                line,
                count=1,
            )
            changed_closeup = changed_closeup or bool(count)

    if RELATION_RE.search(line) and "当前交流轴为" not in line:
        def axis_text(match: re.Match[str]) -> str:
            nonlocal changed_axis
            changed_axis = True
            partner = match.group("partner")
            owner = match.group("owner")
            return (
                f"当前交流轴为{partner}—{owner}的视线连线；"
                f"摄影机固定在该轴同一侧，从{partner}靠近当前交流轴的一侧虚焦肩背外沿拍向{owner}；"
            )

        line = AXIS_RE.sub(axis_text, line, count=1)

    return line, changed_closeup, changed_axis


def enforce(cards_root: Path, apply: bool) -> dict:
    card_paths = sorted(cards_root.glob("EP*/*.raw.md"), key=card_key)
    clean_total = 0
    closeup_changes = 0
    relation_total = 0
    axis_changes = 0
    unresolved: list[dict] = []

    for path in card_paths:
        card = path.read_text(encoding="utf-8")
        shots = cards.direct_shot_lines(card)
        for index, line in enumerate(shots, start=1):
            head = re.split(r"[。；]", line, maxsplit=1)[0]
            is_clean = bool(
                balance.FOCAL_SINGLE_RE.search(line)
                and not balance.RELATION_SINGLE_RE.search(line)
                and not balance.MULTI_RELATION_RE.search(head)
            )
            is_relation = bool(balance.RELATION_SINGLE_RE.search(line))
            clean_total += int(is_clean)
            relation_total += int(is_relation)
            normalized, closeup_changed, axis_changed = normalize_shot(line)
            shots[index - 1] = normalized
            closeup_changes += int(closeup_changed)
            axis_changes += int(axis_changed)

            head = re.split(r"[。；]", normalized, maxsplit=1)[0]
            if is_clean and ("中近景" in head or not re.search(r"(?<!中)近景", head)):
                unresolved.append({"code": "CLEAN_SINGLE_NOT_CLOSEUP", "card": path.stem, "shot": index})
            if is_relation and "关系单人" in head and "当前交流轴为" not in normalized:
                unresolved.append({"code": "RELATION_SINGLE_NAMED_AXIS_MISSING", "card": path.stem, "shot": index})

        if apply:
            path.write_text(cards.replace_direct_shots(card, shots), encoding="utf-8")

    return {
        "workflow_version": "2.20.6",
        "policy": "CLEAN_SINGLE_CLOSEUP_ONLY_AND_NAMED_RELATION_AXIS",
        "status": "PASS" if not unresolved else "FAIL",
        "cards": len(card_paths),
        "clean_single_shots": clean_total,
        "clean_single_scale_changes": closeup_changes,
        "relationship_single_shots": relation_total,
        "named_axis_changes": axis_changes,
        "hard_failures": unresolved,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--ledger")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    payload = enforce(Path(args.cards_root), args.apply)
    if args.ledger:
        Path(args.ledger).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 61


if __name__ == "__main__":
    raise SystemExit(main())
