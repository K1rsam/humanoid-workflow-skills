"""Read performed dialogue against its own words, preserving shot and edit context."""
from __future__ import annotations

import hashlib
from decimal import Decimal
import re
from itertools import groupby


OPEN = {"“": "”", "「": "」", "『": "』", "‘": "’", '"': '"'}
MARK = re.compile(r"@\[[^\]\n]+\]")
SCREEN = re.compile(r"(?:屏幕文字|屏幕内容|手机内容|UI文字|字样|印着|写着|显示着?|口型)[：:\s]*$")
SINGLE = re.compile(r"(?:纯净单人|净单人|单人|单人脸部)(?:近景|特写)|clean\s*single", re.I)
# These forms point to spoken characters, not a topic or general emotion.
WORD = r"[^\s，。；：、！？“”‘’「」『』\"@【】\[\]]{1,32}?"
QUOTED = r"[“‘「『\"]([^“”‘’「」『』\"\n]{1,40})[”’」』\"]"
WORD_LABEL = r"(?:这?(?:(?:[一二两三四五六七八九十\d]+|几)个?|个)?字|这?句(?:话)?)"
LITERAL_CUES = [
    re.compile(r"(?:重读|重念|强调|重音落[在到]|咬住|拖长|放慢)\s*" + QUOTED),
    re.compile(r"(?:说到|念到)\s*" + QUOTED + WORD_LABEL + r"?(?:时|的时候)"),
    re.compile(r"把\s*" + QUOTED + WORD_LABEL + r"?(?:咬重|念重|读重|重读|拖长)"),
    re.compile(r"(?:放慢|拖长|咬住)(" + WORD + r")的(?:末字|最后一个字|尾字)"),
    re.compile(r"(?:重音落[到在]|重读|重念)(" + WORD + r")(?:这?几个字上?|这?[两三四五六七八九十]个?字上?|二字上?)(?=$|[，。；：、])"),
]
TOPIC = re.compile(r"(?:说到|讲到|提到)(" + WORD + r")时(?:稍|才|再|便)?(?:放慢|压低|抬起|加重|放轻)(?:语速|尾音|问句尾音|声音)?")
GENERAL_LANDING = re.compile(r"(?:句|话|语|声)(?:首|头|中|尾|末)|(?:(?:最[前后]|[前后上下一二])(?:半句|一句|几个字)?)|"
                             r"(?:[这那上下一两]一?(?:个词|句台词|一句话|句话|句|半句))|(?:开|收)口|"
                             r"(?:她的|他的|对方的)?(?:问句|人名|名字|称呼|金额|称谓)|此处|这里|这儿")
NEGATED = re.compile(r"(?:不(?:再|要|用|必|应|宜)?|无需|避免|切忌|别|勿)\s*$")
TRAILING_CUE = re.compile(r"^(?:其中|句中|这句(?:话)?[，、]?)?(?:把[“‘「『\"]|重读|重念|强调|重音落|放慢|咬住|拖长|说到|讲到|提到)")
BARE_FRAME = re.compile(
    r"^(?:[^，。；：@]{1,40}@\[[^]]+SC\][，、]\s*)?"
    r"(?:同机位续拍|续拍|正面|侧面|眼平|平视|固定|摄影机取)*"
    r"(?:纯净单人|净单人|单人(?:脸部)?)(?:近景|特写)[中里，、。]?\s*"
    r"[\w·]{1,24}@\[[^]]+CH\](?P<cue>[^。！？；：，、]+)$"
)
ACTOR_FIRST_FRAME = re.compile(r"^[\w·]{1,24}@\[[^]]+CH\](?:纯净单人|净单人|单人)(?:近景|特写)"
                              r"[中里，、。]?\s*(?P<cue>[^。！？；：，、]+)$")
