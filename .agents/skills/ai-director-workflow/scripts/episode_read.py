"""Build the first, source-free viewing pass of each actual execution card."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
import re

from apply_layout_bindings_v2_26 import source_fragments
from humanoid_prompt_quality import (
    PREFIX_LINE, SHOT_LINE, TIMED_SHOT_PAIR, VISUAL_TEXT_TOKEN, with_opening,
)
from shot_authoring import instruction_prose


def _digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def cards_by_episode(storyboard, scope=None, *, project=True):
    """Read the execution area only. Preserve body order, including repeated scenes."""
    lines, fragments = source_fragments(storyboard)
    found = defaultdict(list)
    seen = set()
    for frag in fragments:
        episode, scene, segment = frag["key"]
        if scope is not None and episode not in scope:
            continue
        key = episode, scene, frag["occurrence"], segment
        if not episode or not scene or key in seen:
            raise ValueError(f"片段地址缺失或重复 {key}")
        seen.add(key)
        block = [line.rstrip("\r\n") for line in lines[frag["begin"]:frag["end"]]]
        if block.count("片段正文：") != 1:
            raise ValueError(f"{key} 需要唯一片段正文")
        start = block.index("片段正文：")
        body = block[start + 1:]
        # The delivery adapter normalizes the fixed opening in precisely this position.
        if project:
            body = [m[1] + with_opening(m[2]) if (m := PREFIX_LINE.fullmatch(line)) else line for line in body]
        body = "\n".join(body).rstrip("\n")
        pairs = list(TIMED_SHOT_PAIR.finditer(body))
        if not pairs or len(pairs) != len(SHOT_LINE.findall(body)):
            raise ValueError(f"{key} 镜文或时窗缺失")
        handles = dict.fromkeys(m["name"] + m["kind"] for m in VISUAL_TEXT_TOKEN.finditer(body)
                                if m["kind"] in ("CH", "SC", "PR"))
        found[episode].append(dict(scene=scene, occurrence=frag["occurrence"], segment=segment,
                                   header=block[1:start], body=body, references=list(handles)))
    if not found or (scope is not None and list(found) != list(scope)):
        raise ValueError("独审正文与指定集数不符")
    return dict(found)


def episode_read_view(storyboard, queue, scope=None):
    """Bind real prompts and their dependency versions without leaking future plot to the first pass."""
    if not isinstance(queue, list):
        raise ValueError("独审需提供生图队列")
    assets = {row["reference"]: row for row in queue}
    if len(assets) != len(queue):
        raise ValueError("独审队列资产键重复")
    fields = ("reference", "prompt", "depends_on", "reference_assets", "story_character_id",
              "identity_id", "age", "age_stage", "role_tier", "hair_version", "casting_design",
              "wardrobe_signature", "wardrobe_continuity_reason")
    versions = {}

    def version(ref, ancestors):
        if ref in versions:
            return versions[ref]
        if ref in ancestors or ref not in assets:
            raise ValueError(f"独审引用缺失或循环 {ref}")
        row = assets[ref]
        if not isinstance(row.get("prompt"), str) or not row["prompt"].strip():
            raise ValueError(f"{ref} 缺少已核定提示词")
        parents = row.get("depends_on", [])
        if not isinstance(parents, list):
            raise ValueError(f"{ref} 依赖格式错误")
        chain = [version(p, ancestors | {ref}) for p in parents]
        versions[ref] = _digest([{k:row.get(k) for k in fields}, chain])
        return versions[ref]

    result = []
    for ep, cards in cards_by_episode(storyboard, scope).items():
        refs = {ref: version(ref, set()) for card in cards for ref in card["references"]}
        result.append(dict(episode=ep, body_sha256=_digest([ep, cards, refs]), segments=cards, first_read=""))
    return {"schema": "humanoid-episode-read/v1", "episodes": result}


def episode_review_hashes(storyboard, queue):
    return {row["episode"]: row["body_sha256"] for row in episode_read_view(storyboard, queue)["episodes"]}


def first_read_note(row):
    note = row.get("first_read")
    if not isinstance(note, str) or len(note.strip().splitlines()) != 1:
        raise ValueError("first_read 需简述单读时真正看清或存疑的一拍")
    key = re.sub(r"[\W_]", "", note.casefold())
    if not key or re.fullmatch(r"(?:todo|pass|ok|待审|可用|审阅|审核|检查|一致|清晰|清楚|没有|问题|很好|已|单读|阅读|看过|通过|无误|合格|完成)+", key):
        raise ValueError("first_read 不能只写通过")
    return note.strip()


# Editorial suggestions appear only after the reviewer has documented the initial read.
# A scripted apparition or a visualized sound may be completely intentional.
ADVICE = (
    (r"(?:看见|望见|目睹)[^，。；！？\n]{0,10}(?:回响|脚步声|敲门声|回声)",
     "确认声源、听者与转头先后。确为可见的主观表现时核对触发和回到现场的位置。"),
    (r"舌尖[^，。；！？\n]{0,3}(?:闪过|掠过|亮起)[^，。；！？\n]{0,3}光",
     "核对原文是否要求可见光效，保留有依据的真实动作。"),
    (r"(?:逼近|伸手|探身)[^。！？\n]{0,28}(?:两人|对方)[^。！？\n]{0,12}(?:后退|躲开|避开|退开)",
     "核开镜距离、机位和动作方向，说明有无碰触及退到哪里。"),
    (r"(?:然后|再将|接着|随后|紧接着)[^。！？\n]{1,30}(?:然后|再将|接着|随后|紧接着)[^。！？\n]{1,30}(?:递给|交给|塞给|交到)",
     "核时窗与物件去向，逐人看谁先接稳，是否有遗漏或重复动作。"),
    (r"(?:递给|递到|塞给|交到|分给|递向|送到)[^，。；！？\n]{0,12}(?:两人|二人|两名|各自|、|和)[^，。；！？\n]{0,10}",
     "核实是一份共持还是分别交接，确认镜头容得下不同接收人的动作。"),
)


def open_context(first, current):
    if first.get("schema") != current["schema"] or not isinstance(first.get("episodes"), list):
        raise ValueError("先完成 first-read 再打开上下文")
    reviews, hints = [], []
    for saved, now in zip(first["episodes"], current["episodes"], strict=True):
        if any(saved.get(k) != now[k] for k in ("episode", "body_sha256", "segments")):
            raise ValueError(f"第{now['episode']}集独审正文、角色或上游依赖已变化")
        note = first_read_note(saved)
        reviews.append(dict(episode=now["episode"], body_sha256=now["body_sha256"], first_read=note,
                            issues=[], cut_evidence={}))
        for card in now["segments"]:
            station = re.search(r"(?m)^站位锁定[：:](.+)$", card["body"])
            for pair in TIMED_SHOT_PAIR.finditer(card["body"]):
                prose = instruction_prose(pair[4])
                if (int(pair[3]) == 1 and station and re.search(r"(?:站|停|守|在)[^，。；！？\n]{0,8}门外", station[1])
                        and re.search(r"(?:推|跨|迈|走|抬)[过出](?:了)?门槛", prose)):
                    hints.append(dict(episode=now["episode"], scene=card["scene"], occurrence=card["occurrence"],
                                      segment=card["segment"], shot=1, cue=station[1],
                                      advice="站位已有门外人物，首镜又过门槛。分清谁先出门、谁或什么仍在里面。"))
                for pattern, advice in ADVICE:
                    if cue := re.search(pattern, prose):
                        hints.append(dict(episode=now["episode"], scene=card["scene"], occurrence=card["occurrence"],
                                          segment=card["segment"], shot=int(pair[3]), cue=cue[0], advice=advice))
    return {"episode_reviews": reviews, "advisory": hints}
