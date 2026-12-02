"""Review repeated staging directions against the visible environment and people in shot."""
import hashlib
import json
import re
from collections import defaultdict
from itertools import groupby

from dialogue_direction import finding
from shot_evidence import cards_in, has_spatial_anchor, visible


# Constant format/style belongs in every clip. Compare only clauses that purport
# to describe the changing set, its light, weather or ambient sound.
SET_DIRECTION = re.compile(
    r"光源|光向|光线|灯光|自然光|日光|月光|天光|窗光|烛光|光斑|逆光|侧光|晨光|阳光|"
    r"门窗|灯具|路灯|煤油灯|台灯|吊灯|窗外|灯下|雪地|雨幕|暮色|夜色|雾气|烛火|"
    r"环境音|环境声|现场远近|街(?:上|口|边)|屋(?:里|外)|庭院|室[内外]"
)
CONCRETE_ENV = re.compile(
    r"晨光|日光|斜阳|夕阳|天光|窗光|日头|夕照|月光|月色|夜色|暮色|光斑|灯影|烛光|"
    r"煤油灯|壁灯|路灯|台灯|吊灯|窗纸透|灯泡.{0,6}(?:亮|暗|闪)|灯光|暗影|背光|"
    r"阳光|光束|落日|晚霞|暮光|天色|天一黑|村灯|灯火|火苗|灯焰|透.{0,3}灯|黑得看不清|漆黑|熄(?:灯|灭)|昏黄|雪光|风雪|飘雪|雪雾|雨幕|雨声|风声|雷声|"
    r"(?:院门|屋门|木门|铁门|走廊|窗外|楼下|隔壁)[^。；，]{0,10}(?:响|敲|传来)|"
    r"鸟鸣|蝉鸣|虫鸣|犬吠|市声|车流声|窗外.{0,10}(?:鸣|响|刮|吹)"
)
MOVE_RISK = re.compile(r"交换位置|换了位置|调换位置|两人换位|二人换位|交叉换位|堵住去路|挤过人群|互相推搡|挡在两人中间|越轴|反打|反拍")
OVER_SHOULDER = re.compile(r"(?:越过|隔着|从)[^，。；]{1,12}肩(?:头|后|侧|膀|上)[^，。；]{0,12}(?:看|拍|望)")
BACK_FRAME = re.compile(r"只(?:看|拍|留|看得)?见(?:其|他|她|[一两]个|两人)?(?:背影|后脑勺?|后颈)|背对镜头|背影特写|背镜特写")
FACE_DETAIL = re.compile(r"嘴角(?:一抽|抽动|上扬|扬起|下垂|颤)|眉(?:头|心)(?:紧锁|皱|拧)|瞳孔(?:收缩|放大|颤)|眼眶(?:泛红|发红|含泪)|咬唇|抿(?:住|紧)?嘴")
REVEAL_FACE = re.compile(r"转(?:过|回)?(?:头|脸|身)|回头|回身|侧(?:过|转|偏)(?:脸|头)|绕到|反打|切[到至入回]|镜[中面里]|倒影|反射|屏幕|画外|不见|看不(?:见|清)|想象")
GROUP_FOCUS = re.compile(r"母女|父子|两人|二人|双方|对面的人")
CLAUSE = re.compile(r"[。，；！？、：:,\s]+")


def variable_prefix(prefix):
    return "，".join(s for s in CLAUSE.split(prefix) if SET_DIRECTION.search(s))


def lighting_context(card):
    time = card.tod
    if re.search(r"夜|凌晨|子夜", time):
        time = "夜"
    elif re.search(r"傍晚|黄昏|日落|薄暮", time):
        time = "暮"
    elif re.search(r"日|天|早|晨|上[午]|午|下[午]", time):
        time = "日"
    return time, card.interior


def shot_cue(card, raw):
    # Use actual words in the first shot so a reviewer can find the chosen set.
    view = visible(raw)
    for name in card.sets:
        if name in view:
            return name
    parts = [s for s in CLAUSE.split(view) if len(s) >= 2]
    return max(parts, key=len, default="")[:24]


