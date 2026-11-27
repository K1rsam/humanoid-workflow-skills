#!/usr/bin/env python3
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path

DIRECT_HDR = "【Seedance直接执行区"
AUDIT_HDR = "【剧本核对区"

RAW_PATTERNS = [
    r"\bworld_x\b", r"\bworld_z\b", r"\bscreen_x\b", r"\bscreen_y\b",
    r"\bcharacter_uid\b", r"\banchor_id\b",
    r"(?i)(?:^|[\s，；:：])x\s*=\s*0?\.\d+",
    r"(?i)(?:^|[\s，；:：])y\s*=\s*0?\.\d+",
    r"(?i)\bx\s*\d{1,3}\s*[/／]\s*y\s*\d{1,3}\b",
]
VAGUE_ANCHOR_PATTERNS = [
    r"保持上一段位置", r"延续上一段位置", r"和上一段一样", r"同上", r"人物位置不变\s*[。.]?\s*$",
]
POSITION_WORDS = r"位于|站在|靠在|左侧|右侧|前方|后方|几米|一步|半步|中景|前景|后景"
SHOT1_RE = re.compile(r"(?:^|\n)\s*镜头\s*1\s*[：:]", re.M)
SEG_RE = re.compile(r"(?:^|\n)\s*(\d+-\d+[A-Z])\s*(?:\n|$)", re.M)
ANCHOR_RE = re.compile(r"(?:^|\n)\s*站位锁定\s*[：:]\s*(.+?)(?=\n\s*(?:开镜状态锚点|镜头\s*1)\s*[：:]|\Z)", re.S)
START_RE = re.compile(r"(?:^|\n)\s*开镜状态锚点\s*[：:]\s*(.+?)(?=\n\s*镜头\s*1\s*[：:]|\Z)", re.S)
DURATION_RE = re.compile(r"抽卡时长\s*[：:]\s*(\d+)\s*秒")


def split_direct_blocks(text: str):
    starts = [m.start() for m in re.finditer(re.escape(DIRECT_HDR), text)]
    if not starts:
        return []
    blocks = []
    for i, s in enumerate(starts):
        e = starts[i+1] if i+1 < len(starts) else len(text)
        blocks.append(text[s:e])
    return blocks


def validate_text(text: str, source: str):
    errors = []
    if AUDIT_HDR not in text or DIRECT_HDR not in text or "分镜原文映射" not in text or not DURATION_RE.search(text):
        errors.append({"code":"FINAL_OUTPUT_SCHEMA_DRIFT","source":source,"detail":"缺核对区/直接执行区/分镜原文映射/抽卡时长之一"})

    blocks = split_direct_blocks(text)
    if len(blocks) > 1:
        errors.append({"code":"DUPLICATE_DIRECT_PROMPT","source":source,"detail":f"检测到{len(blocks)}个Seedance直接执行区"})
        errors.append({"code":"FINAL_OUTPUT_SCHEMA_DRIFT","source":source,"detail":"一个A/B/C不应出现两套正式直接Prompt"})

    for idx, block in enumerate(blocks, 1):
        seg_m = SEG_RE.search(block)
        seg = seg_m.group(1) if seg_m else f"block-{idx}"
        shot_m = SHOT1_RE.search(block)
        before_shot = block[:shot_m.start()] if shot_m else block
        after_shot = block[shot_m.start():] if shot_m else ""
        anchor_m = ANCHOR_RE.search(before_shot)

        if not anchor_m:
            errors.append({"code":"CHARACTER_ANCHOR_NOT_COMPILED","source":source,"segment":seg,"detail":"镜头1之前缺独立站位锁定"})
            if re.search(POSITION_WORDS, after_shot):
                errors.append({"code":"ANCHOR_ONLY_IMPLICIT_IN_SHOTS","source":source,"segment":seg,"detail":"镜头正文存在站位词，但独立站位锁定缺失"})
        else:
            anchor = re.sub(r"\s+", " ", anchor_m.group(1)).strip()
            if len(anchor) < 12 or any(re.search(p, anchor) for p in VAGUE_ANCHOR_PATTERNS):
                errors.append({"code":"NONABSOLUTE_CHARACTER_ANCHOR","source":source,"segment":seg,"detail":anchor[:120]})

        if seg_m and seg[-1] in "BCDEFGHIJKLMNOPQRSTUVWXYZ":
            if not START_RE.search(before_shot):
                errors.append({"code":"START_STATE_ANCHOR_MISSING","source":source,"segment":seg,"detail":"连续B/C等执行单元镜头1之前缺开镜状态锚点"})

        for pat in RAW_PATTERNS:
            if re.search(pat, block):
                errors.append({"code":"RAW_COORDINATE_LEAK","source":source,"segment":seg,"detail":f"命中模式: {pat}"})
                break

        # V2.21.1 requires one exact visible duration line per shot. Time
        # ranges and duration text embedded in the shot narrative remain
        # forbidden because they are not stable segment boundaries.
        if re.search(r"\[?\s*\d+(?:\.\d+)?\s*[-–—~至到]\s*\d+(?:\.\d+)?\s*(?:s|秒)\s*\]?", block, re.I):
            errors.append({"code":"FINAL_OUTPUT_SCHEMA_DRIFT","source":source,"segment":seg,"detail":"直接执行区出现逐镜时间范围"})
        if re.search(r"镜头\s*\d+[^\n]*\b\d+(?:\.\d+)?\s*(?:s|秒)\b", block, re.I):
            errors.append({"code":"FINAL_OUTPUT_SCHEMA_DRIFT","source":source,"segment":seg,"detail":"镜头正文内嵌时长，V2.21.1时长必须独立成行"})

    return errors


def iter_files(path: Path):
    if path.is_file():
        yield path
    else:
        for p in sorted(path.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".md", ".txt"}:
                yield p


def main():
    ap = argparse.ArgumentParser(description="V2.15.1 final output schema / anchor compilation QA")
    ap.add_argument("path", help="最终Prompt文件或输出目录")
    ap.add_argument("--json", action="store_true", help="JSON输出")
    args = ap.parse_args()
    all_errors = []
    checked_files = 0
    path = Path(args.path)
    for p in iter_files(path):
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if AUDIT_HDR in text or DIRECT_HDR in text:
            checked_files += 1
            all_errors.extend(validate_text(text, str(p)))

    if not checked_files:
        all_errors.append({"code": "FORMAL_CARDS_MISSING", "source": str(path), "detail": "未读取到正式双区卡"})
    result = {"status":"PASS" if not all_errors else "FAIL", "checked_files":checked_files, "errors":all_errors}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["status"])
        for e in all_errors:
            print(f"- {e['code']} | {e.get('segment','')} | {e['detail']} | {e['source']}")
    raise SystemExit(0 if not all_errors else 1)

if __name__ == "__main__":
    main()
