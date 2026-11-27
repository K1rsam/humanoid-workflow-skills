#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

REF_HDR = 'Scene Blocking Reference Asset'
REF_DIRECT_HDR = '【Seedance摆位参考执行区'
FORMAL_DIRECT_HDR = '【Seedance直接执行区'

SCENE_RE = re.compile(r'(?:场景|场)\s*([0-9]+-[0-9]+)')
REQUIRED_RE = re.compile(r'Blocking\s*Complexity\s*Gate\s*[：:]\s*REQUIRED|scene_blocking_reference_gate\s*=\s*REQUIRED', re.I)
INTERNAL_RE = re.compile(r'\b(?:scene_blocking_reference_gate|anchor_scope|master_anchor_id|anchor_id|world_x|world_z|screen_x|screen_y)\b', re.I)
FORBIDDEN_PLOT_ACTION_RE = re.compile(r'(?:拍桌|突然起身|站起身|冲向|扑向|挥拳|踢向|打斗|争吵|拥抱|亲吻|施法|发动法术|释放法术|正式对白\s*[：:]|对白\s*[：:])')
DIALOGUE_RE = re.compile(r'[“\"]([^”\"]{2,})[”\"]')


def iter_files(path: Path):
    if path.is_file():
        yield path
    else:
        for p in sorted(path.rglob('*')):
            if p.is_file() and p.suffix.lower() in {'.md', '.txt'}:
                yield p


def scene_key(text: str):
    m = SCENE_RE.search(text[:500])
    return m.group(1) if m else None


def validate_reference(text: str, source: str):
    errors = []
    if REF_HDR not in text and REF_DIRECT_HDR not in text:
        return errors
    if 'Blocking Topology' not in text:
        errors.append({'code':'BLOCKING_TOPOLOGY_UNSPECIFIED','source':source,'detail':'Reference Asset缺Blocking Topology'})
    if REF_DIRECT_HDR not in text:
        errors.append({'code':'SCENE_BLOCKING_ASSET_MISSING','source':source,'detail':'Reference Asset缺独立Seedance摆位参考执行区'})
    if 'Master Anchor选帧要求' not in text:
        errors.append({'code':'MASTER_ANCHOR_NOT_SELECTED','source':source,'detail':'Reference Asset缺Master Anchor选帧要求'})
    # If artifact is declared ready for formal card, master anchor must be confirmed.
    if re.search(r'(?:可进入正式剧情|READY_FOR_FORMAL_CARD|正式剧情首卡可开始)\s*[：:]?\s*(?:是|YES|TRUE)?', text, re.I):
        if 'Master Anchor状态：CONFIRMED' not in text and 'Master Anchor状态: CONFIRMED' not in text:
            errors.append({'code':'MASTER_ANCHOR_NOT_SELECTED','source':source,'detail':'已声明进入正式剧情，但Master Anchor未CONFIRMED'})
    ref_start = text.find(REF_DIRECT_HDR)
    ref_zone = text[ref_start:] if ref_start >= 0 else text
    hit = FORBIDDEN_PLOT_ACTION_RE.search(ref_zone)
    if hit:
        errors.append({'code':'REFERENCE_CLIP_CONTAINS_PLOT_ACTION','source':source,'detail':hit.group(0)})
    # Direct spoken dialogue in a reference asset is almost always wrong. Ignore wording in explicit prohibition lines.
    for dm in DIALOGUE_RE.finditer(ref_zone):
        span = ref_zone[max(0,dm.start()-30):dm.end()+30]
        if '禁止' in span or '不说' in span or '不得' in span:
            continue
        errors.append({'code':'REFERENCE_CLIP_CONTAINS_PLOT_ACTION','source':source,'detail':'Reference Clip出现直接引号对白'})
        break
    if re.search(r'抽卡时长\s*[：:]', ref_zone):
        errors.append({'code':'REFERENCE_CLIP_USED_AS_FINAL_SCENE','source':source,'detail':'Reference Clip使用正式剧情抽卡时长字段'})
    return errors


def validate_formal(text: str, source: str):
    errors = []
    pos = text.find(FORMAL_DIRECT_HDR)
    if pos < 0:
        return errors
    direct = text[pos:]
    hit = INTERNAL_RE.search(direct)
    if hit:
        errors.append({'code':'REFERENCE_ASSET_BACKEND_LEAK','source':source,'detail':hit.group(0)})
    if REF_DIRECT_HDR in direct or REF_HDR in direct:
        errors.append({'code':'REFERENCE_CLIP_USED_AS_FINAL_SCENE','source':source,'detail':'Reference Asset混入正式剧情执行区'})
    return errors



def validate_spatial_compare(text: str, source: str):
    """Optional internal QA artifact: compare canonical relation summaries when present."""
    errors = []
    if '【V2.19空间连续性对照】' not in text:
        return errors
    def field(name):
        m = re.search(re.escape(name) + r'\s*[：:]\s*(.+)', text)
        return m.group(1).strip() if m else ''
    prev = field('上一卡终态关系')
    nxt = field('下一卡开镜关系')
    basis = field('剧情换位依据')
    master = field('Master Anchor初始关系')
    current = field('当前Canonical State关系')
    if prev and nxt and basis in {'无','NONE','none'} and prev != nxt:
        errors.append({'code':'CROSS_CARD_SPATIAL_RESET','source':source,'detail':f'无剧情换位依据：{prev} -> {nxt}'})
    if master and current and nxt and basis not in {'','无','NONE','none'} and current != master and nxt == master:
        errors.append({'code':'ANCHOR_OVERRIDES_CANONICAL_STATE','source':source,'detail':'下一卡回到了旧Master Anchor，而不是当前Canonical State'})
    return errors

def validate_path(path: Path):
    errors = []
    required_scenes = set()
    asset_scenes = set()
    checked = 0
    for p in iter_files(path):
        try:
            text = p.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            continue
        checked += 1
        key = scene_key(text)
        if REQUIRED_RE.search(text) and key:
            required_scenes.add(key)
        if REF_HDR in text or REF_DIRECT_HDR in text:
            if key:
                asset_scenes.add(key)
            errors.extend(validate_reference(text, str(p)))
        errors.extend(validate_formal(text, str(p)))
        errors.extend(validate_spatial_compare(text, str(p)))
    for key in sorted(required_scenes - asset_scenes):
        errors.append({'code':'SCENE_BLOCKING_ASSET_MISSING','source':str(path),'detail':f'场景{key} Gate=REQUIRED但未找到Reference Asset'})
    return {'status':'PASS' if not errors else 'FAIL','checked_files':checked,'errors':errors}


def main():
    ap = argparse.ArgumentParser(description='V2.19 Scene Blocking Reference Asset QA')
    ap.add_argument('path')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    result = validate_path(Path(args.path))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result['status'])
        for e in result['errors']:
            print(f"- {e['code']} | {e.get('detail','')} | {e.get('source','')}")
    raise SystemExit(0 if result['status']=='PASS' else 1)

if __name__ == '__main__':
    main()
