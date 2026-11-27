#!/usr/bin/env python3
"""Deterministic V2.20.4 QA for clean-single-first dialogue coverage."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from enforce_long_dialogue_reaction_cut import speech_seconds


DIRECT_MARKER = "【Seedance直接执行区｜整段复制】"
SHOT_START_RE = re.compile(r"(?m)^镜头\s*(\d+)\s*[:：]")
V212_SEGMENT_START_RE = re.compile(r"(?m)^\*{9}\s*分镜\d+\s*$")
TAG_RE = re.compile(r"@\[[^\]]+\]")
SINGLE_RE = re.compile(r"clean\s*single|干净单人|单人(?:反应)?(?:中近景|近景|特写)|胸上单人", re.I)
RELATION_RE = re.compile(r"dirty\s*OTS|reverse\s*dirty|\bOTS\b|关系镜|关系中景|双人|三人|多人|过肩|同框|隔桌", re.I)
GROUP_BEHAVIOR_RE = re.compile(
    r"几道目光|圆桌边的笑意和交谈|周围的笑意和交谈|"
    r"众人[^;；。]{0,20}(?:看向|转头|哄笑|窃笑|反应|目光)|"
    r"所有人[^;；。]{0,20}(?:看向|转头|反应|目光)|群体反应"
)
AUDIO_CONTEXT_RE = re.compile(r"画外|环境声|背景声|声音从画外|焦外")
ACTION_HEAVY_RE = re.compile(r"出拳|扫踢|格斗|翻摔|摔倒|冲锋|攻击|法术|飞剑|战斗|追逐|骑战")
RELATION_PURPOSE_RE = re.compile(
    r"走位|起身|逼近|退开|打断|抢|递|接过|交接|接触|压迫|对峙|"
    r"空间建立|重建|共同动作|距离变化|共同发言|焦点转移"
)
DIALOGUE_RE = re.compile(r"(?:OV|VO|OS)?([一-鿿]{2,10}?)(?:@\[[^\]]+CH\])?(?:画外继续说|继续说|说)?[:：]([^\n]+)")
VISUAL_OWNER_RE = re.compile(r"^镜头\s*\d+\s*[:：]\s*([一-鿿]{2,10})(?:@\[[^\]]+CH\])?[^;；。]{0,24}(?:单人|胸上|中近景|近景|特写)")


def candidate_cards(project: Path) -> list[Path]:
    formal = project / "episodes"
    raw = project / "_tmp" / "raw_cards"
    paths: list[Path] = []
    if formal.exists():
        paths.extend(p for p in formal.rglob("*.md") if not p.name.endswith(".raw.md"))
    if raw.exists():
        paths.extend(raw.rglob("*.raw.md"))
    return sorted(set(paths))


def split_shots(text: str) -> list[tuple[int, str]]:
    if DIRECT_MARKER not in text:
        return []
    direct = text.split(DIRECT_MARKER, 1)[1]
    starts = list(SHOT_START_RE.finditer(direct))
    result: list[tuple[int, str]] = []
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(direct)
        # V2.20.12 places the next segment header before the next `镜头N`.
        # Exclude that control header and duration from the current shot body,
        # otherwise `时长：N秒` can be misread as spoken dialogue.
        next_segment = V212_SEGMENT_START_RE.search(direct, match.end(), end)
        if next_segment:
            end = next_segment.start()
        result.append((int(match.group(1)), direct[match.start():end].strip()))
    return result


def dialogue_payload(shot: str) -> tuple[str, str] | None:
    plain = TAG_RE.sub("", shot)
    # Rendered text is not spoken dialogue and must not create false adjacent
    # dialogue fragments merely because a lower-third contains a name/colon.
    plain = re.sub(r"【(?:字幕|屏幕|手机|UI|特写)[^】]*】", "", plain)
    matches = list(DIALOGUE_RE.finditer(plain))
    if not matches:
        return None
    match = matches[-1]
    body = re.split(r"镜头收在|镜头结束|台词落下后", match.group(2), maxsplit=1)[0].strip()
    return match.group(1), body


def validate_card(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    shot_list = split_shots(text)
    if not shot_list:
        return []
    label = path.as_posix()
    failures: list[str] = []

    numbers = [number for number, _ in shot_list]
    if numbers != list(range(1, len(numbers) + 1)):
        failures.append(f"NONCONSECUTIVE_SHOT_NUMBER:{label}:{numbers}")

    plain_shots = [(number, TAG_RE.sub("", shot)) for number, shot in shot_list]
    singles = 0
    relations = 0
    for number, shot in plain_shots:
        is_single = bool(SINGLE_RE.search(shot))
        is_relation = bool(RELATION_RE.search(shot))
        singles += int(is_single)
        relations += int(is_relation)

        if shot.count("肩后") > 1 or re.search(r"从[^;；。]{0,30}(?:和|与|、|\+)[^;；。]{0,20}肩后", shot):
            failures.append(f"OTS_MULTIPLE_FOREGROUND_OWNERS:{label}:镜头{number}")

        if is_single and GROUP_BEHAVIOR_RE.search(shot) and not AUDIO_CONTEXT_RE.search(shot):
            failures.append(f"SINGLE_OWNER_GROUP_BEHAVIOR_LEAK:{label}:镜头{number}")

    dialogue_card = any(dialogue_payload(shot) for _, shot in plain_shots)
    action_heavy = bool(ACTION_HEAVY_RE.search(text))
    if dialogue_card and not action_heavy and len(shot_list) >= 4:
        if relations >= 3 and singles == 0:
            failures.append(f"SINGLE_CLOSEUP_COVERAGE_INSUFFICIENT:{label}")
        purposeless_relations = sum(
            1
            for _, shot in plain_shots
            if RELATION_RE.search(shot)
            and not RELATION_PURPOSE_RE.search(shot)
            # V2.20.5 relationship singles remain one-owner close coverage;
            # their ratio and physical foreground partner are audited by the
            # dedicated V2.20.5 gate, not by this legacy multi-person overuse
            # heuristic.
            and not re.search(r"关系单人", shot)
        )
        if purposeless_relations >= 3 and purposeless_relations > singles:
            failures.append(f"RELATION_COVERAGE_OVERUSE:{label}")

    for index in range(len(plain_shots) - 1):
        first_no, first = plain_shots[index]
        second_no, second = plain_shots[index + 1]
        first_dialogue = dialogue_payload(first)
        second_dialogue = dialogue_payload(second)
        if not first_dialogue or not second_dialogue or first_dialogue[0] != second_dialogue[0]:
            continue
        combined = first_dialogue[1] + second_dialogue[1]
        first_owner = VISUAL_OWNER_RE.search(first)
        second_owner = VISUAL_OWNER_RE.search(second)
        same_visual_owner = bool(first_owner and second_owner and first_owner.group(1) == second_owner.group(1))
        if (
            speech_seconds(combined) <= 10.0
            and same_visual_owner
            and "画外继续说" not in second
            and not re.search(r"反应|动作|转折|新信息|移焦|走位|打断", second)
        ):
            failures.append(f"REDUNDANT_DIALOGUE_FRAGMENT_SHOT:{label}:镜头{first_no}-镜头{second_no}")

    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    failures: list[str] = []
    for path in candidate_cards(Path(args.project)):
        failures.extend(validate_card(path))
    failures = sorted(set(failures))
    payload = {
        "workflow_version": "2.20.4",
        "status": "PASS" if not failures else "FAIL",
        "hard_failures": failures,
    }
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 56


if __name__ == "__main__":
    raise SystemExit(main())
