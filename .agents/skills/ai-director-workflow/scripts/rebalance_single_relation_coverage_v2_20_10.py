#!/usr/bin/env python3
"""Rebalance focal single coverage to clean close-up : relationship single = 2 : 1.

V2.20.10 changes only camera coverage.  It never changes the shot count,
visual owner, dialogue, performance, blocking, duration, or event order.  The
integer target is planned across the whole book first, then distributed to
episodes by largest remainder so the global ratio is the closest feasible 2:1.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer
import rebalance_single_relation_coverage_v2_20_5 as legacy


RELATION_CAMERA_BLOCK_RE = re.compile(
    r"固定(?:matching\s+)?(?:reverse\s+)?dirty\s+OTS[，,。；;]?"
    r".*?"
    r"只保留[^。；\n]{0,220}作为前景关系主人，"
    r"[^。；\n]{0,220}[。；]",
    re.I,
)
RELATION_SCALE_RE = re.compile(
    r"(?:胸上|腰上|半身)?关系单人(?P<reaction>反应)?(?:中近景|近景|特写)"
)
PROHIBITED_CLEAN_RE = re.compile(
    r"关系单人|dirty\s*OTS|当前交流轴为|虚焦肩背|前景关系主人",
    re.I,
)
NARRATIVE_VALUE = {
    "进入": 16,
    "离开": 16,
    "走近": 16,
    "走向": 16,
    "起身": 14,
    "站起": 14,
    "转身": 10,
    "下台": 18,
    "上台": 18,
    "递给": 18,
    "交给": 18,
    "接过": 18,
    "抢过": 24,
    "夺走": 24,
    "推开": 22,
    "按住": 22,
    "挡住": 20,
    "打断": 22,
    "拍桌": 20,
    "逼近": 18,
    "对峙": 18,
    "手机": 8,
    "酒杯": 6,
    "文件": 6,
    "道具": 5,
    "不说话、嘴唇保持静止": -5,
    "画外继续说": -4,
}


def round_third(total: int) -> int:
    """Nearest integer to total / 3; thirds never produce an exact .5 tie."""
    return (total + 1) // 3


def episode_targets(totals: dict[str, int]) -> tuple[dict[str, int], int]:
    global_total = sum(totals.values())
    global_target = round_third(global_total)
    targets = {episode: total // 3 for episode, total in totals.items()}
    extras = global_target - sum(targets.values())
    ranked = sorted(
        totals,
        key=lambda episode: (-(totals[episode] % 3), episode),
    )
    for episode in ranked[:extras]:
        targets[episode] += 1
    return targets, global_target


def is_focal_single(line: str) -> bool:
    head = re.split(r"[。；]", line, maxsplit=1)[0]
    return bool(
        legacy.FOCAL_SINGLE_RE.search(line)
        and not legacy.MULTI_RELATION_RE.search(head)
    )


def relation_keep_score(item: dict, first_relation_index: int) -> int:
    line = item["line"]
    score = 0
    for keyword, value in NARRATIVE_VALUE.items():
        if keyword in line:
            score += value
    if item["index"] == first_relation_index:
        score += 12
    if re.search(r"(?:OV|VO|OS)?[\u4e00-\u9fffA-Za-z0-9_][\u4e00-\u9fffA-Za-z0-9_'’ \-（）()]+：", line):
        score += 5
    if "关系单人反应" in line:
        score -= 3
    return score


def clean_line(line: str, owner: str) -> str:
    """Translate one current-pair OTS into a true clean close-up."""
    reaction = bool(re.search(r"关系单人反应", line))
    scale = "单人反应近景" if reaction else "单人近景"
    line, scale_count = RELATION_SCALE_RE.subn(scale, line, count=1)
    if not scale_count:
        raise RuntimeError("RELATION_SCALE_NOT_FOUND")
    clean_camera = (
        "固定clean single，不带任何人物前景肩；"
        f"摄影机保持在当前交流轴同一侧，只让{owner}承担本镜可见表演；"
        "继承上一镜已建立的人物位置、朝向、手部、道具、视线与动作阶段。"
    )
    line, camera_count = RELATION_CAMERA_BLOCK_RE.subn(clean_camera, line, count=1)
    if not camera_count:
        raise RuntimeError("RELATION_CAMERA_BLOCK_NOT_FOUND")
    line = re.sub(r"，。", "。", line)
    line = re.sub(r"。。+", "。", line)
    if PROHIBITED_CLEAN_RE.search(line):
        raise RuntimeError("CLEAN_SINGLE_RELATIONSHIP_LEAK")
    return line


def collect(cards_root: Path, inventory: Path) -> tuple[list[Path], dict[str, list[dict]], dict[str, str]]:
    registry = finalizer.parse_inventory(inventory.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    paths = sorted(cards_root.glob("EP*/*.raw.md"), key=legacy.card_key)
    episodes: dict[str, list[dict]] = defaultdict(list)
    for path in paths:
        card = path.read_text(encoding="utf-8")
        for index, line in enumerate(cards.direct_shot_lines(card)):
            if not is_focal_single(line):
                continue
            owner = legacy.shot_owner(line, handles)
            if not owner:
                continue
            episodes[path.parent.name].append(
                {
                    "path": path,
                    "card": path.name.removesuffix(".raw.md"),
                    "index": index,
                    "shot": index + 1,
                    "owner": owner,
                    "line": line,
                    "relation": bool(legacy.RELATION_SINGLE_RE.search(line)),
                }
            )
    return paths, episodes, handles


def choose_retained_relations(items: list[dict], target: int) -> set[tuple[Path, int]]:
    relations = [item for item in items if item["relation"]]
    if len(relations) < target:
        raise RuntimeError(f"RELATION_TARGET_UNREACHABLE:{len(relations)}:{target}")

    first_by_card: dict[str, int] = {}
    for item in relations:
        first_by_card.setdefault(item["card"], item["index"])
    scored = sorted(
        relations,
        key=lambda item: (
            -relation_keep_score(item, first_by_card[item["card"]]),
            item["card"],
            item["index"],
        ),
    )

    # Distribute relationship coverage across cards before adding a second OTS
    # to the same card.  If the episode target is smaller than the card count,
    # the narrative score decides which card retains its relation view.
    representatives: list[dict] = []
    by_card: dict[str, list[dict]] = defaultdict(list)
    for item in scored:
        by_card[item["card"]].append(item)
    for card_items in by_card.values():
        representatives.append(card_items[0])
    representatives.sort(
        key=lambda item: (
            -relation_keep_score(item, first_by_card[item["card"]]),
            item["card"],
            item["index"],
        )
    )
    selected = representatives[:target]
    if len(selected) < target:
        selected_keys = {(item["path"], item["index"]) for item in selected}
        selected.extend(
            item
            for item in scored
            if (item["path"], item["index"]) not in selected_keys
        )
        selected = selected[:target]
    return {(item["path"], item["index"]) for item in selected}


def rebalance(cards_root: Path, inventory: Path, apply: bool) -> dict:
    paths, episodes, _handles = collect(cards_root, inventory)
    totals = {episode: len(items) for episode, items in episodes.items()}
    targets, global_relation_target = episode_targets(totals)
    retained: set[tuple[Path, int]] = set()
    episode_stats: dict[str, dict] = {}

    for episode, items in sorted(episodes.items()):
        existing_relation = sum(item["relation"] for item in items)
        try:
            keep = choose_retained_relations(items, targets[episode])
        except RuntimeError as exc:
            return {
                "workflow_version": "2.20.10",
                "policy": "CLEAN_CLOSEUP_TO_CURRENT_PAIR_RELATION_SINGLE_2_TO_1",
                "status": "FAIL",
                "hard_failures": [
                    {
                        "code": "RELATION_SINGLE_PRESERVATION_SHORTFALL",
                        "episode": episode,
                        "detail": str(exc),
                    }
                ],
            }
        retained.update(keep)
        episode_stats[episode] = {
            "focal_single_shots": len(items),
            "existing_clean_single_shots": len(items) - existing_relation,
            "existing_relation_single_shots": existing_relation,
            "target_clean_single_shots": len(items) - targets[episode],
            "target_relation_single_shots": targets[episode],
            "converted_relation_to_clean": existing_relation - targets[episode],
            "target_ratio_clean_to_relation": "2:1 nearest feasible integer",
        }

    converted_records: list[dict] = []
    for path in paths:
        card = path.read_text(encoding="utf-8")
        shot_lines = cards.direct_shot_lines(card)
        for item in episodes.get(path.parent.name, []):
            if item["path"] != path or not item["relation"]:
                continue
            key = (path, item["index"])
            if key in retained:
                continue
            shot_lines[item["index"]] = clean_line(shot_lines[item["index"]], item["owner"])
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
    failures: list[dict] = []
    if relation != global_relation_target or clean + relation != sum(totals.values()):
        failures.append(
            {
                "code": "SINGLE_RELATION_2_TO_1_GLOBAL_MISMATCH",
                "clean": clean,
                "relation": relation,
                "target_relation": global_relation_target,
            }
        )
    return {
        "workflow_version": "2.20.10",
        "policy": "CLEAN_CLOSEUP_TO_CURRENT_PAIR_RELATION_SINGLE_2_TO_1",
        "status": "PASS" if not failures else "FAIL",
        "rounding_policy": "GLOBAL_NEAREST_ONE_THIRD_THEN_EPISODE_LARGEST_REMAINDER",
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
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 67


if __name__ == "__main__":
    raise SystemExit(main())
