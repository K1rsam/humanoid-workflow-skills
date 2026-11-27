#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re
from pathlib import Path

FORMAL_DIRECT_HDR='【Seedance直接执行区'
STATION_RE=re.compile(r'(?m)^\s*(站位锁定|开镜状态锚点)\s*[：:]\s*(.+)$')
SCREEN_SIDE_RE=re.compile(r'(?:始终|永远|固定|保持|必须)?[^\n]{0,20}(?:画面左侧|画面右侧|画面左边|画面右边|screen[- ]?(?:left|right))',re.I)
FIXED_SEAT_DECL_RE=re.compile(r'(?:固定座位场景|fixed[_ -]?seating[_ -]?scene)\s*[：:=]\s*(?:是|YES|TRUE)',re.I)
TOPOLOGY_RE=re.compile(r'(?:内部席位拓扑|Seat/Zone Topology|seat_id|zone_id|adjacency|邻接顺序|席位拓扑)',re.I)
COMPARE_HDR='【V2.19.2座位拓扑对照】'
MASTER_HDR='【V2.19.2 Master Anchor对照】'

def iter_files(path:Path):
    if path.is_file(): yield path
    else:
        for p in sorted(path.rglob('*')):
            if p.is_file() and p.suffix.lower() in {'.md','.txt'}: yield p

def field(text,name):
    m=re.search(re.escape(name)+r'\s*[：:]\s*(.+)',text)
    return m.group(1).strip() if m else ''

def validate(text:str,source:str):
    errors=[]
    # Final direct execution: physical anchors may not be screen-side anchors.
    pos=text.find(FORMAL_DIRECT_HDR)
    direct=text[pos:] if pos>=0 else text
    for m in STATION_RE.finditer(direct):
        val=m.group(2)
        if SCREEN_SIDE_RE.search(val):
            errors.append({'code':'SCREEN_SIDE_AS_CANONICAL_ANCHOR','source':source,'detail':m.group(0).strip()})
            break
    # Internal fixed seating artifacts must define topology.
    if FIXED_SEAT_DECL_RE.search(text) and not TOPOLOGY_RE.search(text):
        errors.append({'code':'FIXED_SEAT_TOPOLOGY_MISSING','source':source,'detail':'固定座位高风险场景未建立seat/zone + adjacency拓扑'})
    # Cross-card topology comparison fixture/artifact.
    if COMPARE_HDR in text:
        prev=field(text,'上一卡席位拓扑')
        nxt=field(text,'下一卡开镜席位拓扑')
        basis=field(text,'剧情换位依据')
        cam=field(text,'机位变化')
        none=basis.upper() in {'无','NONE','NO','FALSE',''}
        if prev and nxt and none and prev!=nxt:
            errors.append({'code':'SEAT_TOPOLOGY_RESET','source':source,'detail':f'{prev} -> {nxt}'})
            if cam.upper() in {'是','YES','TRUE'}:
                errors.append({'code':'CAMERA_CHANGE_CAUSES_RESEAT','source':source,'detail':'仅机位变化却改变真实席位拓扑'})
    # Canonical vs visual anchor comparison fixture/artifact.
    if MASTER_HDR in text:
        canonical=field(text,'Canonical席位拓扑')
        master=field(text,'Master Anchor席位拓扑')
        status=field(text,'Master Anchor状态')
        if canonical and master and canonical!=master and status.upper()=='CONFIRMED':
            errors.append({'code':'MASTER_ANCHOR_CANONICAL_MISMATCH','source':source,'detail':f'Canonical={canonical}; Master={master}'})
    return errors

def validate_path(path:Path):
    errors=[]; checked=0
    for p in iter_files(path):
        try: text=p.read_text(encoding='utf-8')
        except UnicodeDecodeError: continue
        checked+=1; errors.extend(validate(text,str(p)))
    return {'status':'PASS' if not errors else 'FAIL','checked_files':checked,'errors':errors}

def main():
    ap=argparse.ArgumentParser(description='V2.19.2 camera-independent seat/zone topology QA')
    ap.add_argument('path'); ap.add_argument('--json',action='store_true'); args=ap.parse_args()
    result=validate_path(Path(args.path))
    if args.json: print(json.dumps(result,ensure_ascii=False,indent=2))
    else:
        print(result['status'])
        for e in result['errors']: print(f"- {e['code']} | {e['detail']} | {e['source']}")
    raise SystemExit(0 if result['status']=='PASS' else 1)
if __name__=='__main__': main()
