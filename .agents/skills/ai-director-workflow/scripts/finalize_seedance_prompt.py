#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
V2.19.9 Hard-Wired Seedance Prompt Finalizer

This is a REAL post-compiler, not a documentation-only rule.
It must be run on generated prompt files before delivery.

- Parses explicit asset handles from inventory text: @[林屿CH], @林屿CH, etc.
- Binds every explicit non-dialogue occurrence inside Seedance executable blocks.
- Keeps audit/source mapping unchanged.
- Protects dialogue content and rendered subtitle/screen text from asset tag
  insertion.
- Preserves the one allowed dialogue-owner tag form used for split-dialogue
  continuation: Speaker@[SpeakerCH]: continued verbatim dialogue.
- Enforces idempotency.
- Optionally validates/replaces aspect ratio inside executable prefix only.
- Exits non-zero if binding coverage < 100%.
"""
import argparse, re, sys, json
from dataclasses import dataclass, asdict
from pathlib import Path

from humanoid_prompt_quality import PREFIX_LINE, SHOT_LINE, explicit_shot_bindings_required, with_opening

BRACKET_HANDLE = re.compile(r'@\[(.+?)(CH|SC|PR|SE)\]')
PLAIN_HANDLE = re.compile(r'@([^\s@\[\],，;；]+?)(CH|SC|PR|SE)(?=\s|$|[,，;；])')
TAG_RE = re.compile(r'@\[[^\]]+\]')
EXEC_MARK_RE = re.compile(r'【Seedance直接执行区[^】]*】')
# Protect viewer-facing literal text.
RENDERED_BLOCK_RE = re.compile(r'【(?:字幕|屏幕文字|手机内容|屏幕内容|UI文字)[：:][^】]*】')
ASPECT_RE = re.compile(r'(?<!\d)(?:9\s*:\s*16\s*竖屏|16\s*:\s*9\s*横屏|9\s*:\s*16|16\s*:\s*9)(?!\d)')

@dataclass(frozen=True)
class Asset:
    surface: str
    handle: str
    typ: str
    source: str

def parse_inventory(text: str):
    found = {}
    for m in BRACKET_HANDLE.finditer(text):
        body, typ = m.group(1).strip(), m.group(2)
        if body:
            found[(body, typ)] = Asset(body, body+typ, typ, "BRACKET_EXPLICIT")
    for m in PLAIN_HANDLE.finditer(text):
        body, typ = m.group(1).strip(), m.group(2)
        if body:
            found[(body, typ)] = Asset(body, body+typ, typ, "PLAIN_EXPLICIT")
    return list(found.values())

def merge_spans(spans):
    merged=[]
    for start,end in sorted(spans):
        if start >= end:
            continue
        # Adjacent spans can have different ownership semantics (for example
        # one phone OV sentence immediately followed by tagged on-camera
        # narration). Keep touching spans separate; merge only real overlap.
        if not merged or start >= merged[-1][1]:
            merged.append([start,end])
        else:
            merged[-1][1]=max(merged[-1][1],end)
    return [(start,end) for start,end in merged]

def dialogue_end(line: str, content_start: int, registry=None):
    tail=line[content_start:]
    markers = r'镜头|摄影机|画面|说完|话落|话音落下|电话被挂断'
    if registry:
        # A tagged character immediately after sentence punctuation is raw
        # narration, not part of the spoken body.  Ending protection here keeps
        # narrative postfix bindings while dialogue words remain tag-free.
        markers += r'|[\u4e00-\u9fffA-Za-z0-9_]{1,32}@\[[^\]]+CH\]'
    marker=re.search(rf'(?<=[。！？…—])(?:{markers})', tail)
    return content_start + marker.start() if marker else len(line)

def dialogue_spans(line: str, registry):
    characters=sorted(
        {a.surface for a in registry if a.typ == 'CH'},
        key=lambda value:(-len(value),value),
    )
    spans=[]
    if characters:
        names='|'.join(re.escape(name) for name in characters)
        direct=re.compile(
            rf'(?:OV|VO|OS)?(?:{names})(?:@\[[^\]\n]+CH\])?'
            rf'(?:OV|VO|OS)?(?:（[^）\n]*）)?[：:]'
        )
        direct_match=direct.search(line)
        if direct_match:
            spans.append((direct_match.start(),dialogue_end(line,direct_match.end(),registry)))

    cue=re.compile(
        r'(?:说道|问道|喊道|答道|笑道|怒道|沉声道|低声道|厉声道|淡淡道|'
        r'说|问|喊|答|开口|冷笑|嗤笑|嘲讽|怒喝|语气[^：:\n]{0,16}|'
        r'声音[^：:\n]{0,16}|OS|OV|VO)[：:]'
    )
    cue_match=cue.search(line)
    if cue_match:
        # Only the literal body after the cue colon is protected. Character or
        # prop mentions in the visible action cue remain eligible for binding.
        spans.append((cue_match.end(),dialogue_end(line,cue_match.end(),registry)))

    screen_cue=re.search(
        r'^\s*(?:字幕|屏幕内容|手机内容|文件内容|大屏内容|系统通知)[：:]',
        line,
    )
    if screen_cue:
        spans.append((screen_cue.start(),len(line)))
    return merge_spans(spans)

def protect_dialogue(text: str, registry, store):
    protected_lines=[]
    for line in text.splitlines(keepends=True):
        core=line.rstrip('\r\n')
        ending=line[len(core):]
        spans=dialogue_spans(core,registry)
        for start,end in sorted(spans,reverse=True):
            key=f"\x00PROTECTED_{len(store)}\x00"
            protected = core[start:end]
            colon = re.search(r'[：:]', protected)
            if colon:
                owner = protected[:colon.end()]
                body = protected[colon.end():]
                # V2.19.9 narrow exception: a compiler-inserted split-dialogue
                # owner may keep its postfix CH tag. The spoken words after the
                # colon remain completely tag-free.
                owner_has_postfix_ch = bool(re.search(r'@\[[^\]]+CH\][^：:]*[：:]$', owner))
                if not owner_has_postfix_ch:
                    owner = TAG_RE.sub('', owner)
                store[key] = owner + TAG_RE.sub('', body)
            else:
                store[key] = TAG_RE.sub('', protected)
            core=core[:start]+key+core[end:]
        protected_lines.append(core+ending)
    return ''.join(protected_lines)

def protect_blocks(text: str, registry):
    store = {}
    def repl(m):
        key = f"\x00PROTECTED_{len(store)}\x00"
        store[key] = m.group(0)
        return key
    text = protect_dialogue(text, registry, store)
    # Protect the complete already-bound entity, not only its handle. Otherwise
    # a shorter registered name can be inserted inside a longer bound surface on
    # the second pass (e.g. 服务员 inside 服务员若干@[服务员若干CH]).
    for asset in sorted(registry, key=lambda item: (-len(item.surface), item.handle)):
        bound = re.compile(re.escape(asset.surface) + re.escape(f"@[{asset.handle}]"))
        text = bound.sub(repl, text)
    text = RENDERED_BLOCK_RE.sub(repl, text)
    text = TAG_RE.sub(repl, text)
    return text, store

def restore_blocks(text: str, store):
    for k,v in store.items():
        text = text.replace(k, v)
    return text

def bind_text(text: str, registry):
    work, protected = protect_blocks(text, registry)
    placeholder_re = re.compile(r'^\x00PROTECTED_\d+\x00')

    candidates = []
    for a in registry:
        for m in re.finditer(re.escape(a.surface), work):
            s,e = m.span()
            # If a protected tag placeholder immediately follows, this occurrence was already bound.
            if placeholder_re.match(work[e:]):
                continue
            candidates.append((s,e,a))

    # Earliest start, longest surface at same start.
    candidates.sort(key=lambda x: (x[0], -(x[1]-x[0]), x[2].handle))
    chosen = []
    for c in candidates:
        s,e,a = c
        if any(not (e <= cs or s >= ce) for cs,ce,_ in chosen):
            continue
        chosen.append(c)

    for s,e,a in sorted(chosen, key=lambda x: x[0], reverse=True):
        work = work[:e] + f"@[{a.handle}]" + work[e:]

    return restore_blocks(work, protected)

def split_exec_sections(text: str):
    matches = list(EXEC_MARK_RE.finditer(text))
    if not matches:
        return [(False, text)]
    parts=[]
    cursor=0
    for i,m in enumerate(matches):
        if m.start() > cursor:
            parts.append((False, text[cursor:m.end()]))
        else:
            parts.append((False, text[m.start():m.end()]))
        start=m.end()
        end=matches[i+1].start() if i+1<len(matches) else len(text)
        parts.append((True, text[start:end]))
        cursor=end
    return parts

def apply_aspect(exec_text: str, aspect: str|None):
    if not aspect:
        return exec_text
    normalized = aspect.replace(" ", "")
    if normalized in ("9:16","9:16竖屏"):
        desired="9:16竖屏"
    elif normalized in ("16:9","16:9横屏"):
        desired="16:9横屏"
    else:
        raise ValueError(f"unsupported aspect: {aspect}")
    # Replace any existing common aspect declaration in executable text.
    if ASPECT_RE.search(exec_text):
        return ASPECT_RE.sub(desired, exec_text)
    # If none exists, do not invent placement; QA validates external project contract separately.
    return exec_text

def strip_protected_for_count(text:str, registry):
    # Dialogue and viewer-facing rendered text are excluded from binding
    # expectations because the user requires those strings to remain clean.
    lines=[]
    for line in text.splitlines(keepends=True):
        core=line.rstrip('\r\n')
        ending=line[len(core):]
        for start,end in sorted(dialogue_spans(core,registry),reverse=True):
            core=core[:start]+core[end:]
        lines.append(core+ending)
    return RENDERED_BLOCK_RE.sub("", ''.join(lines))

def count_expected(exec_text: str, registry):
    # Remove tags first so already-bound occurrences count as expected surfaces.
    clean = TAG_RE.sub("", strip_protected_for_count(exec_text,registry))
    candidates=[]
    for a in registry:
        for m in re.finditer(re.escape(a.surface), clean):
            candidates.append((m.start(),m.end(),a))
    candidates.sort(key=lambda x:(x[0],-(x[1]-x[0]),x[2].handle))
    chosen=[]
    for c in candidates:
        s,e,a=c
        if any(not (e<=cs or s>=ce) for cs,ce,_ in chosen):
            continue
        chosen.append(c)
    return len(chosen)

def count_bound(exec_text: str, registry):
    text = strip_protected_for_count(exec_text,registry)
    total=0
    for a in registry:
        total += len(re.findall(re.escape(a.surface) + re.escape(f"@[{a.handle}]"), text))
    return total


def automatic_binding_scope(text: str, *, explicit_shots: bool) -> tuple[str, str]:
    """In Humanoid, shots carry explicit tags from the visible-asset plan."""
    first_shot = SHOT_LINE.search(text) if explicit_shots else None
    if first_shot:
        return text[:first_shot.start()], text[first_shot.start():]
    return text, ""


def find_ledger_bare_entities(exec_text: str, registry) -> list[dict]:
    """Independently check non-dialogue control ledgers for bare assets.

    This intentionally does not call ``dialogue_spans``.  A parser defect in
    dialogue protection must not be able to make both binding and its coverage
    audit agree on the same false PASS.
    """
    ledger_line = re.compile(
        r"^\s*(?:固定场景锚点|站位锁定|逐件道具锁定|开镜状态锚点)\s*[：:]"
    )
    issues = []
    for line_number, line in enumerate(exec_text.splitlines(), 1):
        if not ledger_line.match(line):
            continue
        residue = line
        for asset in sorted(registry, key=lambda item: (-len(item.surface), item.handle)):
            residue = residue.replace(f"{asset.surface}@[{asset.handle}]", "")
        residue = TAG_RE.sub("", residue)
        for asset in sorted(registry, key=lambda item: (-len(item.surface), item.handle)):
            if asset.surface and asset.surface in residue:
                issues.append({
                    "code": "ASSET_BINDING_LEDGER_BARE_ENTITY",
                    "line": line_number,
                    "surface": asset.surface,
                    "expected_handle": asset.handle,
                })
    return issues

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--inventory", required=True, help="text file containing explicit @ asset handles")
    ap.add_argument("--output", required=True)
    ap.add_argument("--aspect", default=None, help="current project aspect only: 9:16 or 16:9")
    ap.add_argument("--report", default=None)
    args=ap.parse_args()

    source=Path(args.input).read_text(encoding="utf-8")
    inventory_path=Path(args.inventory)
    inventory_text=inventory_path.read_text(encoding="utf-8")
    explicit_shots=explicit_shot_bindings_required(inventory_path.parent)
    registry=parse_inventory(inventory_text)
    if not registry:
        print("HARD FAIL EXPLICIT_ASSET_INVENTORY_NOT_PARSED: no CH/SC/PR/SE handles found", file=sys.stderr)
        return 21

    pieces=split_exec_sections(source)
    out=[]
    exec_after=[]
    bound_regions=[]
    for is_exec, chunk in pieces:
        if is_exec:
            chunk=apply_aspect(chunk,args.aspect)
            anchors, shots=automatic_binding_scope(chunk, explicit_shots=explicit_shots)
            anchors=bind_text(anchors,registry)
            anchors=PREFIX_LINE.sub(lambda match: match[1] + with_opening(match[2]), anchors, count=1)
            chunk=anchors+shots
            exec_after.append(chunk)
            bound_regions.append(anchors)
        out.append(chunk)
    result="".join(out)

    # If no explicit exec section exists, do not silently bind the entire document.
    if not exec_after:
        print("HARD FAIL ASSET_BINDING_PASS_SKIPPED: no Seedance executable block found", file=sys.stderr)
        return 22

    expected=sum(count_expected(x,registry) for x in bound_regions)
    bound=sum(count_bound(x,registry) for x in bound_regions)

    # Idempotency check
    twice=[]
    for is_exec, chunk in split_exec_sections(result):
        if is_exec:
            anchors, shots=automatic_binding_scope(chunk, explicit_shots=explicit_shots)
            chunk=bind_text(anchors,registry)+shots
        twice.append(chunk)
    if "".join(twice) != result:
        print("HARD FAIL ASSET_INLINE_BINDING_NOT_IDEMPOTENT", file=sys.stderr)
        return 23

    # Audit section contamination guard:
    # before first execution marker, there should be no inserted entity@[handle] from this registry.
    pre = result.split("【Seedance直接执行区",1)[0]
    for a in registry:
        if f"{a.surface}@[{a.handle}]" in pre:
            print(f"HARD FAIL ASSET_TAG_IN_AUDIT_SOURCE: {a.handle}", file=sys.stderr)
            return 24

    if expected != bound:
        print(f"HARD FAIL ASSET_BINDING_COVERAGE_BELOW_100: expected={expected} bound={bound}", file=sys.stderr)
        return 25

    ledger_issues = []
    for chunk in bound_regions:
        ledger_issues.extend(find_ledger_bare_entities(chunk, registry))
    if ledger_issues:
        print(
            "HARD FAIL ASSET_BINDING_LEDGER_BARE_ENTITY: "
            + json.dumps(ledger_issues[:20], ensure_ascii=False),
            file=sys.stderr,
        )
        return 27

    # Aspect validation only when current-project aspect is supplied.
    aspect_ok=True
    if args.aspect:
        desired="9:16" if args.aspect.replace(" ","").startswith("9:16") else "16:9"
        other="16:9" if desired=="9:16" else "9:16"
        exec_join="\n".join(exec_after)
        # After replacement, wrong aspect token in execution should not remain.
        if other in exec_join:
            aspect_ok=False
            print(f"HARD FAIL ASPECT_RATIO_CONFLICT: expected={desired}, found={other}", file=sys.stderr)
            return 26

    Path(args.output).write_text(result,encoding="utf-8")
    tag_coverage=1.0 if expected==bound else (bound/expected if expected else 1.0)
    report={
        "registry_count":len(registry),
        "registry":[asdict(x) for x in registry],
        "expected_occurrences":expected,
        "bound_occurrences":bound,
        # Backward-compatible alias; this is syntax binding only and must never
        # be interpreted as platform/file asset resolution.
        "binding_coverage":tag_coverage,
        "binding_coverage_domain":"TAG_SYNTAX",
        "tag_syntax_coverage":tag_coverage,
        "tag_syntax_coverage_scope":"PRE_SHOT_ANCHORS" if explicit_shots else "EXECUTION_ZONE",
        "resolved_asset_coverage":{
            "value":None,
            "status":"NOT_VALIDATED",
            "basis":"REQUIRES_PLATFORM_ASSET_ID_OR_REAL_FILE_EVIDENCE"
        },
        "aspect":args.aspect,
        "aspect_ok":aspect_ok,
        "postfix_binding":True,
        "dialogue_protection":True,
        "split_dialogue_owner_tag_supported":True,
        "ledger_bare_entity_count":0,
        "status":"PASS"
    }
    report_path=Path(args.report) if args.report else Path(args.output).with_suffix(Path(args.output).suffix+".asset_binding_report.json")
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
