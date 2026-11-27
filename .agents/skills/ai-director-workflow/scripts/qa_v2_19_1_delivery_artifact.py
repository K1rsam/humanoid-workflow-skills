#!/usr/bin/env python3
import argparse, re, sys
from pathlib import Path

def check(text: str, allow_docx=False, allow_pptx=False):
    fails=[]
    low=text.lower()
    has_zip = bool(re.search(r'完整提示词包\s*zip|prompt\s*zip|\.zip\b', low, re.I))
    has_docx = '.docx' in low or '最终 word 文档' in low or '最终word文档' in low
    has_pptx = '.pptx' in low or '最终 ppt' in low or '最终ppt' in low or 'powerpoint' in low
    if not has_zip:
        fails.append('PRIMARY_PROMPT_ZIP_MISSING')
    if has_docx and not allow_docx:
        fails.append('UNREQUESTED_DOCX_EXPORT')
    if has_pptx and not allow_pptx:
        fails.append('UNREQUESTED_PPTX_EXPORT')
    if (has_docx and not allow_docx) or (has_pptx and not allow_pptx):
        fails.append('DELIVERY_ARTIFACT_FORMAT_DRIFT')
    return fails

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--allow-docx', action='store_true')
    ap.add_argument('--allow-pptx', action='store_true')
    a=ap.parse_args()
    text=Path(a.path).read_text(encoding='utf-8', errors='ignore')
    fails=check(text,a.allow_docx,a.allow_pptx)
    if fails:
        for f in fails: print('HARD_FAIL',f)
        return 1
    print('PASS V2.19.1 delivery artifact contract')
    return 0
if __name__=='__main__':
    sys.exit(main())
