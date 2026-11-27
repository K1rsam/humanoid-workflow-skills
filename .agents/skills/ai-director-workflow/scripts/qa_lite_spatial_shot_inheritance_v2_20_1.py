#!/usr/bin/env python3
"""Validate V2.20.1 lightweight spatial anchors and shot-state inheritance."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


DIRECT_MARKER = "【Seedance直接执行区｜整段复制】"
SHOT_RE = re.compile(r"(?m)^镜头\s*\d+\s*[:：]")
CLOCK_RE = re.compile(
    r"(?:[0-9零一二两三四五六七八九十]+点(?:半|钟)?(?:位|方向|方位|侧|圆活动区))|"
    r"(?:钟点位|钟点座次)|"
    r"(?:(?:圆桌|摄影机|机位|座次)[^。；\n]{0,20}[0-9零一二两三四五六七八九十]+点(?:半)?(?=[，；。]))"
)
RAW_COORD_RE = re.compile(
    r"(?i)(?:world[_ -]?[xz]|screen[_ -]?[xy]|seat[_ -]?id|zone[_ -]?id|slot[_ -]?id|"
    r"经纬度|纬度|经度|\b\d+(?:\.\d+)?\s*(?:cm|厘米)\b)"
)
PERMANENT_SCREEN_SIDE_RE = re.compile(
    r"(?:始终|永远|固定|恒定|一直)[^。；\n]{0,24}(?:画面|屏幕)(?:左|右)(?:侧|边|方|区域)?"
)
CAMERA_RESET_RE = re.compile(
    r"(?:切到|换到|改为|进入)(?:中景|近景|特写|反打|过肩)[^。；\n]{0,36}"
    r"(?:重新站位|重新排列|重新排座|换座|交换位置|回到开场位置)"
)

FIELD_PATTERNS = {
    "position_relation": re.compile(r"座位|位置|站位|邻座|正对|相对|间距|人物关系"),
    "pose_facing": re.compile(r"朝向|面向|姿态|身体方向|身体状态"),
    "hand_action": re.compile(r"手部|持物手|手上|动作"),
    "prop": re.compile(r"道具|持有|手机|酒杯|香烟|文件|物件状态"),
    "gaze": re.compile(r"视线|目光|注视|看向"),
    "contact_phase": re.compile(r"接触|动作阶段|运动阶段|受力|支撑|控制关系"),
}


def candidate_cards(project: Path) -> list[Path]:
    """Read pre-finalizer raw cards and post-finalizer formal cards."""
    paths: list[Path] = []
    formal_root = project / "episodes"
    raw_root = project / "_tmp" / "raw_cards"
    if formal_root.exists():
        paths.extend(path for path in formal_root.rglob("*.md") if not path.name.endswith(".raw.md"))
    if raw_root.exists():
        paths.extend(raw_root.rglob("*.raw.md"))
    return sorted(set(paths))


def direct_area(text: str) -> str:
    if DIRECT_MARKER not in text:
        return ""
    return text.split(DIRECT_MARKER, 1)[1]


def anchor_area(direct: str) -> str:
    match = SHOT_RE.search(direct)
    return direct[: match.start()] if match else direct


def inheritance_declarations(direct: str) -> list[str]:
    lines = []
    for line in direct.splitlines():
        if "继承" in line and ("镜" in line or line.startswith("站位锁定：")):
            lines.append(line)
    return lines


def validate_card(path: Path) -> list[str]:
    failures: list[str] = []
    text = path.read_text(encoding="utf-8")
    direct = direct_area(text)
    if not direct:
        return failures
    anchor = anchor_area(direct)
    label = path.as_posix()

    if "站位锁定：" not in anchor:
        failures.append(f"LITE_SPATIAL_ANCHOR_MISSING:{label}")
    if CLOCK_RE.search(direct):
        failures.append(f"CLOCK_FACE_POSITION_LEAK:{label}")
    if RAW_COORD_RE.search(direct):
        failures.append(f"DENSE_SPATIAL_COORDINATE_LEAK:{label}")
    if PERMANENT_SCREEN_SIDE_RE.search(anchor):
        failures.append(f"SCREEN_SIDE_AS_CANONICAL_ANCHOR:{label}")
    if CAMERA_RESET_RE.search(direct):
        failures.append(f"CAMERA_CHANGE_REINITIALIZES_BLOCKING:{label}")

    shot_count = len(SHOT_RE.findall(direct))
    if shot_count > 1:
        declarations = inheritance_declarations(direct)
        if not declarations:
            failures.append(f"SHOT_INHERITANCE_DECLARATION_MISSING:{label}")
        else:
            joined = "\n".join(declarations)
            covered = sum(bool(pattern.search(joined)) for pattern in FIELD_PATTERNS.values())
            if covered < 3:
                failures.append(f"SHOT_INHERITANCE_FIELDS_INCOMPLETE:{label}:{covered}/6")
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
        "workflow_version": "2.20.1",
        "status": "PASS" if not failures else "FAIL",
        "hard_failures": failures,
    }
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 54


if __name__ == "__main__":
    raise SystemExit(main())
