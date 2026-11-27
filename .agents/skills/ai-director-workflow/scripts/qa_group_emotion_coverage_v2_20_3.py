#!/usr/bin/env python3
"""Conservative deterministic QA for V2.20.3 group/emotion coverage."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


DIRECT_MARKER = "【Seedance直接执行区｜整段复制】"
SHOT_START_RE = re.compile(r"(?m)^镜头\s*\d+\s*[:：]")
GROUP_RE = re.compile(r"众人|所有人|全场|全体|若干|群演|人群|同学们|股东们|高管们|宾客们|村民们|将士们")
KEY_EMOTION_RE = re.compile(
    r"嘲讽|讥笑|哄笑|窃笑|隐忍|压抑|犹豫|迟疑|难堪|羞辱|委屈|愤怒|震惊|惊愕|慌乱|"
    r"反击前|情绪转折|权力转折|笑容微僵|脸色(?:微沉|涨红|一变)|眸色微冷|沉默"
)
EMOTION_INTENT_RE = re.compile(r"情绪|反应|微表情|微动作|听者|落点|隐忍|犹豫|难堪|嘲讽|反击|转折")
VISIBLE_PERFORMANCE_RE = re.compile(
    r"目光|视线|抬眼|垂眼|眨眼|眼神|呼吸|停顿|嘴角|下颌|咬紧|抿唇|肩颈|肩膀|"
    r"手指|指节|攥|握紧|松开|姿态|身体微|笑容|脸色|吞咽|喉结|眉|鼻息|不说话|嘴唇"
)
WIDE_RE = re.compile(r"超远景|大远景|大全景|远景|全景|宽景")
MEDIUM_OR_CLOSE_RE = re.compile(r"群像中景|多人中景|关系中景|中景|中近景|近景|特写|胸上|腰上|单人")
SINGLE_COVERAGE_RE = re.compile(r"单人|干净单人|clean\s*single|中近景|近景|特写|胸上")
RELATION_RE = re.compile(r"关系镜|关系中景|双人|三人|多人|群像|过肩|OTS|同框|隔桌")


def candidate_cards(project: Path) -> list[Path]:
    paths: list[Path] = []
    formal = project / "episodes"
    raw = project / "_tmp" / "raw_cards"
    if formal.exists():
        paths.extend(p for p in formal.rglob("*.md") if not p.name.endswith(".raw.md"))
    if raw.exists():
        paths.extend(raw.rglob("*.raw.md"))
    return sorted(set(paths))


def split_areas(text: str) -> tuple[str, str]:
    if DIRECT_MARKER not in text:
        return text, ""
    return tuple(text.split(DIRECT_MARKER, 1))  # type: ignore[return-value]


def shots(direct: str) -> list[str]:
    starts = list(SHOT_START_RE.finditer(direct))
    result: list[str] = []
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(direct)
        result.append(direct[match.start():end].strip())
    return result


def validate_card(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    audit, direct = split_areas(text)
    if not direct:
        return []
    shot_list = shots(direct)
    if not shot_list:
        return []

    label = path.as_posix()
    source_and_direct = audit + "\n" + direct
    group_scene = bool(GROUP_RE.search(source_and_direct))
    key_emotion = bool(KEY_EMOTION_RE.search(source_and_direct))
    wide = [s for s in shot_list if WIDE_RE.search(s) and not MEDIUM_OR_CLOSE_RE.search(s)]
    group_medium = [s for s in shot_list if re.search(r"群像中景|多人中景|关系中景|中景", s)]
    single_emotion = [
        s for s in shot_list
        if SINGLE_COVERAGE_RE.search(s) and (EMOTION_INTENT_RE.search(s) or VISIBLE_PERFORMANCE_RE.search(s))
    ]
    relation = [s for s in shot_list if RELATION_RE.search(s)]
    emotion_shots = [s for s in shot_list if EMOTION_INTENT_RE.search(s)]

    failures: list[str] = []
    if group_scene and key_emotion and len(shot_list) >= 2:
        if len(wide) == len(shot_list) and not group_medium and not single_emotion:
            failures.append(f"GROUP_EMOTION_WIDE_ONLY:{label}")
        if len(shot_list) >= 3 and not single_emotion:
            failures.append(f"KEY_EMOTION_SINGLE_COVERAGE_MISSING:{label}")

    if key_emotion and len(shot_list) >= 4 and len(relation) == len(shot_list) and not single_emotion:
        failures.append(f"RELATION_COVERAGE_OVERUSE:{label}")

    for index, shot in enumerate(emotion_shots, start=1):
        if not VISIBLE_PERFORMANCE_RE.search(shot):
            failures.append(f"EMOTION_BEAT_WITHOUT_VISIBLE_PERFORMANCE:{label}:shot{index}")

    return failures


def validate(project: Path) -> list[str]:
    failures: list[str] = []
    for path in candidate_cards(project):
        failures.extend(validate_card(path))
    return sorted(set(failures))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    failures = validate(Path(args.project))
    payload = {
        "workflow_version": "2.20.3",
        "status": "PASS" if not failures else "FAIL",
        "hard_failures": failures,
    }
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 55


if __name__ == "__main__":
    raise SystemExit(main())
