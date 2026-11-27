#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re
from pathlib import Path

STRONG_XIANXIA = {
    '修仙':4,'修士':3,'仙门':3,'仙宗':3,'灵根':4,'筑基':4,'金丹':4,'结丹':4,'元婴':4,'化神':4,'飞升':4,'渡劫':4,
    '灵力':3,'灵气':2,'神识':4,'识海':4,'法器':3,'法宝':3,'飞剑':3,'御剑':4,'符箓':4,'法阵':4,'阵法':3,
    '禁制':3,'灵石':2,'灵脉':3,'雷劫':4,'天劫':4,'仙术':4,'神通':3,'元神':4,'洞府':2,'灵药':2,
}
WEAK_XIANXIA = {
    '宗门':1,'长老':1,'师兄':1,'师姐':1,'妖兽':1,'灵兽':2,'丹药':1,'丹炉':2,'秘境':1,'灵舟':2,'灵火':2,'灵剑':2,
}
VFX_EVENTS = {
    '掐诀':3,'结印':2,'施法':3,'法诀':2,'灵力凝聚':3,'灵力爆发':3,'护体':2,'祭出':2,
    '飞剑':2,'御剑':3,'剑阵':3,'符箓':3,'符纸':2,'阵法':3,'法阵':3,'禁制':2,'结界':2,'护盾':2,
    '遁光':3,'瞬移':2,'空间扭曲':3,'空间裂隙':3,'领域':3,'幻境':2,'召唤':2,'法相':3,'灵兽':2,
    '雷劫':4,'天劫':4,'天雷':3,'突破':2,'结婴':4,'飞升':3,'元神出窍':4,'神识攻击':3,'灵火':2,
}
SCI_FI_HINTS = ['机甲','激光枪','能量枪','太空','宇宙飞船','纳米','机器人','赛博']


def score_terms(text, table):
    score=0; hits=[]
    for term, w in table.items():
        if term in text:
            score += w; hits.append(term)
    return score, hits


def classify(text: str):
    s1,h1=score_terms(text, STRONG_XIANXIA)
    s2,h2=score_terms(text, WEAK_XIANXIA)
    v,hv=score_terms(text, VFX_EVENTS)
    sci=[x for x in SCI_FI_HINTS if x in text]
    # Context requires strong evidence or a sufficiently rich weak combination.
    xianxia_context = (s1 >= 3) or (s1 >= 2 and len(set(h2)) >= 2) or (len(set(h2)) >= 4)
    # VFX event must be visible/supernatural, not just genre nouns.
    xianxia_vfx_event = v >= 2
    if sci and s1 < 3:
        xianxia_context = False
    active = xianxia_context and xianxia_vfx_event
    if active:
        reason='XIANXIA_VFX_ACTIVE'
    elif xianxia_context:
        reason='XIANXIA_VFX_SKIPPED: xianxia_scene_without_vfx_event'
    else:
        reason='XIANXIA_VFX_SKIPPED: no_xianxia_context'
    return {
        'xianxia_context':xianxia_context,
        'xianxia_vfx_event':xianxia_vfx_event,
        'xianxia_vfx_active':active,
        'genre_score':s1+s2,
        'vfx_score':v,
        'genre_hits':h1+h2,
        'vfx_hits':hv,
        'sci_fi_hints':sci,
        'decision':reason,
    }


def main():
    ap=argparse.ArgumentParser(description='V2.16 conditional xianxia VFX activation gate')
    ap.add_argument('path')
    ap.add_argument('--json', action='store_true')
    args=ap.parse_args()
    p=Path(args.path)
    text=p.read_text(encoding='utf-8')
    result=classify(text)
    if args.json:
        print(json.dumps(result,ensure_ascii=False,indent=2))
    else:
        print(result['decision'])
        print('genre_hits:', ', '.join(result['genre_hits']) or '-')
        print('vfx_hits:', ', '.join(result['vfx_hits']) or '-')
    raise SystemExit(0)

if __name__=='__main__':
    main()
