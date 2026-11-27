import re
from dataclasses import dataclass

HANDLE_BRACKET = re.compile(r'@\[(.+?)(CH|SC|PR|SE)\]')
HANDLE_PLAIN = re.compile(r'@([^\s@\[\]]+?)(CH|SC|PR|SE)(?=\s|$|[,，;；])')
TAG = re.compile(r'@\[[^\]]+\]')
RENDERED = re.compile(r'【(?:字幕|屏幕文字|手机内容)[：:][^】]*】')
PLACEHOLDER_AFTER = re.compile(r'^\x00P\d+\x00')

@dataclass(frozen=True)
class Asset:
    surface: str
    handle: str
    type: str

def parse_inventory(text):
    found = {}
    for m in HANDLE_BRACKET.finditer(text):
        body, typ = m.group(1), m.group(2)
        found[(body,typ)] = Asset(body, body+typ, typ)
    for m in HANDLE_PLAIN.finditer(text):
        body, typ = m.group(1), m.group(2)
        found[(body,typ)] = Asset(body, body+typ, typ)
    return list(found.values())

def bind_execution(text, registry):
    protected = {}
    def protect(m):
        key = f"\x00P{len(protected)}\x00"
        protected[key] = m.group(0)
        return key

    work = RENDERED.sub(protect, text)
    work = TAG.sub(protect, work)

    candidates = []
    for a in registry:
        for m in re.finditer(re.escape(a.surface), work):
            s,e = m.start(),m.end()
            # if an existing tag placeholder immediately follows the entity, it is already bound
            if PLACEHOLDER_AFTER.match(work[e:]):
                continue
            candidates.append((s,e,a))

    candidates.sort(key=lambda x: (x[0], -(x[1]-x[0])))
    chosen = []
    for c in candidates:
        s,e,a = c
        if any(not (e <= cs or s >= ce) for cs,ce,_ in chosen):
            continue
        chosen.append(c)

    for s,e,a in sorted(chosen, key=lambda x:x[0], reverse=True):
        work = work[:e] + f"@[{a.handle}]" + work[e:]

    for key,val in protected.items():
        work = work.replace(key,val)
    return work
