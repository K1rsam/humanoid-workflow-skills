#!/usr/bin/env python3
"""Compile a timestamp view from locked formal cards without changing timing."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path

from shot_timing import SHOT_SECONDS, decimal_json, format_seconds

DIRECT_MARKER = "【Seedance直接执行区"
DRAW_RE = re.compile(r"抽卡时长\s*[：:]\s*(\d+)\s*秒")
DURATION_RE = re.compile(rf"^\s*时长\s*[：:]\s*({SHOT_SECONDS})\s*秒\s*$")
SHOT_RE = re.compile(r"^\s*镜头\s*(\d+)\s*[：:]\s*(.+?)\s*$")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp(seconds: int | Decimal) -> str:
    whole = int(seconds)
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    timecode = f"{hours:02d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"
    return timecode + format_seconds(seconds - whole)[1:]


def parse_card(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if DIRECT_MARKER not in text:
        raise ValueError("DIRECT_ZONE_MISSING")
    draw = DRAW_RE.search(text.split(DIRECT_MARKER, 1)[0])
    if not draw:
        raise ValueError("DRAW_DURATION_MISSING")
    direct = text.split(DIRECT_MARKER, 1)[1]
    lines = direct.splitlines()
    shots = []
    pending = None
    for line in lines:
        duration = DURATION_RE.match(line)
        if duration:
            if pending is not None:
                raise ValueError("SHOT_BODY_MISSING")
            pending = Decimal(duration.group(1))
            if pending <= 0:
                raise ValueError("SHOT_DURATION_INVALID")
            continue
        shot = SHOT_RE.match(line)
        if shot:
            if pending is None:
                raise ValueError("SHOT_DURATION_MISSING")
            number = int(shot.group(1))
            if number != len(shots) + 1:
                raise ValueError("SHOT_NUMBER_NONCONSECUTIVE")
            shots.append({"number": number, "duration": pending, "body": shot.group(2)})
            pending = None
    if pending is not None:
        raise ValueError("SHOT_BODY_MISSING")
    if not shots:
        raise ValueError("NO_SHOTS")
    draw_seconds = int(draw.group(1))
    if sum(s["duration"] for s in shots) != draw_seconds:
        raise ValueError("SHOT_DURATION_SUM_MISMATCH")
    header = next((line.strip() for line in text.splitlines() if line.strip()), path.stem)
    card_id = next((line.strip() for line in lines if line.strip() and not line.strip().startswith("｜")), path.stem)
    return {"path": path, "header": header, "card_id": card_id, "draw_seconds": draw_seconds, "shots": shots}


def render_card(card: dict) -> str:
    lines = [f"# {card['header']}｜时间戳视图", "", "> 派生展示层：不改变正式卡镜头、正文或 Natural Runtime。", ""]
    cursor = 0
    for shot in card["shots"]:
        end = cursor + shot["duration"]
        lines.append(f"[{timestamp(cursor)}–{timestamp(end)}] 镜头{shot['number']}：{shot['body']}")
        cursor = end
    lines.extend(["", f"总时长：{format_seconds(cursor)}秒", ""])
    return "\n".join(lines)


def compile_project(project: Path, output_dir: Path, report_path: Path) -> dict:
    card_paths = sorted((project / "episodes").glob("EP*/cards/*.md"))
    if not card_paths:
        raise ValueError("FORMAL_CARDS_MISSING")
    cards = [parse_card(path) for path in card_paths]
    card_dir = output_dir / "cards"
    card_dir.mkdir(parents=True, exist_ok=True)
    rendered_records = []
    combined = ["# 时间戳分镜提示词｜整本", "", "> 本文件由锁定后的正式卡机械编译；正式 Seedance 直接执行区仍不含时间码。", ""]
    for card in cards:
        episode = card["path"].parents[1].name
        output = card_dir / f"{episode}__{card['path'].stem}.md"
        body = render_card(card)
        output.write_text(body, encoding="utf-8")
        combined.extend([body.rstrip(), "", "---", ""])
        rendered_records.append({
            "source": card["path"].relative_to(project).as_posix(),
            "source_sha256": sha256(card["path"]),
            "output": output.relative_to(project).as_posix(),
            "output_sha256": sha256(output),
            "draw_seconds": card["draw_seconds"],
            "ranges": [
                {"shot": s["number"], "start": sum(x["duration"] for x in card["shots"][:i]), "end": sum(x["duration"] for x in card["shots"][:i + 1])}
                for i, s in enumerate(card["shots"])
            ],
        })
    combined_path = project / "10_时间戳分镜提示词_整本.md"
    combined_path.write_text("\n".join(combined).rstrip() + "\n", encoding="utf-8")
    report = {
        "status": "PASS",
        "authority": "FORMAL_LOCKED_DURATIONS_ONLY",
        "formal_prompt_unchanged": True,
        "card_count": len(cards),
        "cards": rendered_records,
        "combined_output": combined_path.relative_to(project).as_posix(),
        "combined_output_sha256": sha256(combined_path),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=decimal_json) + "\n",
                           encoding="utf-8")
    return report


def validate_report(project: Path, report_path: Path | None = None) -> dict:
    report_path = report_path or project / "state" / "timestamp_view_report.json"
    issues = []
    if not report_path.is_file():
        return {"status": "FAIL", "issues": [{"code": "TIMESTAMP_VIEW_REPORT_MISSING"}]}
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status": "FAIL", "issues": [{"code": "TIMESTAMP_VIEW_REPORT_INVALID", "detail": str(exc)}]}
    if report.get("status") != "PASS" or report.get("formal_prompt_unchanged") is not True:
        issues.append({"code": "TIMESTAMP_VIEW_REPORT_NOT_PASS"})
    expected_sources = {p.relative_to(project).as_posix() for p in (project / "episodes").glob("EP*/cards/*.md")}
    reported_sources = set()
    for item in report.get("cards", []):
        source_rel = item.get("source")
        output_rel = item.get("output")
        reported_sources.add(source_rel)
        source = project / str(source_rel or "")
        output = project / str(output_rel or "")
        if not source.is_file() or sha256(source) != item.get("source_sha256"):
            issues.append({"code": "TIMESTAMP_SOURCE_HASH_STALE", "file": source_rel})
        if not output.is_file() or sha256(output) != item.get("output_sha256"):
            issues.append({"code": "TIMESTAMP_OUTPUT_HASH_STALE", "file": output_rel})
        ranges = item.get("ranges")
        cursor = 0
        if not isinstance(ranges, list) or not ranges:
            issues.append({"code": "TIMESTAMP_RANGES_MISSING", "file": source_rel})
        else:
            for span in ranges:
                if span.get("start") != cursor or not isinstance(span.get("end"), int) or span["end"] <= cursor:
                    issues.append({"code": "TIMESTAMP_RANGE_GAP_OR_OVERLAP", "file": source_rel})
                    break
                cursor = span["end"]
            if cursor != item.get("draw_seconds"):
                issues.append({"code": "TIMESTAMP_RANGE_TOTAL_MISMATCH", "file": source_rel})
    if reported_sources != expected_sources:
        issues.append({"code": "TIMESTAMP_CARD_COVERAGE_MISMATCH"})
    combined = project / str(report.get("combined_output") or "")
    if not combined.is_file() or sha256(combined) != report.get("combined_output_sha256"):
        issues.append({"code": "TIMESTAMP_COMBINED_HASH_STALE"})
    return {"status": "FAIL" if issues else "PASS", "issues": issues}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--output-dir")
    parser.add_argument("--report")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    project = Path(args.project).resolve()
    output_dir = Path(args.output_dir).resolve() if args.output_dir else project / "timestamp_views"
    report_path = Path(args.report).resolve() if args.report else project / "state" / "timestamp_view_report.json"
    try:
        result = validate_report(project, report_path) if args.validate_only else compile_project(project, output_dir, report_path)
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "code": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