# Match a whole delivery instruction. An additional action, look, listener or held object makes it a different shot.
BARE_DELIVERY = re.compile(
    r"(?:到.+时压低尾音|放慢.+的末字|在.+处换一口气|说到.+时稍?放慢语速(?:接着说)?|"
    r"重音落[到在].+|把要紧的话说慢|压低(?:声音|嗓音|嗓子)|(?:轻声|低声|缓声|急声|小声|沉声|扬声)"
    r"(?:短答|回答|追问|反问|问道?|说道?|喊道?|叫出)?|起音压低)"
)
TIMES = re.compile(r"^(\d+(?:\.\d+)?)\s*[-–—~]\s*(\d+(?:\.\d+)?)\s*秒[：:]?$")
SHOT = re.compile(r"^镜头\s*(\d+)\s*[：:]\s*(.+)")
EPISODE = re.compile(r"^第\s*(\d+)\s*集(?:$|[ \t　：:《（(])")
SCENE = re.compile(r"^(?:原?场次?\s*[：:]?\s*)?(\d+[-－]\d+[A-Za-z]?)(?:$|[ \t　：:])")
FRAGMENT = re.compile(r"^片段\s*(\d+)(?:$|[ \t　：:])")
FORMAL_CARD = re.compile(r"^第(\d+)集\s*[|｜]\s*场(\d+-\d+)\s*[|｜]\s*片段(?:\2([A-Z]+)|(\d+))$")
FORMAL_DURATION = re.compile(r"^时长[：:]\s*(\d+(?:\.\d+)?)\s*秒$")


def normalized(text):
    return "".join(c for c in text.casefold() if c.isalnum())


def landing_matches(anchor, words, quoted):
    target = normalized(anchor)
    if not target or target in words:
        return True
    if quoted:
        return False
    # “末句我教你三字” and “退了与听了二字” locate real words without quoting one continuous phrase.
    target = re.sub(r"^(?:末句|起句|句首|句尾|开头|末尾|结尾|前半句|后半句)的?", "", target)
    if not target or target in words:
        return True
    parts = re.split(r"与|和|及", target)
    return len(parts) > 1 and all(part and part in words for part in parts)


def speech_turns(body):
    """Pair each spoken quotation with its own preceding direction, skipping embedded and display quotes."""
    stack = []
    start = previous_end = 0
    turns = []
    for i, char in enumerate(body):
        if stack and stack[-1] == char:
            stack.pop()
            if stack:
                continue
            lead = body[previous_end:start]
            speech = re.search(r"(?:[：:]|说道?|回答道?|喊道?|问道?|答道)\s*$", lead)
            if speech:
                if not SCREEN.search(lead):
                    turns.append((lead[:speech.start()], body[start + 1:i], i + 1))
                previous_end = i + 1
        elif char in OPEN:
            if not stack:
                start = i
            stack.append(OPEN[char])
    return turns


def word_findings(lead, words):
    # Cues are compared to this turn. They never match actors' quotations, preceding turns or image names.
    lead = MARK.sub("", lead).rstrip("。！？；， ").rsplit("。", 1)[-1]
    line = normalized(words)
    for rule in LITERAL_CUES:
        for match in rule.finditer(lead):
            anchor = match[1]
            quoted = match.start(1) and lead[match.start(1)-1] in OPEN
            if NEGATED.search(lead[:match.start()]) or (not quoted and GENERAL_LANDING.fullmatch(anchor)):
                continue
            if not landing_matches(anchor, line, quoted):
                yield "HUMANOID_CUE_WORD_MISMATCH", anchor, match[0]
    # An unquoted topic can be a valid paraphrase. Leave semantic adjudication to the independent read.
    for match in TOPIC.finditer(lead):
        anchor = match[1]
        if normalized(anchor) not in line and not GENERAL_LANDING.fullmatch(anchor) and not NEGATED.search(lead[:match.start()]):
            yield "HUMANOID_CUE_TOPIC_REVIEW", anchor, match[0]


def at(episode, scene, fragment, number, line):
    return dict(episode=episode, scene=scene, fragment=fragment, shot=number,
                line=line, end_line=line, location=f"第{episode}集/{scene}/片段{fragment}/镜头{number}")


def finding(code, first, last=None, *, key="", **details):
    suffix = "/" + hashlib.sha256(key.encode()).hexdigest()[:12] if key else ""
    return dict(first, code=code, id=f"{code}/{first['location']}{suffix}",
                **details) | {"end_line": (last or first)["line"]}


