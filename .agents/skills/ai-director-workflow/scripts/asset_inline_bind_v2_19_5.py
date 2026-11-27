import re
from dataclasses import dataclass
from typing import List, Tuple

TAG_RE = re.compile(r'@\[[^\]]+\]')

@dataclass(frozen=True)
class Asset:
    canonical_name: str
    handle: str
    asset_type: str
    aliases: tuple = ()

def _tag_spans(text: str) -> List[Tuple[int,int]]:
    return [(m.start(), m.end()) for m in TAG_RE.finditer(text)]

def _inside(pos_start:int, pos_end:int, spans):
    return any(not (pos_end <= a or pos_start >= b) for a,b in spans)

def bind_execution(text: str, registry: List[Asset]) -> str:
    tag_spans = _tag_spans(text)
    candidates = []
    for asset in registry:
        surfaces = (asset.canonical_name, *asset.aliases)
        for surface in surfaces:
            if not surface:
                continue
            for m in re.finditer(re.escape(surface), text):
                a,b = m.start(),m.end()
                if _inside(a,b,tag_spans):
                    continue
                # already correctly tagged immediately after this occurrence
                correct = f"@[{asset.handle}]"
                if text[b:b+len(correct)] == correct:
                    continue
                candidates.append((a,b,surface,asset.handle))

    # Longest registered surface wins overlaps; then earliest position.
    candidates.sort(key=lambda x: (x[0], -(x[1]-x[0])))
    chosen=[]
    for c in candidates:
        a,b,_,_ = c
        if any(not (b <= ca or a >= cb) for ca,cb,_,_ in chosen):
            continue
        chosen.append(c)

    # insert from right to left
    out=text
    for a,b,surface,handle in sorted(chosen,key=lambda x:x[0],reverse=True):
        out = out[:b] + f"@[{handle}]" + out[b:]
    return out
