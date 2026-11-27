#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path

from humanoid_prompt_quality import OPENING, PREFIX_LINE

ROOT = Path(__file__).resolve().parents[1]
BASE_QA = ROOT / 'scripts' / 'qa_final_output_schema.py'
AUDIT_HDR = '【剧本核对区'
DIRECT_HDR = '【Seedance直接执行区'

BACKEND_LEAK_PATTERNS = [
    r'\bcheckpoint_ledger\b', r'\bdelta_reason\b', r'\bcommit_id\b',
    r'\bperformance_visible_behavior_bindings\b', r'\bbody_mechanics_constraints\b',
    r'\boptical_consequence_delta\b', r'\bphysical_response_chain\b',
    r'\bdiegetic_sound_bindings\b', r'\bSOURCE_ATOM_UNACCOUNTED\b',
    r'\bFACS\b', r'\bAU\s*\d+\b',
]

# Only flags physiology-like pseudo precision, not ordinary distances.
FALSE_PRECISION = re.compile(
    r'(?:眉|眼睑|嘴角|下颌|咬肌|肌肉|面部|表情).{0,24}?(?:\d+(?:\.\d+)?\s*(?:mm|毫米|%|％))'
    r'|(?:\d+(?:\.\d+)?\s*(?:mm|毫米|%|％)).{0,24}?(?:眉|眼睑|嘴角|下颌|咬肌|肌肉|面部|表情)',
    re.I | re.S
)

MUSIC_VO = re.compile(r'BGM|配乐|背景音乐|旁白|画外音|画外解说', re.I)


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
    if not direct:
        return errors

    for pat in BACKEND_LEAK_PATTERNS:
        if re.search(pat, direct, re.I):
            errors.append({'code':'V217_BACKEND_LEAK','source':source,'detail':f'直接执行区命中后台字段: {pat}'})
            break

    m = FALSE_PRECISION.search(direct)
    if m:
        errors.append({'code':'FALSE_PRECISION_PERFORMANCE','source':source,'detail':m.group(0)[:160]})

    # If music/voice-over is explicitly present in source audit text, it may be script-required.
    direct_for_music = PREFIX_LINE.sub(lambda m: m[1] + m[2].lstrip().removeprefix(OPENING), direct, count=1)
    direct_mv = MUSIC_VO.search(direct_for_music)
    if direct_mv and not MUSIC_VO.search(audit):
        errors.append({'code':'UNAUTHORIZED_BGM_OR_VO','source':source,'detail':direct_mv.group(0)})

    return errors


def main():
    ap = argparse.ArgumentParser(description='V2.17 additive final prompt QA')
    ap.add_argument('path')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    path = Path(args.path)

    # Preserve all V2.15.1/V2.16 schema invariants first.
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
        if DIRECT_HDR in text:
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
