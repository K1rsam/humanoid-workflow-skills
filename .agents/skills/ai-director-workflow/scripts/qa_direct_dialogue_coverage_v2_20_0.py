#!/usr/bin/env python3
"""Catch dialogue present in direct mappings but missing from execution shots."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
MAP_RE = re.compile(r"分镜原文映射：\s*(.*?)(?:\s*抽卡时长：\d+秒)", re.S)
SOURCE_RE = re.compile(r"本片段对应原文：\s*(.*?)\s*分镜原文映射：", re.S)
ENTRY_RE = re.compile(r"(?m)^镜头(\d+)：(.*?)(?=\n镜头\d+：|\Z)", re.S)
TAG_RE = re.compile(r"@\[[^\]]+(?:CH|SC|PR|SE)\]")
CUE_RE = re.compile(r"^(?:OV|VO|OS)?([\u4e00-\u9fffA-Za-z0-9_]{1,16})(?:（[^）]*）)?[：:](.+)$", re.S)
NEXT_CUE_RE = re.compile(
    r"(?:(?<=。)|(?<=！)|(?<=？)|^)"
    r"(?:OV|VO|OS)?[\u4e00-\u9fffA-Za-z0-9_]{1,16}(?:（[^）]*）)?[：:]"
)


def compact(text: str) -> str:
    return re.sub(r"\s+", "", TAG_RE.sub("", text))


def dialogue_bodies(source: str) -> list[tuple[str, str]]:
    """Split compound mapped beats into their individual dialogue owners."""
    starts = list(NEXT_CUE_RE.finditer(source))
    result: list[tuple[str, str]] = []
    for pos, match in enumerate(starts):
        end = starts[pos + 1].start() if pos + 1 < len(starts) else len(source)
        segment = source[match.start():end]
        cue = CUE_RE.match(segment)
        if cue and cue.group(2):
            result.append((cue.group(1), cue.group(2)))
    return result


def validate(project: Path) -> list[str]:
    failures: list[str] = []
    for path in project.rglob("*.md"):
        if "episodes" not in path.parts or ".raw." in path.name:
            continue
        text = path.read_text(encoding="utf-8")
        if EXEC_MARKER not in text:
            continue
        audit, direct = text.split(EXEC_MARKER, 1)
        mapped = MAP_RE.search(audit)
        if not mapped:
            continue
        direct_plain = compact(direct)
        for entry in ENTRY_RE.finditer(mapped.group(1)):
            source = compact(entry.group(2))
            for speaker, body in dialogue_bodies(source):
                if body and body not in direct_plain:
                    failures.append(f"DIRECT_DIALOGUE_OMITTED:{path.name}:镜头{entry.group(1)}:{speaker}:{body[:24]}")
    return sorted(set(failures))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    failures = validate(Path(args.project))
    payload = {"workflow_version": "2.20.0", "status": "PASS" if not failures else "FAIL", "hard_failures": failures}
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 53


if __name__ == "__main__":
    raise SystemExit(main())
