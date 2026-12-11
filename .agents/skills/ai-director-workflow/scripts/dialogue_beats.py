"""Review actual dialogue turns, their timing, performance and neighbouring shots."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
import re


MARK = re.compile(r"@\[[^]\n]+\]")
SLOT = re.compile(r"(?P<slow>放慢[^，。；：！？、@“”]{1,32}?的(?:末字|尾字|最后一个字))|"
                  r"(?P<breath>在[^，。；：！？、@“”]{1,32}?处换一口气)|"
                  r"(?P<tail>到[^，。；：！？、@“”]{1,32}?时压低尾音)|(?P<start>起音压低)")
SOFT = re.compile(r"起音压低|压低(?:尾音|声音|声线|嗓音)|轻声(?:短答|说|答)?|低声(?:短答|说|答)?")
LOUD = r"(?:大声(?:喊|吼|嚷)|高声(?:喊|叫)|大喊|大吼|高喊|怒吼|吼叫|高声呼喊)"
SOFT_VOICE = r"(?:低声(?:耳语|细语)|耳语|悄声耳语|压低声音|轻声(?:细语|耳语))"
SAME_MOMENT = r"(?:的同时|同时|并同时|且同时|又同时|同时还要|一边)"
COLLISION = re.compile(rf"(?:{LOUD})[，、]?\s*{SAME_MOMENT}(?:还|要)?(?:{SOFT_VOICE})|"
                       rf"(?:{SOFT_VOICE})[，、]?\s*{SAME_MOMENT}(?:还|要)?(?:{LOUD})")
PROJECTION = re.compile(LOUD + r"|喊声(?:从|传|冲)|冲[^，。；：]{1,8}喊|喊(?:给|向|出去|出声)|嚷(?:给|出去)|声嘶力竭")
TRANSITION = re.compile(r"(?:先|原本|方才|刚刚|先前|上一句)[^。；：]{0,22}(?:再|后|才|却|转|收|最后)|"
                        r"越(?:说|喊)越(?:小|轻)|(?:声音|声量|尾音|嗓音)(?:低|轻|小)下[去来]|"
                        r"(?:喊完|喊过|喊罢|先喊)[^。；：]{0,15}(?:才|转|又|随后)|(?:前半句|后半句)")
QUIET_PURPOSE = re.compile(r"耳边|贴耳|耳语|耳畔|怕.{0,8}听见|免得.{0,8}听见|只让.{1,10}听见|"
                           r"避开.{1,10}耳目|悄悄|不惊动|不让.{1,10}听见|咬着牙|咬紧牙")
FORCEFUL = re.compile(r"不许|住手|滚开|救命|别动|快跑|放开|闭嘴|让开|快来人")
CH = re.compile(r"@\[(?P<ref>[^]]+CH)\]")
CONTINUING = re.compile(r"(?:画外|画外音|电话那头|上一镜|前镜|上镜|上句|声桥|声音|原声|话音|台词|对白|声线)"
                        r"[^。；：]{0,12}?(?:接续|延续|续说|续接|仍在|接着|继续|未断|不断|跨镜|延进|传入)|"
                        r"(?:续上镜|承上镜|承接上一镜|跨镜续声|声桥续|接上句|画外续说|续上句)")
PREREQUISITE = re.compile(r"(?:从[^，。；：]{1,9})?(?:走出|出来|穿过|跑过|挤过|跨过|退到|冲进|赶到)[^，。；：]{0,6}"
                          r"(?:才(?:开口|说|问)|站稳|站定|坐定)|"
                          r"(?:站稳|坐稳|接稳|拿稳|放稳|推开[^，。；：]{0,5}门|走到[^，。；：]{1,8})[了后，、 ]{0,3}(?:这?才(?:开口|说|问|答)|再(?:开口|说|问))")
SERIAL_BEAT = re.compile(
    r"(?:说完|话毕|末字落下|话音落下|尾音落下)[后，、 ]{0,3}(?:这?才|再|便)?(?:转身|起身|走开|离去|塞进|收起|合上|挂断|推门|关门)|"
    r"(?:(?<!已经)(?:塞进|揣进|收进|装进|折好|叠好|锁好|合上|挂断|咽下|喝完|擦净)[^，。；：]{0,10}|(?:听清|辨清)[^，。；：]{0,8})"
    r"[后了，、 ]{0,3}(?:这?才(?:开口|说|问|答)|再(?:开口|说|问|答))"
)
COMPLETED_OBSERVATION = re.compile(r"(?:看清|看见|见到)[^，。；：]{0,12}已(?:经)?")
COACT = re.compile(r"边[^，。；：]{1,13}边(?:说|问|答|喊)|(?:同时|一面|一边)[^。；：]{0,12}(?:开口|问道|说道)")
ACTION = re.compile(r"递出|交到|接稳|托住|捧住|举杯|端(?:起|稳)|托盘|开门|推门|出门|进门|起身|落座|"
                    r"站起|迈步|退后|穿过|跨出|跨过|绕过|拦住|交还|收回|拉开|塞进|掀起|俯身|摊开|"
                    r"提起[^，。；：]{0,5}(?:袋子|箱子)|(?:指|递|放|握|举|拿|摔|掏)[^，。；：]{0,7}@\[[^]]+PR\]")
NEGATED = re.compile(r"别|并非|不再|不要|不能|没有|避免|而非")
WRITTEN = re.compile(r"屏幕(?:显示|文字)|字样|写着|无声(?:地)?(?:说|喊|念|口型)|比(?:出)?口型")


@dataclass
class DialogueShot:
    pos: dict
    body: str
    turns: list
    seconds: Decimal | None


def timing(span):
    if span and span[1] > span[0]:
        return span[1] - span[0]
    return None


def author_lead(lead):
    """Read instructions given to the last named subject, after the camera setup."""
    matches = list(CH.finditer(lead))
    return MARK.sub("", lead[matches[-1].end():] if matches else lead)


def speaker_signal(lead):
    matches = list(CH.finditer(lead))
    if not matches:
        return False
    speaker = matches[-1]
    # A loud instruction before a distinct addressee can belong to someone else.
    after = lead[speaker.end():]
    if PROJECTION.search(after):
        return True
    earlier = lead[:speaker.start()]
    cue = PROJECTION.search(earlier)
    if not cue:
        return False
    name = re.search(r"([\u4e00-\u9fff·]{1,12})$", earlier)
    # The outward call must name the same speaker in its own clause.
    words = earlier[max(0, cue.start()-14):cue.end()+13]
    if not name:
        return False
    ref = speaker["ref"]
    return any(ref.startswith(name[1][i:]) and name[1][i:] in words
               for i in range(len(name[1])-1))


def add_dialogue_beats(rows, finding, reviews, errors, *, v240: bool = True):
    """Add high-confidence scheduling leads and return literal occurrence counts."""
    dialogue_shots = slot_shots = soft_exclamations = subsecond_spoken = 0
    families = Counter()
    by_scene = defaultdict(list)
    long_previous = None
    for row in rows:
        pos, body, turns, seconds = row.pos, row.body, row.turns, row.seconds
        spoken = [(lead, words) for lead, words, _ in turns
                  if not WRITTEN.search(author_lead(lead)[-9:]) and any(c.isalnum() for c in words)]
        if not spoken:
            long_previous = None
            continue
        dialogue_shots += 1
        scene = pos["episode"], pos["scene"]
        slot_hits = {}
        soft_in_shot = False
        for lead, words in spoken:
            local = author_lead(lead)
            for hit in SLOT.finditer(local):
                if not NEGATED.search(local[max(0, hit.start()-3):hit.start()]):
                    slot_hits.setdefault(hit.lastgroup, hit[0])
            soft = SOFT.search(local)
            punctuation = "！" in words or "!" in words
            if soft and punctuation:
                soft_in_shot = True
            simultaneous = COLLISION.search(local)
            clause = re.split(r"[。；：]", local[:simultaneous.start()])[-1] if simultaneous else ""
            if (simultaneous and CH.search(lead)
                    and not re.search(r"听见|回想|复述|转述|假如|模仿别人", clause)
                    and not NEGATED.search(clause[-4:])):
                errors.append(finding("HUMANOID_SIMULTANEOUS_VOICE_CONFLICT", pos, key=words,
                                      cue=simultaneous[0], dialogue=words,
                                      evidence="同一声轮同时要求喊叫和耳语，核实当镜发声指令。"))
            elif soft and not NEGATED.search(local[max(0, soft.start()-3):soft.start()]) and not (
                    QUIET_PURPOSE.search(lead) or TRANSITION.search(lead)):
                projected = speaker_signal(lead)
                if projected or (punctuation and FORCEFUL.search(words)):
                    reviews.append(finding("voice_intensity", pos, key=words, cue=soft[0], dialogue=words,
                                           shot_lines=[pos["line"]], evidence="核实发声者、听众和声量转折。",
                                           projected_call=projected))
        if slot_hits:
            slot_shots += 1
            families.update(slot_hits.keys())
            by_scene[scene].append((pos, slot_hits))
        soft_exclamations += soft_in_shot

        lead, words = spoken[0]
        plain = MARK.sub("", lead)
        units = sum(c.isalnum() for _, speech in spoken for c in speech)
        # A carried voice can continue over a short reaction or insert without starting a new turn.
        carried = bool(CONTINUING.search(plain) or CONTINUING.search(body[turns[-1][2]:]))
        cue = words[:14]
        if seconds is not None and seconds < 1:
            subsecond_spoken += 1
            if not carried and (units >= 2 or PREREQUISITE.search(plain)):
                reviews.append(finding("sub_second_dialogue", pos, cue=cue, dialogue=words, shot_lines=[pos["line"]],
                                       seconds=float(seconds), spoken_chars=units,
                                       evidence="核开口、动作落点及尾字能否在本镜完成。"))
        prep = PREREQUISITE.search(author_lead(lead))
        flagged_window = False
        if (seconds is not None and seconds >= 1 and units >= 6 and prep and not carried and not COACT.search(plain)
                and units >= seconds * 4):
            reviews.append(finding("speech_window", pos, cue=prep[0], shot_lines=[pos["line"]],
                                   seconds=float(seconds), spoken_chars=units, dialogue=words,
                                   evidence="核先决动作从哪一帧完成，以及全句可用的真实声窗。"))
            flagged_window = True
        if v240 and not flagged_window and seconds is not None and seconds >= 1 and units >= 10 and not carried and not COACT.search(plain):
            full_non_quote = MARK.sub("", "。".join([*(l for l, _ in spoken), body[turns[-1][2]:]]))
            serial_hit = None if COMPLETED_OBSERVATION.search(full_non_quote) else SERIAL_BEAT.search(full_non_quote)
            turn_switches = max(0, len(spoken) - 1)
            if turn_switches >= 1 or serial_hit is not None:
                effective_sec = float(seconds) - 0.45 * turn_switches - (0.8 if serial_hit else 0.0)
                if effective_sec <= 0.6 or (units / effective_sec) > 6.8:
                    win_cue = serial_hit[0] if serial_hit else words[:14]
                    reviews.append(finding("speech_window", pos, cue=win_cue, shot_lines=[pos["line"]],
                                           seconds=float(seconds), effective_seconds=round(max(0.1, effective_sec), 2),
                                           turn_count=len(spoken), spoken_chars=units, dialogue=words,
                                           evidence="同镜多轮换人开口或串行先后动作挤占真实发声窗，核对换气与反应切点。"))

        if (seconds is None or seconds <= Decimal("7.5") or carried or len(spoken) != 1
                or ACTION.search(lead + body[turns[-1][2]:])):
            long_previous = None
            continue
        if (long_previous and (scene, pos["fragment"]) ==
                ((long_previous.pos["episode"], long_previous.pos["scene"]), long_previous.pos["fragment"])
                and pos["shot"] == long_previous.pos["shot"] + 1):
            first = long_previous
            # One pair represents both lines; never pair across fragment, intervening shot or action.
            reviews.append(finding("long_dialogue_pair", first.pos, pos, cue=first.turns[0][1][:14],
                                   shot_lines=[first.pos["line"], pos["line"]],
                                   shots=[first.pos["location"], pos["location"]],
                                   seconds=[float(first.seconds), float(seconds)],
                                   evidence="两镜各逾7.5秒；读语义转折和可见动作，再定是否换看听者。"))
            long_previous = None
        else:
            long_previous = row

    if dialogue_shots >= 40 and slot_shots * 100 > dialogue_shots * 15:
        # A wider family can cover the same concentration already nominated by the single-shot detector.
        # Keep the union of actual shots and ask the editor to review that scene once.
        scene_bare = {(i["episode"], i["scene"]): i for i in reviews
                      if i["code"] == "HUMANOID_DIALOGUE_SCAFFOLD_REVIEW"}
        lines = {r.pos["line"]: r for r in rows}
        replaced = set()
        selected = {scene: items for scene, items in by_scene.items() if len(items) >= 3}
        if not selected:
            # A script made of one-line scenes can repeat the same instruction throughout.
            # Use the most affected scene in each episode as a witness of the global pattern.
            by_episode = defaultdict(list)
            for scene, items in by_scene.items():
                by_episode[scene[0]].append((scene, items))
            selected = dict(max(options, key=lambda entry: len(entry[1])) for options in by_episode.values())
        for scene, positions in selected.items():
            first, hits = positions[0]
            cue = next(iter(hits.values()))
            shot_lines = {p["line"] for p, _ in positions}
            if scene in scene_bare:
                bare = scene_bare[scene]
                shot_lines.update(bare["shot_lines"])
                replaced.add(bare["id"])
                if bare["line"] < first["line"]:
                    first_row = lines[bare["line"]]
                    first = first_row.pos
                    cue = author_lead(first_row.turns[0][0]).strip("。；，、 ") or first_row.turns[0][1][:14]
            members = [lines[n].pos for n in sorted(shot_lines)]
            reviews.append(finding("delivery_pattern", first, members[-1], cue=cue,
                                   shot_lines=[p["line"] for p in members],
                                   shots=[p["location"] for p in members], count=len(members),
                                   patterns=dict(Counter(f for _, group in positions for f in group)),
                                   evidence="按场复读改变景别仍重复的演法，保留确有节拍依据者。"))
        reviews[:] = [i for i in reviews if i["id"] not in replaced]
    return dict(dialogue_shots=dialogue_shots, slot_pattern_shots=slot_shots, slot_patterns=dict(families),
                exclamatory_soft_shots=soft_exclamations, subsecond_dialogue_shots=subsecond_spoken)
