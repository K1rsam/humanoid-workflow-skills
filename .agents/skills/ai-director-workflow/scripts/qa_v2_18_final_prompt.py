#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_QA = ROOT / 'scripts' / 'qa_v2_17_final_prompt.py'
DIRECT_HDR = '【Seedance直接执行区'

V218_BACKEND_PATTERNS = [
    r'\bexperiment_plan\b', r'\bevidence_grade\b', r'\bmodel_truth_candidate\b',
    r'\bcontrolled_factor\b', r'\blocked_variable_manifest\b', r'\bconfound_report\b',
    r'\bprimary_information_owner\b', r'\bsecondary_information_owner\b',
    r'\battention_entry\b', r'\battention_path\b', r'\battention_exit\b',
    r'\binformation_depth_layers\b', r'\bfocus_owner\b', r'\bocclusion_policy\b',
    r'\bcritical_read_points\b', r'\bMUST_CONTROL\b', r'\bSTRONGLY_CONTROL\b',
    r'\bINFERABLE\b', r'\bDROP\b',
]

# Only catches explicit self-contradiction, not aesthetic choices.
EXPLICIT_UNREADABLE_CONTACT = re.compile(
    r'(?:接触点|命中点|格挡点|抓握点|刀剑相交).{0,36}(?:完全模糊|不可辨认|看不清)'
    r'|(?:完全模糊|不可辨认|看不清).{0,36}(?:接触点|命中点|格挡点|抓握点|刀剑相交)',
    re.I | re.S
)


def iter_files(path: Path):
    if path.is_file():
        yield path
    else:
        for p in sorted(path.rglob('*')):
            if p.is_file() and p.suffix.lower() in {'.md', '.txt'}:
                yield p


def validate(text: str, source: str):
    errors = []
    d = text.find(DIRECT_HDR)
    if d < 0:
        return errors
    direct = text[d:]

    for pat in V218_BACKEND_PATTERNS:
        if re.search(pat, direct, re.I):
            errors.append({
                'code': 'V218_BACKEND_LEAK',
                'source': source,
                'detail': f'直接执行区命中V2.18后台字段: {pat}'
            })
            break

    m = EXPLICIT_UNREADABLE_CONTACT.search(direct)
    if m:
        errors.append({
            'code': 'CONTACT_READ_POINT_UNREADABLE',
            'source': source,
            'detail': m.group(0)[:180]
        })
    return errors


def main():
    ap = argparse.ArgumentParser(description='V2.18 additive final prompt QA')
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