def inspect_dialogue_direction(text: str, *, extended=True, v240: bool = True) -> dict:
    """Hard errors require correction; grouped editorial leads need a decision from the actual scene."""
    from dialogue_beats import DialogueShot, add_dialogue_beats, timing

    errors, reviews, shots = [], [], []
    beat_rows = []
    clock = Decimal if extended else float
    episode, scene, fragment, span = 0, "", 0, None
    raw_execution = None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("#").strip().strip("*").strip()
        if match := FORMAL_CARD.fullmatch(line):
            episode, scene, fragment, span = int(match[1]), match[2], int(match[4] or 0), None
            for c in (match[3] or ""):
                fragment = fragment*26 + ord(c)-ord("A")+1
            raw_execution = False
        elif line.startswith("【剧本核对区"):
            raw_execution = False
        elif line.startswith("【Seedance直接执行区"):
            raw_execution = True
        elif match := EPISODE.match(line):
            episode, scene, fragment, span = int(match[1]), "", 0, None
            raw_execution = None
        elif raw_execution is False:
            continue
        elif raw_execution is True and (match := FORMAL_DURATION.fullmatch(line)):
            span = (clock(0), clock(match[1]))
        elif raw_execution is True and re.fullmatch(r"\d+-\d+[A-Z]+", line):
            continue  # The direct area repeats the card ID after its full heading.
        elif match := SCENE.match(line):
            scene, fragment, span = match[1].replace("－", "-"), 0, None
        elif match := FRAGMENT.match(line):
            fragment, span = int(match[1]), None
        elif match := TIMES.fullmatch(line):
            span = (clock(match[1]), clock(match[2]))
        elif match := SHOT.match(line):
            number, body = int(match[1]), match[2]
            pos = at(episode, scene, fragment, number, n)
            turns = speech_turns(body)
            seen = set()
            for turn, (lead, words, end) in enumerate(turns, 1):
                # A trailing performance note after the last quotation refers to the same turn.
                trailing = body[end:].lstrip("。！？ ，；") if turn == len(turns) else ""
                findings = list(word_findings(lead, words))
                if TRAILING_CUE.match(trailing):
                    findings.extend(word_findings(trailing, words))
                for code, anchor, cue in findings:
                    key = f"{turn}/{anchor}"
                    if (code, key) in seen:
                        continue
                    seen.add((code, key))
                    out = errors if code == "HUMANOID_CUE_WORD_MISMATCH" else reviews
                    out.append(finding(code, pos, key=key, anchor=anchor, cue=cue, dialogue=words))
            bare = False
            single = ""
            if len(turns) == 1:
                lead, _, end = turns[0]
                people = set(re.findall(r"@\[([^]]+CH)\]", lead))
                if SINGLE.search(lead) and len(people) == 1:
                    single = next(iter(people))
                frame = BARE_FRAME.fullmatch(lead) or ACTOR_FIRST_FRAME.fullmatch(lead)
                bare = bool(frame and BARE_DELIVERY.fullmatch(frame["cue"]) and
                            not body[end:].strip("。！？ \t"))
            if extended:
                beat_rows.append(DialogueShot(pos, body, turns, timing(span)))
            shots.append((pos, bare, single, span))
            span = None

    bare_total = sum(bare for _, bare, _, _ in shots)
    for _, scene_rows in groupby(shots, key=lambda r: (r[0]["episode"], r[0]["scene"])):
        rows = list(scene_rows)
        bare_positions = [pos for pos, bare, _, _ in rows if bare]
        # Nominate concentrations, not individual short replies. Decisions are scene-specific.
        if len(bare_positions) >= 3:
            reviews.append(finding("HUMANOID_DIALOGUE_SCAFFOLD_REVIEW", bare_positions[0], bare_positions[-1],
                                   shots=[p["location"] for p in bare_positions],
                                   shot_lines=[p["line"] for p in bare_positions], count=len(bare_positions)))
        for _, fragment_rows in groupby(rows, key=lambda r: r[0]["fragment"]):
            for short, run in groupby(fragment_rows, key=lambda r: bool(r[2] and r[3] and 0 < r[3][1]-r[3][0] <= 2.5)):
                cluster = list(run)
                same_actor_pair = len(cluster) == 2 and cluster[0][2] == cluster[1][2]
                if short and (len(cluster) >= 3 or same_actor_pair) and sum(row[1] for row in cluster) >= 2:
                    positions = [row[0] for row in cluster]
                    reviews.append(finding("HUMANOID_RAPID_SINGLE_RUN_REVIEW", positions[0], positions[-1],
                                           shots=[p["location"] for p in positions],
                                           shot_lines=[p["line"] for p in positions], count=len(positions)))
    literal_conflicts = len(errors)
    beat_metrics = add_dialogue_beats(beat_rows, finding, reviews, errors, v240=v240) if extended else {}
    return {"hard_errors": errors, "review_candidates": reviews, "metrics": {
        **beat_metrics, "shots": len(shots), "direction_only_singles": bare_total, "literal_conflicts": literal_conflicts,
        "review_groups": len(reviews)}}
