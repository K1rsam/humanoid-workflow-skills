#!/usr/bin/env python3
"""Compile V2.21.1 compact shot blocks into raw Seedance cards.

The compatibility filename remains v2_21_0.

Visible direct-zone shape:

    时长：4秒
    镜头1：...

The source-audit zone is preserved. Existing V2.20.12 star headers and visible
duration lines are removed before deterministic durations are recompiled.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from decimal import Decimal
from pathlib import Path

from shot_authoring import card_placeholders

from shot_timing import SHOT_SECONDS, decimal_json, format_seconds

EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
SHOT_RE = re.compile(r"(?m)^镜头(\d+)：(.*)$")
MAP_BLOCK_RE = re.compile(r"分镜原文映射：\s*(.*?)(?=\s*抽卡时长[：:]\s*\d+\s*秒)", re.S)
MAP_ENTRY_RE = re.compile(r"(?m)^镜头(\d+)：(.*?)(?=\n镜头\d+：|\Z)", re.S)
CARD_DURATION_RE = re.compile(r"抽卡时长[：:]\s*(\d+)\s*秒")
LEGACY_HEADER_RE = re.compile(r"^\*+\s*分镜\d+\s*$")
SHOT_DURATION_RE = re.compile(rf"^时长[：:]\s*({SHOT_SECONDS})\s*秒\s*$")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def source_weights(audit: str, shot_count: int) -> list[float]:
    match = MAP_BLOCK_RE.search(audit)
    mapped: dict[int, str] = {}
    if match:
        mapped = {
            int(item.group(1)): item.group(2).strip()
            for item in MAP_ENTRY_RE.finditer(match.group(1))
        }
    weights: list[float] = []
    for number in range(1, shot_count + 1):
        source = mapped.get(number, "")
        han = len(re.findall(r"[\u4e00-\u9fff]", source))
        punctuation = len(re.findall(r"[。！？；]", source))
        weights.append(max(1.0, han / 8.0 + punctuation * 0.35))
    return weights


def allocate_integer_seconds(total: int, weights: list[float]) -> list[int]:
    count = len(weights)
    if count == 0:
        return []
    if total < count:
        raise ValueError(f"SHOT_DURATION_BUDGET_INSUFFICIENT:{total}:{count}")
    remaining = total - count
    denominator = sum(weights) or float(count)
    quotas = [remaining * weight / denominator for weight in weights]
    floors = [math.floor(value) for value in quotas]
    durations = [1 + value for value in floors]
    left = total - sum(durations)
    order = sorted(range(count), key=lambda index: (-(quotas[index] - floors[index]), index))
    for index in order[:left]:
        durations[index] += 1
    return durations


def normalize_direct(direct: str) -> str:
    lines = direct.splitlines()
    kept = [
        line
        for line in lines
        if not LEGACY_HEADER_RE.fullmatch(line.strip())
        and not SHOT_DURATION_RE.fullmatch(line.strip())
    ]
    return "\n".join(kept) + ("\n" if direct.endswith("\n") else "")


def explicit_shot_durations(direct: str, shot_count: int, total: int) -> list[Decimal] | None:
    """Preserve an upstream Natural Runtime allocation; never re-weight it."""
    lines = direct.splitlines()
    duration_lines = [line for line in lines if SHOT_DURATION_RE.fullmatch(line.strip())]
    if not duration_lines:
        return None
    observed: list[Decimal] = []
    for index, line in enumerate(lines):
        if not re.match(r"^镜头\d+：", line):
            continue
        previous = lines[index - 1].strip() if index else ""
        match = SHOT_DURATION_RE.fullmatch(previous)
        if not match:
            raise ValueError("EXPLICIT_SHOT_DURATION_INCOMPLETE")
        value = Decimal(match[1])
        if value <= 0:
            raise ValueError("EXPLICIT_SHOT_DURATION_INVALID")
        observed.append(value)
    if len(observed) != shot_count or len(duration_lines) != shot_count:
        raise ValueError("EXPLICIT_SHOT_DURATION_COUNT_MISMATCH")
    if sum(observed) != total:
        raise ValueError(f"EXPLICIT_SHOT_DURATION_SUM_MISMATCH:{sum(observed)}:{total}")
    return observed


def compile_card(text: str) -> tuple[str, dict]:
    if EXEC_MARKER not in text:
        raise ValueError("DIRECT_EXECUTION_ZONE_MISSING")
    audit, direct = text.split(EXEC_MARKER, 1)
    matches = list(SHOT_RE.finditer(direct))
    duration_match = CARD_DURATION_RE.search(audit)
    if not matches:
        raise ValueError("SHOT_CONTENT_MISSING")
    if not duration_match:
        raise ValueError("CARD_DRAW_DURATION_MISSING")
    numbers = [int(match.group(1)) for match in matches]
    if numbers != list(range(1, len(numbers) + 1)):
        raise ValueError(f"NONCONSECUTIVE_SHOT_NUMBER:{numbers}")

    header = re.search(r"(?m)^[^\n]*[｜|]片段\s*([^|｜\s]+)\s*$", audit)
    card_label = header[1] if header else direct.strip().splitlines()[0]
    for shot_number, unresolved in card_placeholders(direct):
        raise ValueError(f"AUTHOR_SHOT_REQUIRED: {card_label} 镜头{shot_number}「{unresolved}」；按已审原场补写当镜声画")

    total = int(duration_match.group(1))
    durations = explicit_shot_durations(direct, len(matches), total)
    duration_source = "EXPLICIT_NATURAL_RUNTIME_PRESERVED"
    if durations is None:
        raise ValueError("AUTHOR_TIMING_REQUIRED: v21禁止按原文字数重分配时长；返回05/11/14")
    normalized = normalize_direct(direct)
    compiled: list[str] = []
    shot_index = 0
    for line in normalized.splitlines():
        shot_match = re.match(r"^镜头(\d+)：(.*)$", line)
        if shot_match:
            compiled.append(f"时长：{format_seconds(durations[shot_index])}秒")
            compiled.append(line)
            shot_index += 1
        else:
            compiled.append(line)
    compiled_direct = "\n".join(compiled) + ("\n" if normalized.endswith("\n") else "")
    return audit + EXEC_MARKER + compiled_direct, {
        "status": "PASS",
        "shot_count": len(matches),
        "card_duration_seconds": total,
        "shot_durations_seconds": [decimal_json(value) for value in durations],
        "duration_source": duration_source,
        "duration_sum_seconds": total,
        "legacy_star_headers_removed": len(LEGACY_HEADER_RE.findall(direct)),
    }


def card_paths(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    preferred = sorted(root.glob("EP*/*.raw.md"))
    return preferred or sorted(root.rglob("*.raw.md"))


def main() -> int:
    parser = argparse.ArgumentParser(description="V2.21.1 compact shot-duration compiler")
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    results: list[dict] = []
    failures: list[dict] = []
    for path in card_paths(Path(args.cards_root)):
        try:
            compiled, record = compile_card(read(path))
            if args.apply:
                write(path, compiled)
            record.update({"card": path.name.removesuffix(".raw.md"), "path": str(path)})
            results.append(record)
        except Exception as exc:  # card-level evidence is more useful than a traceback here
            failures.append({"path": str(path), "error": str(exc)})

    payload = {
        "workflow_version": "2.21.1",
        "format": "COMPACT_VISIBLE_SHOT_DURATION_NO_STAR_SEPARATOR",
        "status": "PASS" if results and not failures else "FAIL",
        "cards": len(results),
        "shots": sum(item["shot_count"] for item in results),
        "card_duration_sum_seconds": sum(item["card_duration_seconds"] for item in results),
        "shot_duration_sum_seconds": sum(item["duration_sum_seconds"] for item in results),
        "results": results,
        "failures": failures,
    }
    write(Path(args.ledger), json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