def context_digest(cards):
    digest = hashlib.sha256()
    for card in cards:
        row = [card.episode, card.scene, card.fragment, card.tod, card.interior, sorted(card.sets.items()),
               card.sounds, card.lock, [(p["shot"], raw) for p, raw in card.shots]]
        digest.update(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
    return digest.hexdigest()


def prefix_reviews(cards):
    by_prefix = defaultdict(list)
    for card in cards:
        signature = variable_prefix(card.sounds)
        if signature:
            by_prefix[signature].append(card)
    counts = {"contextual_prefix_cards": sum(map(len, by_prefix.values())),
              "largest_repeated_prefix": max(map(len, by_prefix.values()), default=0),
              "repeated_prefix_without_scene_cue": 0}
    reviews = []
    # Neighbouring continuations inherit light already established at this time
    # and set. Do not demand another description in every speaking close-up.
    established = set()
    for _, span in groupby(cards, key=stage_identity):
        rows = list(span)
        if any(CONCRETE_ENV.search(c.lock) or
               any(CONCRETE_ENV.search(visible(raw)) for _, raw in c.shots) for c in rows):
            established.update(c.shots[0][0]["line"] for c in rows)
    for signature, group in by_prefix.items():
        if len(cards) < 20 or len(group) / len(cards) <= 0.8:
            continue
        contexts = {lighting_context(c) for c in group if c.tod and c.interior}
        if len(contexts) < 2 or len({(c.episode, c.scene) for c in group}) < 2:
            continue
        weak = defaultdict(list)
        for card in group:
            if card.shots[0][0]["line"] in established:
                continue
            if shot_cue(card, card.shots[0][1]):
                weak[lighting_context(card)].append(card)
        counts["repeated_prefix_without_scene_cue"] += sum(map(len, weak.values()))
        for state, rows in sorted(weak.items()):
            # A shared default is legitimate if the scene-specific body supplies the missing information.
            if len(rows) < 2:
                continue
            first, raw = rows[0].shots[0]
            scenes = list(dict.fromkeys(c.scene for c in rows))
            examples = scenes[:5]
            reviews.append(finding("scene_prefix_context", first, key=context_digest(rows), cue=shot_cue(rows[0], raw),
                                   evidence=f"{len(group)}/{len(cards)} 段共用场地指示「{signature[:75]}」。"
                                            f"{''.join(state)}的{len(rows)}段在镜文和站位行未检出对应照明或环境变化。"
                                            f"从{', '.join(examples)}核实当地可见条件，镜文已有依据可保留统一前缀。",
                                   count=len(rows), affected_scenes=scenes, affected_episodes=sorted({c.episode for c in rows}),
                                   sample_scenes=examples, shot_lines=[first["line"]]))
    return reviews, counts


def character_names(card, text):
    return {actor for actor in card.actors if actor in text}


def stage_identity(card):
    return card.episode, card.scene, card.tod, card.interior, card.sets


def placement_risk(card, i, views, previous_exit, next_entry):
    match = MOVE_RISK.search(views[i])
    if not match or len(card.actors) < 2 or has_spatial_anchor(card.lock, card.actors):
        return
    nearby = [views[i - 1] if i else previous_exit, views[i],
              views[i + 1] if i + 1 < len(views) else next_entry]
    if any(has_spatial_anchor(v, card.actors) or OVER_SHOULDER.search(v) for v in nearby):
        return
    if len(character_names(card, "。".join(nearby))) < 2 and not GROUP_FOCUS.search(views[i]):
        return
    return match[0]


def backface_cue(card, view):
    for frame in BACK_FRAME.finditer(view):
        before = view[:frame.start()].rsplit("。", 1)[-1]
        after = view[frame.end():].split("。", 1)[0].split("；", 1)[0][:35]
        detail = FACE_DETAIL.search(after)
        if not detail or REVEAL_FACE.search(before + frame[0] + after[:detail.end()]):
            continue
        between = after[:detail.start()]
        # Keep a second visible face and a genuine angle change out of this review.
        before_actors = character_names(card, before)
        after_actors = character_names(card, between)
        if ((before_actors and after_actors - before_actors) or len(after_actors) > 1 or
                re.search(r"另一人|另一个人|对方|身旁的人|前景的人|身后的人", between)):
            continue
        return detail[0]


def inspect_scene_context(text):
    cards = [c for c in cards_in(text) if c.shots]
    reviews, metrics = prefix_reviews(cards)
    groups = defaultdict(list)
    for card_index, card in enumerate(cards):
        views = [visible(raw) for _, raw in card.shots]
        previous_exit = (visible(cards[card_index - 1].shots[-1][1])
                         if card_index and stage_identity(card) == stage_identity(cards[card_index - 1]) else "")
        next_entry = (visible(cards[card_index + 1].shots[0][1])
                      if card_index + 1 < len(cards) and stage_identity(card) == stage_identity(cards[card_index + 1]) else "")
        for i, ((pos, _), view) in enumerate(zip(card.shots, views)):
            risk = placement_risk(card, i, views, previous_exit, next_entry)
            if risk:
                groups[card.episode, card.scene].append((pos, risk))
            if cue := backface_cue(card, view):
                reviews.append(finding("backface_detail", pos, cue=cue, shot_lines=[pos["line"]],
                                       evidence="背面镜位同时要求读取脸部细节，复看转身、可见反射、光学视点和人物归属。"))
    for hits in groups.values():
        first, cue = hits[0]
        reviews.append(finding("interaction_space", first, hits[-1][0], cue=cue, count=len(hits),
                               shot_lines=[p["line"] for p, _ in hits],
                               shots=[p["location"] for p, _ in hits],
                               evidence="多人换位、阻拦或反打时，站位与前后镜未检出可辨方位。核双方相对位置和观看方向。"))
    metrics.update(unplaced_interaction_shots=sum(map(len, groups.values())),
                   unplaced_interaction_scenes=len(groups),
                   backface_detail_shots=sum(r["code"] == "backface_detail" for r in reviews))
    return {"hard_errors": [], "review_candidates": reviews, "metrics": metrics}
