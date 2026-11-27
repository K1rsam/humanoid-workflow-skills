#!/usr/bin/env python3
"""Check the text actually queued for Humanoid base-image generation."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


REFERENCE = re.compile(r"[^\[\]@\r\n]+(?:CH|SC|PR)")
LITERAL = re.compile(
    r"“[^”\r\n]*”|「[^」\r\n]*」|『[^』\r\n]*』|\"[^\"\r\n]*\""
    r"|【(?:剧内文字|画内文字|屏幕内容|屏幕文字|照片内容|可读字样)[：:][^】\r\n]*】"
)
EVIDENCE = re.compile(
    r"(?<!\w)(?:真源|剧本真源|剧本原文|剧情原文|原文证据|剧本摘录|剧情(?:造型|空间|状态)?依据)\s*[：:]"
    r"|以下(?:短句|原文)仅用于(?:判断|参考)"
)
ACTION = re.compile(
    r"(?:[一二两三四五六七八九十]+|\d+)(?:名|位|个)?(?:同伴|乘客|司机|演员|人物|人)"
    r"[^，,。；;]{0,8}(?:下车|上车|走进|走出|交谈)"
    r"|(?:车内|车中)(?:有|坐着)?[一二两三四五六七八九十]+(?:名|位|个)?人"
    r"|(?:车内|车中)(?:有|坐着)(?:司机|乘客)(?!座椅|座位|头枕)"
    r"|(?:提|拎)着(?:鱼桶|水桶|桶)?走"
)
EXCLUSION = re.compile(r"不(?:应|要|得|可)|禁止|排除|移除|避免|去除|无(?:人|乘客|司机)|没有")


def check_batch(batch: object) -> dict:
    if not isinstance(batch, list) or not batch:
        return {"status": "FAIL", "checked": 0, "issues": [{"code": "EMPTY_OR_INVALID_BATCH"}]}

    issues = []
    for row_number, row in enumerate(batch, 1):
        if not isinstance(row, dict):
            issues.append({"row": row_number, "code": "INVALID_ROW"})
            continue
        reference = row.get("reference")
        prompt = row.get("prompt")
        if not isinstance(reference, str) or not REFERENCE.fullmatch(reference):
            issues.append({"row": row_number, "code": "INVALID_REFERENCE"})
            continue
        if not isinstance(prompt, str) or not prompt.strip():
            issues.append({"row": row_number, "reference": reference, "code": "MISSING_PROMPT"})
            continue
        if not reference.endswith(("SC", "PR")):
            continue

        prose = LITERAL.sub(" ", prompt)
        if EVIDENCE.search(prose):
            issues.append({"row": row_number, "reference": reference, "code": "SCRIPT_CONTEXT_IN_PROMPT"})
            continue
        for clause in re.split(r"[，,。；;\r\n]", prose):
            action = ACTION.search(clause)
            if action and not EXCLUSION.search(clause[:action.start()]):
                issues.append({"row": row_number, "reference": reference, "code": "STORY_ACTION_IN_PROMPT"})
                break

    return {"status": "FAIL" if issues else "PASS", "checked": len(batch), "issues": issues}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path, help="JSON array with reference and actual prompt fields")
    args = parser.parse_args()
    try:
        result = check_batch(json.loads(args.batch.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as exc:
        result = {"status": "FAIL", "checked": 0, "issues": [{"code": "BATCH_READ_ERROR", "detail": str(exc)}]}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
