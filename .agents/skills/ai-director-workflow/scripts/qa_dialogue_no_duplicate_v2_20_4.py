#!/usr/bin/env python3
"""Reject accidental replay introduced while recombining dialogue fragments."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
MAP_RE = re.compile(r"分镜原文映射：\s*(.*?)(?:\s*抽卡时长：\d+秒)", re.S)
ENTRY_RE = re.compile(r"(?m)^镜头(\d+)：(.*?)(?=\n镜头\d+：|\Z)", re.S)
SHOT_RE = re.compile(r"(?m)^镜头(\d+)：(.*?)(?=\n镜头\d+：|\Z)", re.S)
TAG_RE = re.compile(r"@\[[^\]]+(?:CH|SC|PR|SE)\]")


def compact(text: str) -> str:
    return re.sub(r"\s+", "", TAG_RE.sub("", text))


def validate(project: Path) -> list[str]:
    failures: list[str] = []
    for path in project.rglob("*.md"):
        if "episodes" not in path.parts or path.parent.name != "cards" or ".raw." in path.name:
            continue
        text = path.read_text(encoding="utf-8")
        if EXEC_MARKER not in text:
            continue
        audit, direct = text.split(EXEC_MARKER, 1)
        mapped = MAP_RE.search(audit)
        if not mapped:
            continue
        mapping = {int(m.group(1)): compact(m.group(2)) for m in ENTRY_RE.finditer(mapped.group(1))}
        shots = {int(m.group(1)): compact(m.group(2)) for m in SHOT_RE.finditer(direct)}
        for number, source in mapping.items():
            colon = source.find("：")
            if colon < 0:
                colon = source.find(":")
            if colon < 0:
                continue
            body = source[colon + 1:]
            if len(body) < 10:
                continue
            probe = body[: min(18, len(body))]
            expected = max(1, body.count(probe))
            actual = shots.get(number, "").count(probe)
            if actual > expected:
                failures.append(f"DIALOGUE_FRAGMENT_REPLAY:{path.name}:镜头{number}:{probe[:12]}")
    return sorted(set(failures))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    failures = validate(Path(args.project))
    payload = {
        "workflow_version": "2.20.4",
        "status": "PASS" if not failures else "FAIL",
        "hard_failures": failures,
    }
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 54


if __name__ == "__main__":
    raise SystemExit(main())
