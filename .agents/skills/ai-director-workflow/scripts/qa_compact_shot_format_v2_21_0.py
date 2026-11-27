#!/usr/bin/env python3
"""Read-only V2.21.1 compact shot-format and duration-conservation QA.

The compatibility filename remains v2_21_0.
"""
from __future__ import annotations

import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

from shot_timing import SHOT_SECONDS, decimal_json

EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
SHOT_RE = re.compile(r"^镜头(\d+)：", re.M)
DURATION_RE = re.compile(rf"^时长[：:]\s*({SHOT_SECONDS})\s*秒\s*$", re.M)
CARD_DURATION_RE = re.compile(r"抽卡时长[：:]\s*(\d+)\s*秒")
LEGACY_HEADER_RE = re.compile(r"(?m)^\*+\s*分镜\d+\s*$")
TIMECODE_RE = re.compile(r"\[?\s*\d+(?:\.\d+)?\s*[-–—~至到]\s*\d+(?:\.\d+)?\s*(?:s|秒)\s*\]?", re.I)


def candidates(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    raw = sorted(root.glob("_tmp/raw_cards/EP*/*.raw.md"))
    formal = sorted(root.glob("episodes/EP*/cards/*.md"))
    # A project-root audit treats finalized cards as authoritative. Counting
    # their raw inputs again doubles cards/durations and can create a fake PASS.
    if formal:
        return formal
    if raw:
        return raw
    return sorted(root.rglob("*.md"))


def validate(path: Path) -> tuple[list[dict], dict | None]:
    text = path.read_text(encoding="utf-8")
    if EXEC_MARKER not in text:
        return [], None
    audit, direct = text.split(EXEC_MARKER, 1)
    shot_numbers = [int(match.group(1)) for match in SHOT_RE.finditer(direct)]
    if not shot_numbers:
        return [], None

    errors: list[dict] = []
    duration_match = CARD_DURATION_RE.search(audit)
    card_duration = int(duration_match.group(1)) if duration_match else None
    if card_duration is None:
        errors.append({"code": "CARD_DRAW_DURATION_MISSING", "path": str(path)})
    if LEGACY_HEADER_RE.search(direct):
        errors.append({"code": "LEGACY_STAR_SEPARATOR_PRESENT", "path": str(path)})
    if LEGACY_HEADER_RE.search(audit) or DURATION_RE.search(audit):
        errors.append({"code": "SHOT_BLOCK_FORMAT_AUDIT_CONTAMINATION", "path": str(path)})
    if TIMECODE_RE.search(direct):
        errors.append({"code": "SHOT_TIMECODE_PRESENT", "path": str(path)})

    lines = direct.splitlines()
    observed: list[Decimal] = []
    for index, line in enumerate(lines):
        match = re.match(r"^镜头(\d+)：", line)
        if not match:
            continue
        number = int(match.group(1))
        duration_line = lines[index - 1].strip() if index else ""
        duration = DURATION_RE.fullmatch(duration_line)
        if not duration:
            errors.append({"code": "SHOT_DURATION_MISSING", "path": str(path), "shot": number})
            continue
        value = Decimal(duration.group(1))
        if value <= 0:
            errors.append({"code": "SHOT_DURATION_INVALID", "path": str(path), "shot": number, "duration": value})
        observed.append(value)
        if re.search(r"\d+(?:\.\d+)?\s*(?:s|秒)", line, re.I):
            errors.append({"code": "SHOT_DURATION_EMBEDDED_IN_BODY", "path": str(path), "shot": number})

    expected = list(range(1, len(shot_numbers) + 1))
    if shot_numbers != expected:
        errors.append({"code": "NONCONSECUTIVE_SHOT_NUMBER", "path": str(path), "numbers": shot_numbers})
    if card_duration is not None and len(observed) == len(shot_numbers) and sum(observed) != card_duration:
        errors.append({
            "code": "SHOT_DURATION_SUM_MISMATCH",
            "path": str(path),
            "card_duration": card_duration,
            "shot_duration_sum": sum(observed),
        })
    return errors, {
        "path": str(path),
        "shots": len(shot_numbers),
        "duration": card_duration or 0,
        "shot_duration_sum": sum(observed),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="V2.21.1 compact shot-format QA")
    parser.add_argument("path")
    parser.add_argument("--report")
    args = parser.parse_args()
    errors: list[dict] = []
    records: list[dict] = []
    for path in candidates(Path(args.path)):
        found, record = validate(path)
        errors.extend(found)
        if record:
            records.append(record)
    payload = {
        "workflow_version": "2.21.1",
        "status": "PASS" if records and not errors else "FAIL",
        "checked_cards": len(records),
        "shots": sum(item["shots"] for item in records),
        "card_duration_sum_seconds": sum(item["duration"] for item in records),
        "shot_duration_sum_seconds": sum(item["shot_duration_sum"] for item in records),
        "errors": errors,
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2, default=decimal_json)
    if args.report:
        report = Path(args.report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
