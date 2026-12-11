"""Find visible handling of a registered prop whose reference is missing from this shot."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import re

from dialogue_direction import MARK, finding
from shot_evidence import PROP_TAG, QUOTES


# Only use a short noun after it can be tied to an actual PR. People often refer to a
# prop with a different surface name (e.g. the actor holds a 借据 registered as 交易文书).
NOUN = re.compile(
    r"钥匙串|钥匙|借据|借条|欠条|字据|单据|收据|房契|地契|合同|协议书|账本|账簿|存折|"
    r"证件|工作证|身份证|银行卡|名片|手机|录音笔|对讲机|印章|信封|通知书|车票|手表|怀表|"
    r"手帕|纸袋|布包|药瓶|药盒|饭盒|竹筐|篮子|茶杯|酒杯|水杯|地图|照片|相片|合影|玉佩|手提箱"
)
DECORATION = re.compile(r"(?:默认|折叠|展开|破损|完整|打开|闭合)?状态$")
SENTENCE = re.compile(r"[。；;！？!?\n]")
CLAUSE = re.compile(r"[^，,。；;！？!?\n]+")
SKIP = re.compile(
    r"想起|猜测|听说|提及|提到|谈[起及到]|说起|说要|(?:提醒|催促|示意|叫|让).{0,6}(?:去|拿|带|还)|"
    r"假如|如果|要是|打算|准备|正要|还要|想要|差点|本想|并未|尚未|还没|没有|没能|没[拿取递送放握碰接掏]|不曾|"
    r"不(?:再|去|肯|敢|愿|曾|伸手)|不要|别去|画外|只听|只闻|镜外|未入画|看不见|"
    r"藏.{0,8}(?:位置|地方)|(?:号码|编号|尺寸|价格|型号|牌子)(?:写|报|记)|"
    r"(?:看|等|听|让|叫|要)[他她](?:已|先|把|再|还|拿|取|握|接|收|掏|放)"
)
QUALIFIER = (r"(?:了|着|紧|稳|好|牢|住|自己(?:的)?|(?:手里|手中|桌上|桌边|柜台上|腰间)(?:的)?|那|这|一|两|"
             r"把|张|枚|串|块|本|支|部|份|只|封|旧|新|铜|铁|纸质|折好(?:的)?){0,6}")
BEFORE = re.compile(
    r"(?:拿起|拿出|拿着|拿稳|拿回|掏出|摸出|取出|取下|摘下|举起|亮出|捡起|拾起|"
    r"接过|接住|接稳|握紧|握住|握着|攥紧|攥住|捏住|捏着|拎起|拎着|提着|抽出|"
    r"提起|压住|按住|按亮|翻开|翻动|摊开|展开|对折|折好|递出|递回|递还|交还|放下|放回|收好)"
    + QUALIFIER + r"$"
)
AFTER = re.compile(
    r"^(?:轻轻|慢慢|重新|又|仍|先|紧紧)?(?:压平|压住|摁住|按住|按在|塞进|收进|递给|递到|交给|还给|"
    r"摊开|展开|合上|对折|折回|折了|折成|翻开|插进|插入|攥在|握在|捏在|放在|掏出)"
)
STORE = re.compile(
    r"(?:收回|收进|收入|塞进|揣进|揣回|藏进|藏入|塞回|锁进|锁回|放进|放回).{0,8}"
    r"(?:衣[兜袋]|口袋|里袋|内袋|包里|包内|袋里|柜[里中]|抽屉|盒[里内中])"
)
RELEASE = re.compile(r"松开|松手|放下|搁下|搁回|遗落|丢掉|摔碎|递给|递出|递走|送走|交还|交给|还给")
GIVEN_TO = re.compile(r"^(?:轻轻|当面)?(?:递给|交给|还给)")
RECEIVED = re.compile(r"(?:伸手|抬手|用?[左右双两]手|随即|才|牢牢)*(?:接稳|接住|接过|收下|接到手)(?:了)?")
DIFFERENT = re.compile(r"(?:另(?:外)?一|第二)[把张串份部支只本枚]|备用|替换用的")
NON_OBJECT = re.compile(r"^(?:号(?:码)?|孔|眼|壳|套|盒子外|的位置|的下落|的去向|的价钱)")
ACTOR_REF = re.compile(r"@\[([^\]]+CH)\]")
NEW_TIME = re.compile(r"多年[后前]|数日后|次日|次年|第二天|闪回|梦境|回忆画面")


@dataclass
class Observation:
    owner: str
    card: int
    scene_index: int
    pos: dict
    aliases: set


@lru_cache(maxsize=1024)
def named_aliases(ref):
    name = DECORATION.sub("", ref[:-2])
    nouns = {match[0] for match in NOUN.finditer(name) if match.end() == len(name)}
    return frozenset(nouns | {name}) - {""}


@lru_cache(maxsize=128)
def word_matcher(terms):
    return re.compile("|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)))


def owner_before(lead, actors):
    tagged = list(ACTOR_REF.finditer(lead))
    if tagged:
        tag = tagged[-1]
        before = MARK.sub("", lead[:tag.start()])
        name = next((name for name in actors if before.endswith(name)), tag[1])
        # A named recipient or observer does not prove whose hand is holding the object.
        if before.removesuffix(name).endswith(("给", "向", "替", "朝", "看向")):
            return ""
        return name
    names = [name for name in actors if name in lead]
    return names[0] if len(names) == 1 else ""


def physical_clauses(view, actors):
    # A named subject may continue an action over a comma. A new sentence,
    # another person or a reported action ends that attribution.
    clauses = list(CLAUSE.finditer(view))
    subject = ""
    for i, item in enumerate(clauses):
        if i and SENTENCE.search(view[clauses[i-1].end():item.start()]):
            subject = ""
        clause = item[0]
        plain = MARK.sub("", clause)
        if not plain or SKIP.search(plain) or DIFFERENT.search(plain):
            subject = ""
            continue
        following = MARK.sub("", clauses[i+1][0]) if i + 1 < len(clauses) else ""
        yield clause, plain, subject, following
        if ACTOR_REF.search(clause) or any(name in clause for name in actors):
            subject = owner_before(clause, actors)


def confirmed_recipient(tail, following, actors, aliases):
    giving = GIVEN_TO.match(tail)
    if not giving:
        return None
    recipient = tail[giving.end():].strip()
    if recipient not in actors or not following.startswith(recipient):
        return None
    rest = following[len(recipient):]
    take = RECEIVED.match(rest)
    if take:
        object_text = rest[take.end():].strip()
        if not object_text or object_text in aliases:
            return recipient
    return None


def term_map(catalog, history, view, bound):
    terms = defaultdict(set)
    for ref in catalog | history.keys() | bound:
        for term in named_aliases(ref):
            terms[term].add(ref)
        if ref in history:
            for term in history[ref].aliases:
                terms[term].add(ref)
    # An explicit visible surface (借据) can name the more general registered
    # reference (交易文书). No cross-scene guess based on dictionary synonyms.
    for match in PROP_TAG.finditer(view):
        left = view[max(0, match.start() - 12):match.start()]
        for noun in NOUN.finditer(left):
            if noun.end() == len(left):
                terms[noun[0]].add(match[1])
    return terms


def resolve_reference(options, catalog, bound, history, owner, actors, lead):
    # A tag for one character's prop must not hide a missing tag for another
    # character's visually similar prop in the same shot. Require evidence for both.
    bound_copies = options & bound
    if bound_copies:
        def known_holder(ref):
            observed = history.get(ref)
            if observed and observed.owner:
                return observed.owner
            return next((actor for actor in actors if ref.startswith(actor)), "")

        if not owner or any(known_holder(ref) in ("", owner) for ref in bound_copies):
            return None
        options = {ref for ref in options - bound_copies if known_holder(ref) == owner}
    matches = []
    for ref in options:
        observed = history.get(ref)
        if observed and observed.owner:
            if owner and owner != observed.owner:
                continue
            if owner == observed.owner:
                matches.append(ref)
                continue
        if ref not in catalog:
            continue
        known_owners = [actor for actor in actors if ref.startswith(actor)]
        if known_owners and owner not in known_owners:
            continue
        if lead.endswith(("自己的", "自家的")) and not known_owners:
            continue
        matches.append(ref)
    return matches[0] if len(matches) == 1 else None


def prop_continuity_hints(cards, text=""):
    """One grounded lead per missing prop per fragment. Never invent a binding."""
    from source_asset_bindings import scene_assets

    catalogs = scene_assets(text)
    history = {}
    results = []
    previous = None
    scene_index = 0
    for index, card in enumerate(cards):
        if previous is None or card.episode not in (previous.episode, previous.episode + 1):
            history = {}
        if previous is None or (card.episode, card.scene) != (previous.episode, previous.scene):
            scene_index += 1
        if NEW_TIME.search(card.lock):
            history = {}
        previous = card
        catalog = catalogs.get(card.scene, {}).get("PR", set()) - {"无PR"}
        history = {ref: obs for ref, obs in history.items()
                   if index - obs.card <= 2 and scene_index - obs.scene_index <= 1}
        actors = sorted(card.actors, key=len, reverse=True)
        reported = set()
        for pos, raw in card.shots:
            view = QUOTES.sub("", raw)
            bound = set(PROP_TAG.findall(view))
            terms = term_map(catalog, history, view, bound)
            if not terms:
                continue
            matcher = word_matcher(tuple(sorted(terms)))
            for clause, plain, subject, following in physical_clauses(view, actors):
                # Match outside asset tokens while retaining their positions for
                # explicit bindings and attribution to a person in this same clause.
                masked = MARK.sub(lambda m: " " * len(m[0]), clause)
                for mention in matcher.finditer(masked):
                    term = mention[0]
                    lead = MARK.sub("", clause[:mention.start()])
                    tail = MARK.sub("", clause[mention.end():])
                    if (NON_OBJECT.match(tail)
                            or not (BEFORE.search(lead) or AFTER.match(tail))):
                        continue
                    lead_raw = clause[:mention.start()]
                    owner = owner_before(lead_raw, actors)
                    if not owner and not ACTOR_REF.search(lead_raw):
                        owner = subject
                    tag = PROP_TAG.match(clause, mention.end())
                    if tag:
                        aliases = set(named_aliases(tag[1])) | {term}
                        history[tag[1]] = Observation(owner, index, scene_index, pos, aliases)
                        chosen = tag[1]
                    else:
                        already = terms[term] & bound
                        if len(already) == 1 and (STORE.search(plain) or RELEASE.search(plain)):
                            history.pop(next(iter(already)), None)
                        chosen = resolve_reference(terms[term], catalog, bound, history, owner, actors, lead)
                        if not chosen:
                            continue
                        if chosen not in reported:
                            obs = history.get(chosen)
                            basis = (f"此前{obs.pos['location']}使用了该图" if obs else "本场道具清单登记了该图")
                            results.append(finding("visible_prop_continuity", pos, key=chosen,
                                reference=chosen, cue=f"{basis}。核对“{term}”当镜由谁实际操作，确认同物时在动作旁引用。",
                                evidence=plain.strip(), shot_lines=[pos["line"]],
                                previous_line=obs.pos["line"] if obs else None))
                            reported.add(chosen)
                    if STORE.search(plain) or RELEASE.search(plain):
                        transferred = history.pop(chosen, None)
                        if transferred and (recipient := confirmed_recipient(tail, following, actors, transferred.aliases)):
                            history[chosen] = Observation(recipient, index, scene_index, pos, transferred.aliases)
    return results
