#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_QA = ROOT / 'scripts' / 'qa_v2_18_final_prompt.py'
AUDIT_HDR = '【剧本核对区'
DIRECT_HDR = '【Seedance直接执行区'

# V2.18.1: user-facing audit/mapping must not expose backend source locators.
AUDIT_LOCATOR = re.compile(
    r'\bL\d{2,}(?:P\d+)?\b'
    r'|\(\s*原文第\s*\d+\s*行\s*\)'
    r'|（\s*原文第\s*\d+\s*行\s*）'
    r'|原文第\s*\d+\s*行'
    r'|\b(?:script[_ -]?atom|chunk[_ -]?id|source[_ -]?(?:id|locator))\b',
    re.I
)

MAPPING_LOCATOR = re.compile(
    r'←\s*[A-Za-z]*\d+'
    r'|\bL\d{2,}(?:P\d+)?\b'
    r'|原文第\s*\d+\s*(?:行|[-—~至]\s*\d+\s*行?)'
    r'|\b(?:script[_ -]?atom|chunk[_ -]?id|source[_ -]?(?:id|locator))\b',
    re.I
)

EXECUTION_META_REFERENCE = re.compile(
    r'按\s*(?:上述|以上)?\s*原文(?:顺序)?\s*(?:执行|拍摄|呈现|演绎|推进)?'
    r'|(?:根据|依据|依照|按照|参照)\s*原文'
    r'|原文顺序'
    r'|见\s*上文'
    r'|同\s*原文',
    re.I
)

ORIGINAL_RE = re.compile(
    r'本片段对应原文\s*[：:]\s*(.+?)(?=\n\s*分镜原文映射\s*[：:])',
    re.S
)
MAPPING_RE = re.compile(
    r'分镜原文映射\s*[：:]\s*(.+?)(?=\n\s*抽卡时长\s*[：:])',
    re.S
)
SHOT_MAP_RE = re.compile(
    r'(?:^|\n)\s*镜头\s*(\d+)\s*[：:]\s*(.*?)(?=\n\s*镜头\s*\d+\s*[：:]|\Z)',
    re.S
)


def iter_files(path: Path):
    if path.is_file():
        yield path
    else:
        for p in sorted(path.rglob('*')):
            if p.is_file() and p.suffix.lower() in {'.md', '.txt'}:
                yield p


def split_sections(text: str):
    a = text.find(AUDIT_HDR)
    d = text.find(DIRECT_HDR)
    audit = text[a:d] if a >= 0 and d > a else ''
    direct = text[d:] if d >= 0 else ''
    return audit, direct


def validate(text: str, source: str):
    errors = []
    audit, direct = split_sections(text)
    if not audit or not direct:
        return errors

    om = ORIGINAL_RE.search(audit)
    if om:
        original = om.group(1).strip()
        hit = AUDIT_LOCATOR.search(original)
        if hit:
            errors.append({
                'code':'SOURCE_LOCATOR_LEAK_IN_AUDIT',
                'source':source,
                'detail':hit.group(0)[:160]
            })
    # Base schema already handles missing structure.

    mm = MAPPING_RE.search(audit)
    if mm:
        mapping = mm.group(1).strip()
        hit = MAPPING_LOCATOR.search(mapping)
        if hit:
            errors.append({
                'code':'SHOT_SOURCE_MAPPING_USES_LOCATOR',
                'source':source,
                'detail':hit.group(0)[:160]
            })
        shots = list(SHOT_MAP_RE.finditer(mapping))
        if not shots:
            errors.append({
                'code':'SHOT_SOURCE_CONTENT_MISSING',
                'source':source,
                'detail':'分镜原文映射未检测到“镜头N：直接原文内容”'
            })
        else:
            for sm in shots:
                content = re.sub(r'\s+', ' ', sm.group(2)).strip()
                if len(content) < 2:
                    errors.append({
                        'code':'SHOT_SOURCE_CONTENT_MISSING',
                        'source':source,
                        'detail':f'镜头{sm.group(1)}没有直接原文内容'
                    })

    meta = EXECUTION_META_REFERENCE.search(direct)
    if meta:
        errors.append({
            'code':'EXECUTION_SOURCE_REFERENCE_LEAK',
            'source':source,
            'detail':meta.group(0)[:160]
        })

    # Locator codes also have no execution value. If one leaks into direct zone, report as source-reference leak.
    locator_in_direct = AUDIT_LOCATOR.search(direct)
    if locator_in_direct:
        errors.append({
            'code':'EXECUTION_SOURCE_REFERENCE_LEAK',
            'source':source,
            'detail':f'直接执行区出现source locator: {locator_in_direct.group(0)[:120]}'
        })

    return errors


def main():
    ap = argparse.ArgumentParser(description='V2.18.1 direct-source-text / self-contained-execution QA')
    ap.add_argument('path')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    path = Path(args.path)

    base = subprocess.run([sys.executable, str(BASE_QA), str(path), '--json'], capture_output=True, text=True)
    try:
        base_result = json.loads(base.stdout)
    except Exception:
        base_result = {'status':'FAIL','errors':[{'code':'BASE_QA_UNREADABLE','detail':base.stdout + base.stderr}]}

    errors = list(base_result.get('errors', []))
    checked = 0
    for p in iter_files(path):
        try:
            text = p.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            continue
        if AUDIT_HDR in text or DIRECT_HDR in text:
            checked += 1
            errors.extend(validate(text, str(p)))

    result = {'status':'PASS' if not errors else 'FAIL', 'checked_prompt_files':checked, 'errors':errors}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result['status'])
        for e in errors:
            print(f"- {e.get('code')} | {e.get('detail','')} | {e.get('source','')}")
    raise SystemExit(0 if not errors else 1)

if __name__ == '__main__':
    main()
