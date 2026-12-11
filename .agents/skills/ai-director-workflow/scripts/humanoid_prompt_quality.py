"""Shared Humanoid prompt opening and checks for explicit on-camera bindings."""
from __future__ import annotations

import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

from dialogue_direction import inspect_dialogue_direction
from shot_evidence import DECL, has_spatial_anchor, inspect_shot_evidence
from scene_context_review import inspect_scene_context
from shot_craft_hints import inspect_craft_hints


OPENING = "全程无BGM，无字幕。"
PREFIX_LINE = re.compile(r"(?m)^(前缀[：:])([^\r\n]*)")
POSITION_LOCK_LINE = re.compile(r"(?m)^(站位锁定[：:])([^\r\n]*)")
STATION_FRAMING = re.compile(r"摄影机(?!\s*(?:守|在|位于|置于|固定在))|dirty\s*OTS|clean\s*single|关系单人近景|过肩关系近景|中景|近景|全景", re.IGNORECASE)
SHOT_LINE = re.compile(r"(?m)^镜头[ \t]*(\d+)[ \t]*[：:][ \t]*([^\r\n]*)")
POSITION_PLACEHOLDER = re.compile(
    r"开镜位置待确认|剧本未指定左右|尚未入画（开镜位置待确认）|待确认|待补|TBD|TODO"
)
LITERAL_TEXT = (
    r'“[^”\r\n]*”|‘[^’\r\n]*’|「[^」\r\n]*」|『[^』\r\n]*』|"[^"\r\n]*"'
    r"|【(?:屏幕文字|屏幕内容|手机内容|UI文字)[：:][^】\r\n]*】"
)
VISUAL_TEXT_TOKEN = re.compile(
    r"@\[(?P<name>[^\[\]\r\n]+?)(?P<kind>CH|SC|PR|SE)\]"
    rf"|{LITERAL_TEXT}"
)
CATEGORY_PREFIX = re.compile(r"^(?:(?:角色|场景|道具)[-－—])+")
VAGUE_SHOT = {"同上", "接上", "延续", "继续", "略", "反应", "特写", "近景", "中景", "全景", "固定", "推进"}
UNNAMED_SUBJECT = re.compile(
    r"^(?:(?:\w{0,4}(?:景|特写)|固定机位|摄影机跟拍|镜头跟着|从[^，。：；\n]{1,16}(?:推镜|缓推|推进))"
    r"[，。：；、\s]+)*"
    r"(?:他们|她们|它们|他(?!人|乡|国|山|日|处|者)|她|它|此人|对方|两人)"
)
VOICE_ONLY = re.compile(
    r"^(?:画外(?:声|音)?|旁白|[^，。；：:\n]{1,24}(?:OS|VO|OV|[（(]画外[）)]|画外继续说|画外说))"
    r"\s*[：:，。]?\s*$",
    re.IGNORECASE,
)
CONFLICTING_SOUND_OR_CAPTIONS = re.compile(
    r"(?:^|[。；，;,\n])\s*(?:(?:BGM|背景音乐|配乐|字幕)[：:]"
    r"(?![ \t]*(?:无|关闭|禁用|不(?:添加|使用|生成)))"
    r"|(?:添加|加上|加入|配上|淡入|叠加)(?:轻柔的|低沉的|一段|一行|一组)?(?:BGM|背景音乐|配乐|字幕))",
    re.IGNORECASE,
)
META_DIRECTIVE_LEAK = re.compile(
    r"配上字幕|此处省略[0-9一二三四五六七八九十百千万]+字|后期(?:加|配)字幕|加特效字幕|切黑屏配字"
)
PHYSICAL_CONTRADICTION = re.compile(
    r"(?<!非)(?<!没)空手[^，。；！？\r\n]{0,6}(?:紧攥|攥着|攥紧|握着|握紧|拿着|拎着|捧着|托着|端着|举着|高举|持着|抓着|抓紧|提着)"
)
OPENING_STATE_CONFLICTS = [
    ("已关门/已合门与首镜入内/关门冲突", re.compile(r"已(?:经)?(?:关[上好严紧]?|合[上严]?|落锁)[^，。；\n]{0,8}门"), re.compile(r"(?:钻进|挤进|进圈|跨进|走进|才进|关上[^，。；\n]{0,6}门|合上[^，。；\n]{0,6}门)")),
    ("已落地/已下车与首镜跳下/下车冲突", re.compile(r"已(?:经)?(?:稳稳)?(?:落地|下车|跳下|翻身下马)"), re.compile(r"(?:跳下|翻身跳下|迈下|走下|扶着[^，。；\n]{0,6}下车|下后座|滑下车)")),
    ("已落座与首镜坐下冲突", re.compile(r"已(?:经)?(?:落座|坐定|坐好)"), re.compile(r"(?:拉椅坐下|缓缓坐下|一屁股坐下|刚要坐下)")),
    ("已推开门与首镜推门冲突", re.compile(r"已(?:经)?推开[^，。；\n]{0,6}门"), re.compile(r"(?:伸手推开|猛地推开|轻轻推开|刚推开)[^，。；\n]{0,6}门")),
    ("已拿起/掏出与首镜再掏出冲突", re.compile(r"已(?:经)?(?:拿出|掏出|递出)[^，。；\n]{0,8}"), re.compile(r"(?:从[^，。；\n]{0,6}(?:兜|袋|怀|包)里?(?:摸出|掏出|拿出))")),
]
SHOT_TIME_RANGE = re.compile(r"(?m)^(\d+(?:\.\d+)?)\s*[-–—~]\s*(\d+(?:\.\d+)?)\s*秒[：:]?\s*$")
TIMED_SHOT_PAIR = re.compile(
    r"(?m)^(\d+(?:\.\d+)?)\s*[-–—~]\s*(\d+(?:\.\d+)?)\s*秒[：:]?\s*\r?\n镜头[ \t]*(\d+)[ \t]*[：:][ \t]*([^\r\n]*)"
)
TOD_LINE = re.compile(r"(?m)^([^\r\n]{1,18}?)[ \t]+(内|外|内外)[ \t]*$")
SC_REF_PATTERN = re.compile(r"@\[([^\[\]\r\n]+?)SC\]")
NIGHT_TOD = re.compile(r"夜|深夜|半夜|子夜|凌晨|当晚|晚间|夜晚")
DAY_TOD = re.compile(r"^(?:日|白天|上午|中午|午后|正午|清晨|早晨|早|晨)")
DUSK_TOD = re.compile(r"傍晚|黄昏|日落|薄暮")
NIGHT_SC = re.compile(r"夜间|夜晚|深夜|雨夜|雪夜|暗夜|凌晨")
DAY_SC = re.compile(r"日间|白天|午后|上午|晨间|晴日|晌午")
DUSK_SC = re.compile(r"傍晚|黄昏|日落|薄暮|暮色")
NUMBER_TOKEN = re.compile(r"\d[\d,，]*(?:[.．]\d+)?")
# V2.31.0 gates
OS_SHOT = re.compile(r"（OS）|\(OS\)|\bOS[：:]|内心独白|心声|内心[^，。“]{0,4}[：:]")
OS_CLOSED = re.compile(r"闭口|不张嘴|嘴唇不动|双唇紧闭|抿着嘴|未开口|没有开口|唇未动|嘴未动")
OS_PAREN_RESIDUE = re.compile(r"（OS）[：:]|\(OS\)[：:]")
NON_VISUAL_HARD = re.compile(
    r"气味|香气|味道|飘香|药香|酒香|饭香|菜香|腥味|霉味|甘苦|伏笔|考校|提携|意味深长|心领神会|"
    r"运筹帷幄|胸有成竹|滴水不漏|老谋深算|暗藏玄机"
)
ABSTRACT_DEMEANOR = re.compile(r"沉稳|笃定|坦然|不卑不亢|不动声色|从容|郑重|欣慰|释然|深邃|老辣|温润|踏实厚重|饶有兴致|满眼欣赏")
COMPOSITE_ALIAS = re.compile(r"(?m)^([^\s@：:]{1,12})是@\[([^\]\r\n]*合板)CH\]")
COMPOSITE_POINTER = re.compile(r"左起第|右起第|居中|从左数|从右数")
OFFSCREEN_CONTINUATION = re.compile(r"画外[^“]{0,14}[：:]?“|(?:续说|续道|接着说)[^“]{0,4}[：:]?“")
PUNCHLINE_HINT = re.compile(r"！|最高|底价|成交|万|就这么定|我答应|签字|一言为定|滚|离婚|不卖|我不同意")
# V2.32.0 craft checks
DELIVERY_CUE = re.compile(
    r"重音|压低|拔高|发颤|颤声|声音发[虚紧颤哑抖]|哽|停顿|顿了顿|一字一顿|一字一句|放慢|加快|轻声|厉声|冷声|笑着|低声|沉声|急声|柔声|"
    r"扬声|嘟囔|喝道|吼|喊|叹|咬牙|尾音|语气|嗓音|嗓门|脱口|嗔|呢喃|喃喃|哑着|哑声|干笑|冷笑|嗤笑|闷声|小声|大声|高声|"
    r"慢悠悠|一口气|连声|嘀咕|气声|带着哭腔|拖长|字字|结巴|磕绊|急促|平稳|压着火|憋着|含笑|带笑|"
    r"平声|正色|淡淡|短促|干脆|不紧不慢|不疾不徐|话音(?:一顿|微顿|未落)|咽下|收住话头|抢在[^，。“]{0,8}前|"
    r"缓了口气|吸了口气|压住呼吸|(?:抬眼|直视|盯住|目光钉在|看向|望向|转向)[^，。“]{0,12}(?:开口|说道|问道|答道|追问|反问)|"
    r"停下[^，。“]{0,10}(?:才开口|才说|才道|才答)"
)
GHOST_SPEECH = re.compile(
    r"(?:开口|冷声|厉声|沉声|轻声|低声|追问|反问)(?:说道|问道|答道)|说话的(?:腔调|语气|声音)变了"
)
GHOST_SPEECH_EXEMPT = re.compile(
    r"无声|口型|默读|欲言又止|没(?:有)?(?:开口|说话|出声)|未(?:开口|出声)|闭口|不语|正要开口|刚要开口|刚欲开口|原声|画外(?:续|继续)"
)
TRANSITION_LEAD = re.compile(r"^(?:顺着|借着|随着|沿着)")
BACKFACE_FACE_CONFLICT = re.compile(r"(?:背对镜头|背影|背镜|只见后脑)[^。；]{0,20}(?:眼神|眼眶|嘴角|眉头|瞳孔|目光|咬唇|抿嘴|含泪)")
APPEARANCE_LEAK = re.compile(
    r"身穿|穿着|身着|一身[^，。]{0,6}(?:衣|装|袄|裙|服)|头戴|梳着|扎着(?:辫|马尾|头发)|鬓角花白|满头白发|乌黑(?:短发|长发|头发)|"
    r"皮肤白皙|黝黑|(?:碎花|藏青|深灰|浅灰|军绿|墨绿|卡其|米白|灰蓝)[^，。]{0,4}(?:衣|袄|裙|衫|夹克|外套|裤|棉服|工装)"
)
APPEARANCE_ACTION_OK = re.compile(r"脱|扣|系|解开|拉紧|整理|掖|卷起|撩|拽|扯|抖落|披上|换上|拍打|掸|打湿|浸透")
BEDROOM_SCENE = re.compile(r"卧室|卧房|炕|被窝|寝|睡房|洗漱|浴室")
SLEEPWEAR_STATE = re.compile(r"睡|居家|家居|浴|病|伤|内衣|睡袍")
SLOWMO_DOLLY = re.compile(r"慢放|慢动作|升格|子弹时间|推拉变焦|希区柯克变焦|滑动变焦")
ABSENT_ITEM_ACTION = {
    "帽": r"帽",
    "眼镜": r"眼镜|镜片|镜框",
    "围巾": r"围巾",
    "手表": r"手表|看表|表盘",
    "耳环": r"耳环|耳坠|耳钉",
    "胡子": r"胡子|胡茬|捋须",
    "辫子": r"辫",
}
RENDERED_TEXT_BEFORE = re.compile(r"(?:写着|印着|刻着|标着|写有|印有|刻有|显示着?|贴着|挂着|题着|招牌上|牌匾上|门头上?|横幅上?|屏幕文字|屏幕内容|手机内容|UI文字)[^，。；：:]{0,2}[：:]?\s*$")
RENDERED_TEXT_AFTER = re.compile(r"(?:字样|几个字|等字|的字)")


def shot_seconds(start: str, end: str) -> float:
    return float(Decimal(end) - Decimal(start))


def _spoken_number_length(token: str) -> int:
    """Approximate spoken length of an Arabic number (e.g. 350,000 -> 三十五万 ≈ 3-4)."""
    integer, _, decimal = token.replace("．", ".").partition(".")
    digits = re.sub(r"[^\d]", "", integer)
    if not digits:
        return 0
    if len(digits) <= 4 and not re.search(r"[,，]", integer):
        length = len(digits)  # years / short numbers are usually read digit by digit or with few units
    else:
        core = digits.rstrip("0") or "0"
        length = len(core) + (1 if len(core) < len(digits) else 0)
    decimal_digits = re.sub(r"[^\d]", "", decimal)
    if decimal_digits and decimal_digits.strip("0"):
        length += 1 + len(decimal_digits.rstrip("0"))
    return max(1, length)


def spoken_units(text: str) -> int:
    """Approximate units of a known spoken line, with the existing number reading policy."""
    words = NUMBER_TOKEN.sub("", text)
    return len(re.findall(r"[\u3400-\u9fffA-Za-z]", words)) + sum(
        _spoken_number_length(token) for token in NUMBER_TOKEN.findall(text)
    )


QUOTE_PAIRS = {"“": "”", "「": "」", "『": "』", '"': '"', '‘': '’'}
SILENT_QUOTE_BEFORE = re.compile(r"(?:无声(?:地)?(?:说|念|喊)(?:出)?|(?:做出?|比出?|用)(?:了|着)?口型(?:说|示意)?|重音落在)[：:，、\s]*$")
SILENT_QUOTE_AFTER = re.compile(r"^(?:的)?(?:无声)?口型")
NON_SPEECH_MARKUP = re.compile(r"@\[[^\[\]\r\n]+\]|【(?:屏幕文字|屏幕内容|手机内容|UI文字)[：:][^】\r\n]*】")


def count_spoken_chars(body: str) -> int:
    """Count spoken quotations, including nested quotes. Screen text and silent lips use visual time."""
    body = NON_SPEECH_MARKUP.sub("", body)
    stack = []
    start = 0
    count = 0
    for i, ch in enumerate(body):
        if stack and stack[-1] == ch:
            stack.pop()
            if not stack:
                before, after = body[max(0, start - 18):start], body[i + 1:i + 10]
                if (RENDERED_TEXT_BEFORE.search(before) or RENDERED_TEXT_AFTER.match(after)
                        or SILENT_QUOTE_BEFORE.search(before) or SILENT_QUOTE_AFTER.match(after)):
                    continue
                count += spoken_units(body[start + 1:i])
        elif ch in QUOTE_PAIRS:
            if not stack:
                start = i
            stack.append(QUOTE_PAIRS[ch])
    return count


def with_opening(prefix: str) -> str:
    return OPENING + prefix.strip().removeprefix(OPENING).lstrip()


def explicit_shot_bindings_required(state: Path) -> bool:
    path = state / "project_config.json"
    if not path.is_file():
        return False
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError("project_config.json 需要 JSON 对象")
    return config.get("humanoid_shot_binding_required") is True


def rewrite_visual_text(text: str, rewrite, *, preserve_tags: bool = True) -> str:
    """Apply a prose-only edit without changing quoted or rendered literal text."""
    parts = []
    cursor = 0
    for token in VISUAL_TEXT_TOKEN.finditer(text):
        if token["name"] is not None and not preserve_tags:
            continue
        parts.extend((rewrite(text[cursor:token.start()]), token[0]))
        cursor = token.end()
    parts.append(rewrite(text[cursor:]))
    return "".join(parts)


def without_literal_text(text: str) -> str:
    return VISUAL_TEXT_TOKEN.sub(lambda token: token[0] if token["name"] is not None else "", text)


def audit_prefix(prefix: str) -> list[dict]:
    value = prefix.strip()
    issues = []
    if not value.startswith(OPENING):
        issues.append({"code": "HUMANOID_PROMPT_OPENING_MISSING"})
    policy_text = without_literal_text(value.removeprefix(OPENING))
    if conflict := CONFLICTING_SOUND_OR_CAPTIONS.search(policy_text):
        issues.append({"code": "HUMANOID_PROMPT_AUDIO_CONFLICT", "detail": conflict[0].strip()})
    return issues


def audit_shot(body: str, expected: list[str] | None = None) -> list[dict]:
    """Audit a single shot without treating quoted words as visual bindings."""
    visible_refs = set()
    bare_refs = set()

    def remove_token(match: re.Match[str]) -> str:
        if match["kind"] in {"CH", "PR"}:
            reference = CATEGORY_PREFIX.sub("", match["name"]) + match["kind"]
            visible_refs.add(reference)
            preceding = body[match.start() - 1:match.start()]
            if not preceding or not (preceding.isalnum() or preceding in ")）》〉】"):
                bare_refs.add(reference)
        return ""

    prose = VISUAL_TEXT_TOKEN.sub(remove_token, body).lstrip(" ▲△")
    compact = "".join(char for char in prose if char.isalnum())
    issues = []
    if len(compact) < 2 or compact in VAGUE_SHOT or UNNAMED_SUBJECT.match(prose) or VOICE_ONLY.fullmatch(prose):
        issues.append({"code": "HUMANOID_SHOT_SUBJECT_UNCLEAR", "detail": body.strip()[:100]})
    if bare_refs:
        issues.append({"code": "HUMANOID_SHOT_BINDING_WITHOUT_NAME", "references": sorted(bare_refs)})
    if conflict := CONFLICTING_SOUND_OR_CAPTIONS.search(prose):
        issues.append({"code": "HUMANOID_PROMPT_AUDIO_CONFLICT", "detail": conflict[0].strip()})
    if meta := META_DIRECTIVE_LEAK.search(body):
        issues.append({"code": "HUMANOID_META_DIRECTIVE_LEAK", "detail": meta[0].strip()})
    if phys := PHYSICAL_CONTRADICTION.search(prose):
        issues.append({
            "code": "HUMANOID_PHYSICAL_CONTRADICTION",
            "detail": f"手部/物理描写自相矛盾：{phys[0]}（应改写为“空着的左手/另一只手”）",
        })
    if expected is not None:
        if not isinstance(expected, list) or any(
            not isinstance(ref, str) or not re.fullmatch(r"[^\[\]@\r\n]+(?:CH|PR)", ref)
            for ref in expected
        ):
            issues.append({"code": "HUMANOID_SHOT_BINDING_PLAN_INVALID"})
            return issues
        required = {CATEGORY_PREFIX.sub("", ref) for ref in expected}
        if required != visible_refs:
            issues.append({
                "code": "HUMANOID_SHOT_BINDING_MISMATCH",
                "missing": sorted(required - visible_refs),
                "unexpected": sorted(visible_refs - required),
            })
    return issues


def audit_position_lock(line: str) -> list[dict]:
    """Reject machine placeholders in 站位锁定 lines."""
    match = POSITION_LOCK_LINE.match(line.strip())
    if not match:
        return []
    body = match[2].strip()
    issues = []
    if not body:
        issues.append({"code": "HUMANOID_POSITION_LOCK_EMPTY"})
    elif hit := POSITION_PLACEHOLDER.search(body):
        issues.append({"code": "HUMANOID_POSITION_LOCK_PLACEHOLDER", "detail": hit[0]})
    return issues


def audit_time_of_day_mismatch(tod_text: str, fragment_body: str) -> list[dict]:
    """Catch strict day/night conflicts between fragment time-of-day header and bound SC asset."""
    tod = tod_text.strip()
    if not tod:
        return []
    sc_names = sorted(set(SC_REF_PATTERN.findall(fragment_body)))
    if not sc_names:
        return []
    issues = []
    is_night_tod = bool(NIGHT_TOD.search(tod)) and "傍晚" not in tod and "黄昏" not in tod
    is_day_tod = bool(DAY_TOD.search(tod)) and not NIGHT_TOD.search(tod)
    for sc in sc_names:
        if is_night_tod and DAY_SC.search(sc) and not NIGHT_SC.search(sc):
            issues.append({
                "code": "HUMANOID_SCENE_TIME_OF_DAY_MISMATCH",
                "time_of_day": tod,
                "scene_ref": f"{sc}SC",
                "detail": f"夜戏时段（{tod}）不得绑定日间场景图（{sc}SC），须用 i2i 锁拓扑分建夜景状态",
            })
        elif is_day_tod and NIGHT_SC.search(sc) and not DAY_SC.search(sc):
            issues.append({
                "code": "HUMANOID_SCENE_TIME_OF_DAY_MISMATCH",
                "time_of_day": tod,
                "scene_ref": f"{sc}SC",
                "detail": f"日戏时段（{tod}）不得绑定夜间场景图（{sc}SC），须用 i2i 锁拓扑分建日景状态",
            })
    return issues


def dusk_day_scene_reviews(tod_text: str, fragment_body: str) -> list[dict]:
    """Non-blocking review list: dusk/evening fragments that borrow a day-state scene image."""
    tod = tod_text.strip()
    if not tod or not DUSK_TOD.search(tod):
        return []
    reviews = []
    for sc in sorted(set(SC_REF_PATTERN.findall(fragment_body))):
        if DAY_SC.search(sc) and not DUSK_SC.search(sc) and not NIGHT_SC.search(sc):
            reviews.append({
                "code": "HUMANOID_DUSK_USES_DAY_SCENE_REVIEW",
                "time_of_day": tod,
                "scene_ref": f"{sc}SC",
                "detail": "傍晚/黄昏片段暂借日景图，优先补傍晚状态（i2i 锁拓扑）；保留时在制作记录写明理由",
            })
    return reviews


def collect_speech_rate_stats(fragment_texts: list[str]) -> dict:
    """Compute per-shot Chinese dialogue speech-rate metrics (chars/sec)."""
    rates_ge10: list[tuple[float, int, float, str]] = []
    rates_ge18: list[float] = []
    slow_review: list[tuple[float, str]] = []
    for fidx, frag in enumerate(fragment_texts, 1):
        for m in TIMED_SHOT_PAIR.finditer(frag):
            dur = shot_seconds(m[1], m[2])
            if dur <= 0:
                continue
            body = m[4]
            slen = count_spoken_chars(body)
            label = f"片段{fidx} 镜头{m[3]} ({slen}字/{dur}s={round(slen / dur, 2)}字/s): {body[:72]}"
            if slen >= 10:
                cps = slen / dur
                rates_ge10.append((cps, slen, dur, label))
            if slen >= 18:
                rates_ge18.append(slen / dur)
                if slen / dur < 4.0:
                    slow_review.append((round(slen / dur, 2), label))
    over_7 = [item for item in rates_ge10 if item[0] > 7.0]
    over_6_5 = [item for item in rates_ge10 if item[0] > 6.5]
    max_cps = max((item[0] for item in rates_ge10), default=0.0)
    avg_ge10 = round(sum(item[0] for item in rates_ge10) / len(rates_ge10), 2) if rates_ge10 else 0.0
    avg_ge18 = round(sum(rates_ge18) / len(rates_ge18), 2) if rates_ge18 else 0.0
    return {
        "dialogue_shots_ge10": len(rates_ge10),
        "dialogue_shots_ge18": len(rates_ge18),
        "avg_cps_ge10": avg_ge10,
        "avg_cps_ge18": avg_ge18,
        "max_cps": round(max_cps, 3),
        "over_7_cps_count": len(over_7),
        "over_6_5_cps_count": len(over_6_5),
        "over_6_5_cps_pct": round(100 * len(over_6_5) / max(len(rates_ge10), 1), 1),
        "over_7_samples": [item[3] for item in sorted(over_7, key=lambda x: -x[0])[:8]],
        "slow_review_count": len(slow_review),
        "slow_review_samples": [item[1] for item in sorted(slow_review)[:8]],
    }


def collect_v231_findings(fragment_texts: list[str]) -> dict:
    """Axis coverage, OS mouth cues, non-visual wording, shot density, composite speakers, punchline offscreen."""
    lock_count = anchored = 0
    os_missing, os_residue, nonvisual, dense_hard, dense_review, punch_review = [], [], [], [], [], []
    abstract_hits = 0
    shot_count = 0
    composite_speaker_frags: dict[tuple[str, str], set[int]] = {}
    composite_no_pointer = []
    for fidx, frag in enumerate(fragment_texts, 1):
        lock_lines = [m[2] for m in POSITION_LOCK_LINE.finditer(frag)]
        lock_count += bool(lock_lines)
        aliases = [m[1] for line in frag.splitlines() if (m := DECL.match(line.strip())) and m[3] == "CH"]
        anchored += any(has_spatial_anchor(line, aliases) for line in lock_lines)
        for res in OS_PAREN_RESIDUE.finditer(frag):
            os_residue.append(f"片段{fidx}: {frag[max(0, res.start() - 20):res.end() + 10]}")
        aliases = COMPOSITE_ALIAS.findall(frag)
        for alias, board in aliases:
            if re.search(re.escape(alias) + r"[^。“\r\n]{0,40}[：:]“", frag):
                composite_speaker_frags.setdefault((alias, board), set()).add(fidx)
                if not COMPOSITE_POINTER.search(frag):
                    composite_no_pointer.append(f"片段{fidx}: {alias}@[{board}CH]")
        for m in TIMED_SHOT_PAIR.finditer(frag):
            shot_count += 1
            dur = shot_seconds(m[1], m[2])
            body = m[4]
            prose = VISUAL_TEXT_TOKEN.sub(lambda t: t[0] if t["name"] is not None else "", body)
            label = f"片段{fidx} 镜头{m[3]} ({round(dur, 2)}s): {body[:70]}"
            if OS_SHOT.search(body) and not OS_CLOSED.search(body):
                os_missing.append(label)
            if hit := NON_VISUAL_HARD.search(prose):
                nonvisual.append(f"{hit[0]} | {label}")
            abstract_hits += len(ABSTRACT_DEMEANOR.findall(prose))
            names = set(re.findall(r"@\[([^\]\r\n]+?)CH\]", body))
            clauses = [c for c in re.split(r"[，；。]", re.sub(r"“[^”]*”", "", body)) if len(c) >= 4]
            if dur <= 4.0 and len(names) >= 4:
                dense_hard.append(f"{len(names)}人 | {label}")
            elif dur <= 4.0 and (len(clauses) >= 6 or (re.search(r"窗外|门外|屋外", prose) and re.search(r"屋内|屋里|室内", prose))):
                dense_review.append(label)
            if OFFSCREEN_CONTINUATION.search(body):
                quote = "".join(re.findall(r"“([^”]*)”", body))
                if PUNCHLINE_HINT.search(quote):
                    punch_review.append(label)
    recurring = {f"{a}@[{b}CH]": len(v) for (a, b), v in composite_speaker_frags.items() if len(v) >= 2}
    return {
        "axis_locks": lock_count,
        "axis_covered": anchored,
        "axis_coverage_pct": round(100 * anchored / max(len(fragment_texts), 1), 1),
        "os_missing_closed_mouth": os_missing,
        "os_paren_residue": os_residue,
        "non_visual_words": nonvisual,
        "abstract_per_100_shots": round(100 * abstract_hits / max(shot_count, 1), 1),
        "dense_hard": dense_hard,
        "dense_review": dense_review,
        "recurring_composite_speakers": recurring,
        "composite_speaker_no_pointer": composite_no_pointer,
        "punchline_offscreen_review": punch_review,
    }


def audit_visual_facts(fragment_texts: list[str], facts: dict) -> list[dict]:
    """Flag shots whose actions contradict reviewed image facts, e.g. 摘帽 for a character with no hat."""
    issues = []
    for fidx, frag in enumerate(fragment_texts, 1):
        for m in TIMED_SHOT_PAIR.finditer(frag):
            body = m[4]
            prose = re.sub(r"“[^”]*”", "", body)
            seen = set()
            for tag in re.finditer(r"@\[([^\[\]\r\n]+)\]", prose):
                ref = tag[1]
                fact = facts.get(ref)
                if not isinstance(fact, dict):
                    continue
                window = prose[tag.end():tag.end() + 36].partition("@[")[0]
                for item in fact.get("absent", []) or []:
                    key = (ref, item)
                    if key in seen or not re.search(ABSENT_ITEM_ACTION.get(item, re.escape(item)), window):
                        continue
                    seen.add(key)
                    issues.append({
                        "code": "HUMANOID_VISUAL_FACT_CONTRADICTION",
                        "reference": ref,
                        "absent_item": item,
                        "detail": f"片段{fidx} 镜头{m[3]}：实图无“{item}”，分镜却写了相关动作：{window[:30]}",
                    })
    return issues


def collect_v232_craft(fragment_texts: list[str]) -> dict:
    """Dialogue delivery cues, back-to-camera face conflicts, appearance leaks, wardrobe vs bedroom scenes, ghost speech."""
    dialogue_shots = 0
    with_delivery = 0
    missing_delivery, backface, leaks, wardrobe, ghost_speech = [], [], [], [], []
    for fidx, frag in enumerate(fragment_texts, 1):
        header = frag.split("片段正文：", 1)[0]
        sc_refs = SC_REF_PATTERN.findall(frag)
        if any(BEDROOM_SCENE.search(sc) for sc in sc_refs) and re.search(r"夜|晨|早|凌晨", header):
            for ch in sorted(set(re.findall(r"@\[([^\]\r\n]+?)CH\]", frag))):
                if not SLEEPWEAR_STATE.search(ch) and "合板" not in ch:
                    wardrobe.append(f"片段{fidx}: {ch}CH 在卧室夜晨场景未用居家/睡衣状态")
        for m in TIMED_SHOT_PAIR.finditer(frag):
            body = m[4]
            label = f"片段{fidx} 镜头{m[3]}: {body[:60]}"
            outside = re.sub(r"“[^”]*”", "", re.sub(r"@\[[^\]\r\n]+\]", "", body))
            spoken_n = count_spoken_chars(body)
            if spoken_n >= 4:
                dialogue_shots += 1
                if DELIVERY_CUE.search(outside):
                    with_delivery += 1
                elif len(missing_delivery) < 20:
                    missing_delivery.append(label)
            elif spoken_n == 0 and not re.search(LITERAL_TEXT, body):
                if GHOST_SPEECH.search(outside) and not GHOST_SPEECH_EXEMPT.search(outside):
                    ghost_speech.append(label)
            if BACKFACE_FACE_CONFLICT.search(outside):
                backface.append(label)
            for hit in APPEARANCE_LEAK.finditer(outside):
                ctx = outside[max(0, hit.start() - 6): hit.end() + 6]
                if not APPEARANCE_ACTION_OK.search(ctx):
                    leaks.append(f"{hit[0]} | {label}")
                    break
    return {
        "dialogue_shots": dialogue_shots,
        "delivery_coverage_pct": round(100 * with_delivery / max(dialogue_shots, 1), 1),
        "missing_delivery_samples": missing_delivery,
        "backface_face_conflicts": backface,
        "appearance_leaks": leaks,
        "wardrobe_scene_reviews": wardrobe,
        "ghost_speech_without_line": ghost_speech,
    }


def collect_runtime_and_season_stats(text: str) -> dict:
    """Compute full-MD duration, <5s fragments, and 180-250 min natural season-cutoff window."""
    total_sec = 0
    under_5s = []
    ep_cum = []
    ep_matches = list(re.finditer(r"(?ms)^第(\d+)集[ \t]*\r?$(.*?)(?=^第\d+集[ \t]*\r?$|\Z)", text))
    if ep_matches:
        for epm in ep_matches:
            ep = int(epm[1])
            ep_body = epm[2]
            ep_sec = 0
            cur_scene = f"{ep}-?"
            cur_frag = 0
            for raw in ep_body.splitlines():
                s = raw.strip()
                if re.fullmatch(r"\d+-\d+[A-Za-z]?", s):
                    cur_scene = s
                elif fm := re.fullmatch(r"片段(\d+)", s):
                    cur_frag = int(fm[1])
                elif dm := re.fullmatch(r"时长[：:]\s*(\d+)秒", s):
                    d = int(dm[1])
                    ep_sec += d
                    if d < 5:
                        under_5s.append(f"第{ep}集/{cur_scene}/片段{cur_frag} ({d}秒)")
            total_sec += ep_sec
            ep_cum.append((ep, total_sec, round(total_sec / 60.0, 2)))
    else:
        for idx, d_str in enumerate(re.findall(r"(?m)^时长[：:]\s*(\d+)秒[ \t]*\r?$", text), 1):
            d = int(d_str)
            total_sec += d
            if d < 5:
                under_5s.append(f"片段{idx} ({d}秒)")
    total_min = round(total_sec / 60.0, 2)
    cutoff_window = [
        {"episode": ep, "cumulative_seconds": sec, "cumulative_minutes": mins}
        for ep, sec, mins in ep_cum
        if 180.0 <= mins <= 250.0
    ] if total_min >= 180.0 else []
    return {
        "total_duration_seconds": total_sec,
        "total_duration_minutes": total_min,
        "under_5s_fragments_count": len(under_5s),
        "under_5s_fragments": under_5s,
        "season_cutoff_window_180_250m": cutoff_window,
    }


def collect_structure_reviews(text: str, cap: int = 30) -> dict:
    """Episode opening hook, slow-mo/dolly-zoom overuse per episode, mergeable adjacent fragments in one scene."""
    cold_opens, overuse, merge = [], [], []
    for epm in re.finditer(r"(?ms)^第(\d+)集\s*$(.*?)(?=^第\d+集\s*$|\Z)", text):
        ep, body = epm[1], epm[2]
        first = re.search(r"(?m)^镜头1[：:]([^\r\n]*)", body)
        if first and "CH]" not in first[1]:
            cold_opens.append(f"第{ep}集首镜无人物入画：{first[1][:50]}")
        n = len(SLOWMO_DOLLY.findall(re.sub(r"“[^”]*”", "", body)))
        if n > 1:
            overuse.append(f"第{ep}集慢放/推拉变焦 {n} 次")
        for scm in re.finditer(r"(?ms)^(\d+-\d+)\s*$(.*?)(?=^\d+-\d+\s*$|\Z)", body):
            durs = [int(x) for x in re.findall(r"(?m)^时长：(\d+)秒", scm[2])]
            for i, (a, b) in enumerate(zip(durs, durs[1:]), 1):
                if a + b <= cap:
                    merge.append(f"{scm[1]} 片段{i}+{i + 1} 合计 {a + b} 秒")
    return {"cold_open_without_character": cold_opens, "slowmo_dolly_overuse": overuse, "merge_candidates": merge}


def audit_document_quality(shot_bodies: list[str], fragment_texts: list[str]) -> list[dict]:
    """Document-level anti-boilerplate, sync-sound, pacing, and dialogue speech-rate quality gate."""
    issues = []
    if len(shot_bodies) >= 40:
        clauses: list[str] = []
        single_shot_hits: Counter[str] = Counter()
        for body in shot_bodies:
            prose = VISUAL_TEXT_TOKEN.sub("", body)
            seen_in_shot: set[str] = set()
            for part in re.split(r"[，。；！？、]+", prose):
                text = part.strip()
                if len(text) >= 5:
                    clauses.append(text)
                    seen_in_shot.add(text)
            for phrase in seen_in_shot:
                single_shot_hits[phrase] += 1
        if clauses:
            counts = Counter(clauses)
            top5 = counts.most_common(5)
            top5_share = sum(c for _, c in top5) / len(clauses)
            uniq_ratio = len(counts) / len(clauses)
            worst_phrase, worst_count = single_shot_hits.most_common(1)[0]
            if (worst_count / len(shot_bodies) > 0.10) or (uniq_ratio < 0.85) or (top5_share > 0.08):
                issues.append({
                    "code": "HUMANOID_TEMPLATE_BOILERPLATE_DETECTED",
                    "shots": len(shot_bodies),
                    "uniq_clause_ratio": round(uniq_ratio * 100, 1),
                    "top5_clause_share": round(top5_share * 100, 1),
                    "top_repeated": top5[:3],
                    "worst_shot_coverage": f"{worst_phrase} ({worst_count}/{len(shot_bodies)})",
                    "required": "uniq>=85%, top5<=8%, worst_shot<=10%",
                })
        visual_lens = [len(re.sub(r"\s+", "", VISUAL_TEXT_TOKEN.sub("", b))) for b in shot_bodies]
        avg_visual_chars = round(sum(visual_lens) / len(visual_lens), 1)
        if avg_visual_chars < 22.0:
            issues.append({
                "code": "HUMANOID_SHOT_VISUAL_TOO_THIN",
                "avg_visual_chars_per_shot": avg_visual_chars,
                "required_min": 22.0,
            })

    # Per-shot dialogue speech-rate hard ceiling applies even on small 5-10 ep chunks
    sr = collect_speech_rate_stats(fragment_texts)
    if sr["over_7_cps_count"] > 0:
        issues.append({
            "code": "HUMANOID_DIALOGUE_RATE_OVER_7_FORBIDDEN",
            "over_7_cps_count": sr["over_7_cps_count"],
            "max_cps": sr["max_cps"],
            "dialogue_shots_ge10": sr["dialogue_shots_ge10"],
            "samples": sr["over_7_samples"][:5],
            "detail": "对白语速严禁超过 7.0 字/秒（0 容忍）；长台词须按 6.0 字/秒基准拆分为 2–3 个 3–6 秒镜头（切听者反应/动作细节续说），禁止压秒赶词",
        })
    if sr["dialogue_shots_ge10"] >= 20 and sr["over_6_5_cps_pct"] > 10.0:
        issues.append({
            "code": "HUMANOID_DIALOGUE_RATE_HIGH_TAIL",
            "over_6_5_cps_pct": sr["over_6_5_cps_pct"],
            "required_max_pct": 10.0,
            "avg_cps_ge18": sr["avg_cps_ge18"],
            "detail": "对白语速偏快区间（>6.5 字/秒）占比超 10%，请回落至 6.0 字/秒中心带（5.2–6.4 字/秒）",
        })
    if sr["dialogue_shots_ge18"] >= 20 and sr["avg_cps_ge18"] < 4.6:
        issues.append({
            "code": "HUMANOID_DIALOGUE_RATE_TOO_SLOW",
            "avg_cps_ge18": sr["avg_cps_ge18"],
            "required_min_cps": 4.6,
            "detail": "主体对白均速过慢（<4.6 字/秒），请压缩无信息空等与冗余尾停，稳定向 6.0 字/秒靠拢",
        })

    if len(fragment_texts) >= 20:
        v = collect_v231_findings(fragment_texts)
        if v["abstract_per_100_shots"] > 6.0:
            issues.append({
                "code": "HUMANOID_ABSTRACT_DEMEANOR_DENSE",
                "abstract_per_100_shots": v["abstract_per_100_shots"],
                "required_max": 6.0,
                "detail": "沉稳、笃定、郑重等抽象神态词过密，改写为可见动作、视线落点和手部停顿",
            })
        if v["recurring_composite_speakers"]:
            issues.append({
                "code": "HUMANOID_RECURRING_SPEAKER_ON_COMPOSITE",
                "speakers": dict(list(v["recurring_composite_speakers"].items())[:10]),
                "detail": "跨 2 个及以上片段说话的角色须单独建人物图，不得继续借用群演合板",
            })
        craft = collect_v232_craft(fragment_texts)
        if craft["dialogue_shots"] >= 40 and craft["delivery_coverage_pct"] < 70.0:
            issues.append({
                "code": "HUMANOID_DIALOGUE_DELIVERY_SPARSE",
                "delivery_coverage_pct": craft["delivery_coverage_pct"],
                "required_min_pct": 70.0,
                "samples": craft["missing_delivery_samples"][:5],
                "detail": "有台词的镜头须写演法（重音落在哪个词、压低/拔高/发颤/停顿/放慢等声音状态）",
            })
    else:
        v = collect_v231_findings(fragment_texts)
    if v["os_missing_closed_mouth"] or v["os_paren_residue"]:
        issues.append({
            "code": "HUMANOID_OS_MOUTH_CUE_MISSING",
            "missing": v["os_missing_closed_mouth"][:5],
            "residue": v["os_paren_residue"][:5],
            "detail": "内心独白/OS 镜须写明闭口不张嘴，并清除“（OS）：”残留",
        })
    if v["non_visual_words"]:
        issues.append({
            "code": "HUMANOID_NON_VISUAL_WORDING",
            "count": len(v["non_visual_words"]),
            "samples": v["non_visual_words"][:5],
            "detail": "气味、味道及“伏笔/考校/意味深长”等拍不出来的描写须改为可见画面或删除",
        })
    if v["dense_hard"]:
        issues.append({
            "code": "HUMANOID_SHORT_SHOT_OVERCROWDED",
            "count": len(v["dense_hard"]),
            "samples": v["dense_hard"][:5],
            "detail": "≤4 秒镜头出现 ≥4 个具名人物，须拆镜或减少同框主体",
        })

    single_shot_long = 0
    shot_durs: list[float] = []
    for frag in fragment_texts:
        ranges = SHOT_TIME_RANGE.findall(frag)
        durs = [shot_seconds(a, b) for a, b in ranges if float(b) > float(a)]
        shot_durs.extend(durs)
        if len(durs) == 1 and durs[0] >= 12.0:
            single_shot_long += 1
    if single_shot_long > 0:
        issues.append({
            "code": "HUMANOID_SINGLE_SHOT_LONG_SEGMENT",
            "count": single_shot_long,
            "detail": "存在 ≥12 秒整段仅由单个静态镜头承担的呆镜片段，须按可见动作/反应切镜",
        })
    over_10s = sum(d > 10 for d in shot_durs)
    if over_10s:
        issues.append({
            "code": "HUMANOID_OVER_10S_SHOT_FORBIDDEN", "over_10s_shots": over_10s,
            "total_shots": len(shot_durs), "detail": "逐镜超过10秒，回到声画时间线选有信息变化的切点",
        })
    if len(shot_durs) >= 20:
        over_7s = sum(d > 7 for d in shot_durs)
        avg_shot_dur = sum(shot_durs) / len(shot_durs)
        if over_7s / len(shot_durs) > 0.15:
            issues.append({
                "code": "HUMANOID_OVER_7S_SHOTS_EXCESSIVE",
                "over_7s_shots": over_7s,
                "total_shots": len(shot_durs),
                "over_7s_pct": round(100 * over_7s / len(shot_durs), 1),
                "required_max_pct": 15.0,
            })
        if avg_shot_dur > 5.0:
            issues.append({
                "code": "HUMANOID_AVG_SHOT_TOO_LONG",
                "avg_shot_seconds": avg_shot_dur,
                "required_max_seconds": 5.0,
            })
    return issues


# Only gates that cannot be fixed without new images may be waived, each with a written reason.
WAIVABLE_CODES = {
    "HUMANOID_RECURRING_SPEAKER_ON_COMPOSITE": "未补单人图时沿用群演合板，正文须写明合板左起第几人",
    "HUMANOID_SCENE_TIME_OF_DAY_MISMATCH": "缺对应时辰场景图且本轮不改图，登记待补图",
}


def load_waivers(path: Path | None) -> dict:
    """Load {code: reason} waivers; reject non-waivable codes or empty reasons."""
    if path is None:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("豁免文件须为 {门禁代码: 原因} 的 JSON 对象")
    waivers = {}
    for code, reason in data.items():
        if code not in WAIVABLE_CODES:
            raise ValueError(f"{code} 不允许豁免；只可豁免需要补图才能解决的门禁：{sorted(WAIVABLE_CODES)}")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"{code} 豁免须写明原因")
        waivers[code] = reason.strip()
    return waivers


def apply_waivers(issues: list[dict], waivers: dict | None) -> tuple[list[dict], list[dict]]:
    """Split issues into (remaining, waived) using whitelisted waivers."""
    if not waivers:
        return issues, []
    remaining, waived = [], []
    for issue in issues:
        (waived if issue.get("code") in waivers else remaining).append(issue)
    return remaining, [{"code": w["code"], "reason": waivers[w["code"]]} for w in waived]


def audit_opening_state_conflict(lock_line: str, first_shot: str) -> list[dict]:
    """Detect obvious timeline inversions where 站位锁定 already states the result of shot 1."""
    match = POSITION_LOCK_LINE.match(lock_line.strip())
    if not match or not first_shot:
        return []
    lock_body = match[2]
    shot_prose = VISUAL_TEXT_TOKEN.sub("", first_shot)
    issues = []
    for label, lock_pat, shot_pat in OPENING_STATE_CONFLICTS:
        lm = lock_pat.search(lock_body)
        sm = shot_pat.search(shot_prose)
        if lm and sm:
            issues.append({
                "code": "HUMANOID_OPENING_STATE_TIMELINE_CONFLICT",
                "rule": label,
                "lock_hit": lm[0],
                "shot1_hit": sm[0],
            })
    return issues


def inspect_review_sources(text: str, *, v240: bool = True) -> dict:
    return {"dialogue": inspect_dialogue_direction(text, v240=v240),
            "shots": inspect_shot_evidence(text, v240=v240),
            "scene_context": inspect_scene_context(text)}


def review_details(text: str, scope=None) -> dict:
    # Always run global pattern checks before filtering the returned rows to an independent reader's batch.
    if scope is not None:
        available = {int(n) for n in re.findall(r"(?m)^第(\d+)集[ \t]*\r?$", text)}
        if not set(scope) <= available:
            raise ValueError("所选审阅集数超出输入分镜；请传完整定稿后按集筛选")
    reports = inspect_review_sources(text)

    def rows(key):
        return [item for report in reports.values() for item in report[key]
                if scope is None or item.get("episode") in scope]
    hard, candidates = rows("hard_errors"), rows("review_candidates")
    return {"status": "FAIL" if hard else "REVIEW_REQUIRED" if candidates else "PASS",
            "hard_errors": hard, "review_candidates": candidates,
            "craft_hints": [item for item in inspect_craft_hints(text)
                            if scope is None or item["episode"] in scope],
            "candidate_groups_by_code": dict(Counter(item["code"] for item in candidates))}


def episode_scope(value):
    import argparse
    if not re.fullmatch(r"[1-9]\d*(?:-[1-9]\d*)?", value):
        raise argparse.ArgumentTypeError("集数使用正整数或连续区间，如 6-10")
    first, last = (int(s) for s in (value.split("-", 1) if "-" in value else (value, value)))
    if last < first:
        raise argparse.ArgumentTypeError("结束集不能早于起始集")
    return range(first, last + 1)


def audit_markdown_file(path: Path, facts: dict | None = None, waivers: dict | None = None, cap: int = 30,
                        *, inspections=None) -> dict:
    """Standalone full-MD quality audit usable for chunks (5-10 eps) or full dramas."""
    text = path.read_text(encoding="utf-8-sig")
    frags = re.split(r"(?m)^片段\d+", text)[1:]
    shot_bodies: list[str] = []
    lock_placeholders: list[dict] = []
    opening_conflicts: list[dict] = []
    meta_leaks: list[dict] = []
    audio_conflicts: list[dict] = []
    physical_contradictions: list[dict] = []
    subject_issues: list[dict] = []
    tod_mismatches: list[dict] = []
    dusk_reviews: list[dict] = []

    for idx, frag in enumerate(frags, 1):
        lock_line = ""
        first_shot = ""
        header_split = frag.split("片段正文：", 1)
        frag_header = header_split[0] if len(header_split) == 2 else ""
        frag_body = header_split[1] if len(header_split) == 2 else frag
        if tod_m := TOD_LINE.search(frag_header):
            if errs := audit_time_of_day_mismatch(tod_m[1], frag_body):
                tod_mismatches.append({"fragment_index": idx, "issues": errs})
            if reviews := dusk_day_scene_reviews(tod_m[1], frag_body):
                dusk_reviews.append({"fragment_index": idx, "reviews": reviews})

        for raw_line in frag.splitlines():
            if POSITION_LOCK_LINE.match(raw_line.strip()):
                lock_line = raw_line.strip()
                if errs := audit_position_lock(lock_line):
                    lock_placeholders.append({"fragment_index": idx, "issues": errs})
            if prefix := PREFIX_LINE.match(raw_line.strip()):
                if errs := audit_prefix(prefix[2]):
                    audio_conflicts.append({"fragment_index": idx, "issues": errs})
            if shot := SHOT_LINE.match(raw_line.strip()):
                body = shot[2]
                shot_bodies.append(body)
                if not first_shot:
                    first_shot = body
                for err in audit_shot(body):
                    if err["code"] == "HUMANOID_META_DIRECTIVE_LEAK":
                        meta_leaks.append({"fragment_index": idx, "shot": shot[1], **err})
                    elif err["code"] == "HUMANOID_PROMPT_AUDIO_CONFLICT":
                        audio_conflicts.append({"fragment_index": idx, "shot": shot[1], **err})
                    elif err["code"] in {"HUMANOID_SHOT_SUBJECT_UNCLEAR", "HUMANOID_SHOT_BINDING_WITHOUT_NAME"}:
                        subject_issues.append({"fragment_index": idx, "shot": shot[1], **err})
                    elif err["code"] == "HUMANOID_PHYSICAL_CONTRADICTION":
                        physical_contradictions.append({"fragment_index": idx, "shot": shot[1], **err})
        if lock_line and first_shot:
            if errs := audit_opening_state_conflict(lock_line, first_shot):
                opening_conflicts.append({"fragment_index": idx, "issues": errs})

    inspections = inspect_review_sources(text) if inspections is None else inspections
    direction = inspections["dialogue"]
    doc_issues = audit_document_quality(shot_bodies, frags)
    for report in inspections.values():
        doc_issues.extend(report["hard_errors"])
    for idx, frag in enumerate(frags, 1):
        durations = re.findall(r"(?m)^时长[：:]\s*(\d+)秒[ \t]*\r?$", frag)
        if len(durations) != 1 or not 4 <= int(durations[0]) <= cap:
            doc_issues.append({"code": "HUMANOID_SEGMENT_DURATION_INVALID", "fragment_index": idx,
                               "duration": durations, "valid_range": [4, cap]})
    if not frags or not shot_bodies:
        doc_issues.append({"code": "HUMANOID_EMPTY_STORYBOARD"})
    if subject_issues:
        doc_issues.append({"code": "HUMANOID_SHOT_SUBJECT_ERRORS", "count": len(subject_issues),
                           "samples": subject_issues[:5]})
    v231 = collect_v231_findings(frags)
    craft = collect_v232_craft(frags)
    structure = collect_structure_reviews(text, cap)
    runtime_stats = collect_runtime_and_season_stats(text)
    transition_leads = sum(1 for b in shot_bodies if TRANSITION_LEAD.match(b.lstrip(" ▲△")))
    transition_lead_pct = round(100 * transition_leads / max(len(shot_bodies), 1), 1)
    fact_issues = audit_visual_facts(frags, facts) if facts else []
    if fact_issues:
        doc_issues.append({
            "code": "HUMANOID_VISUAL_FACT_CONTRADICTION",
            "count": len(fact_issues),
            "samples": fact_issues[:5],
            "detail": "实图与动作存在冲突。原稿明确的动作、归属和物态须保留并退图补出；只有导演添加的动作可按图调整。",
        })
    clauses = []
    for body in shot_bodies:
        prose = VISUAL_TEXT_TOKEN.sub("", body)
        for part in re.split(r"[，。；！？、]+", prose):
            t = part.strip()
            if len(t) >= 5:
                clauses.append(t)
    ctr = Counter(clauses)
    top5 = ctr.most_common(5)
    uniq_pct = round(100 * len(ctr) / max(len(clauses), 1), 2)
    top5_pct = round(100 * sum(c for _, c in top5) / max(len(clauses), 1), 2)
    evidence = inspections["shots"]
    snd_frags = evidence["metrics"]["specific_sound_fragments"]
    all_durs = [shot_seconds(a, b) for f in frags for a, b in SHOT_TIME_RANGE.findall(f) if float(b) > float(a)]
    over_10s = sum(1 for d in all_durs if d > 10.0)
    over_7s = sum(1 for d in all_durs if d > 7.0)
    avg_dur = round(sum(all_durs) / max(len(all_durs), 1), 2)
    avg_vis = round(sum(len(re.sub(r"\s+", "", VISUAL_TEXT_TOKEN.sub("", b))) for b in shot_bodies) / max(len(shot_bodies), 1), 1)
    sr = collect_speech_rate_stats(frags)

    doc_issues, waived = apply_waivers(doc_issues, waivers)
    if waivers and "HUMANOID_SCENE_TIME_OF_DAY_MISMATCH" in waivers and tod_mismatches:
        waived.append({"code": "HUMANOID_SCENE_TIME_OF_DAY_MISMATCH", "reason": waivers["HUMANOID_SCENE_TIME_OF_DAY_MISMATCH"],
                       "fragments": [t["fragment_index"] for t in tod_mismatches]})
        tod_blocking = []
    else:
        tod_blocking = tod_mismatches

    passed = not (
        lock_placeholders
        or meta_leaks
        or audio_conflicts
        or doc_issues
        or opening_conflicts
        or physical_contradictions
        or tod_blocking
    )
    counts = Counter(item["code"] for report in inspections.values() for item in report["review_candidates"])
    craft_hints = inspect_craft_hints(text)
    return {
        "status": "FAIL" if not passed else "REVIEW_REQUIRED" if counts else "PASS",
        "mechanical_status": "PASS" if passed else "FAIL",
        "independent_review": {"state": "REQUIRES_SIGNOFF" if counts else "NO_FLAGGED_GROUPS",
                               "candidate_groups": sum(counts.values()), "by_code": dict(counts)},
        "file": str(path),
        "waived": waived,
        "metrics": {
            "fragments": len(frags),
            "shots": len(shot_bodies),
            "total_duration_seconds": runtime_stats["total_duration_seconds"],
            "total_duration_minutes": runtime_stats["total_duration_minutes"],
            "under_5s_fragments": runtime_stats["under_5s_fragments_count"],
            "avg_shot_seconds": avg_dur,
            "over_10s_shots": over_10s,
            "over_7s_shots": over_7s,
            "over_7s_pct": round(100 * over_7s / max(len(all_durs), 1), 1),
            "avg_visual_chars_per_shot": avg_vis,
            "uniq_clause_ratio": uniq_pct,
            "top5_clause_share": top5_pct,
            "transition_lead_pct": transition_lead_pct,
            "sound_fragments": snd_frags,
            "sound_in_shots": evidence["metrics"]["sound_in_shots"],
            "specific_sound_in_prefix": evidence["metrics"]["specific_sound_in_prefix"],
            "sound_coverage_pct": round(100 * snd_frags / max(len(frags), 1), 1),
            "dialogue_shots_ge10": sr["dialogue_shots_ge10"],
            "avg_dialogue_cps_ge18": sr["avg_cps_ge18"],
            "max_dialogue_cps": sr["max_cps"],
            "over_7_cps_shots": sr["over_7_cps_count"],
            "over_6_5_cps_pct": sr["over_6_5_cps_pct"],
            "slow_review_shots": sr["slow_review_count"],
            "spatial_anchor_fragments": v231["axis_covered"],
            "spatial_anchor_detection_pct": v231["axis_coverage_pct"],
            "spatial_anchor_note": "站位行中可辨识人、物与地标关系的片段检出下限；按全段数计算，仅供抽读。",
            "abstract_per_100_shots": v231["abstract_per_100_shots"],
            "non_visual_word_hits": len(v231["non_visual_words"]),
            "os_missing_closed_mouth": len(v231["os_missing_closed_mouth"]),
            "short_shot_overcrowded": len(v231["dense_hard"]),
            "recurring_composite_speakers": len(v231["recurring_composite_speakers"]),
            "visual_fact_contradictions": len(fact_issues),
            "dialogue_delivery_coverage_pct": craft["delivery_coverage_pct"],
            "ghost_speech_without_line": len(craft["ghost_speech_without_line"]),
            "direction_only_singles": direction["metrics"]["direction_only_singles"],
            "literal_cue_conflicts": direction["metrics"]["literal_conflicts"],
            "simultaneous_voice_conflicts": sum(item["code"] == "HUMANOID_SIMULTANEOUS_VOICE_CONFLICT"
                                                for item in direction["hard_errors"]),
            "dialogue_patterns": {k: direction["metrics"][k] for k in
                                  ("slot_pattern_shots", "exclamatory_soft_shots", "subsecond_dialogue_shots")
                                  if k in direction["metrics"]},
        },
        "lock_placeholders_count": len(lock_placeholders),
        "opening_state_conflicts_count": len(opening_conflicts),
        "meta_directive_leaks_count": len(meta_leaks),
        "audio_conflicts_count": len(audio_conflicts),
        "physical_contradictions_count": len(physical_contradictions),
        "time_of_day_mismatches_count": len(tod_mismatches),
        "review_only": {
            "craft_hint_counts": dict(Counter(item["code"] for item in craft_hints)),
            "shot_evidence_candidates": evidence["metrics"]["candidate_counts"],
            "dialogue_direction_group_count": len(direction["review_candidates"]),
            "dusk_day_scene_reuse_count": len(dusk_reviews),
            "slow_dialogue_shots_count": sr["slow_review_count"],
            "punchline_offscreen_count": len(v231["punchline_offscreen_review"]),
            "dense_short_shot_review_count": len(v231["dense_review"]),
            "composite_speaker_without_pointer_count": len(v231["composite_speaker_no_pointer"]),
            "backface_face_conflict_count": len(craft["backface_face_conflicts"]),
            "appearance_leak_count": len(craft["appearance_leaks"]),
            "wardrobe_scene_review_count": len(craft["wardrobe_scene_reviews"]),
            "cold_open_without_character_count": len(structure["cold_open_without_character"]),
            "slowmo_dolly_overuse_count": len(structure["slowmo_dolly_overuse"]),
            "merge_candidate_count": len(structure["merge_candidates"]),
            "ghost_speech_without_line_count": len(craft["ghost_speech_without_line"]),
            "under_5s_fragments_count": runtime_stats["under_5s_fragments_count"],
            "low_sync_sound_coverage_warning": (
                f"具体同期声覆盖率偏低 ({round(100 * snd_frags / max(len(frags), 1), 1)}%)，请核查是否漏写具体动作/环境声源"
                if len(frags) >= 20 and (100 * snd_frags / max(len(frags), 1)) < 50.0 else None
            ),
            "transition_lead_monotony_warning": (
                f"以“顺着/借着/随着/沿着”起句镜头占比偏高 ({transition_lead_pct}%)，建议改用直接具名主语与客观机位"
                if len(shot_bodies) >= 20 and transition_lead_pct >= 40.0 else None
            ),
            "season_cutoff_window_180_250m": runtime_stats["season_cutoff_window_180_250m"],
            "note": "independent_review 列出须签收组。其他线索按原稿和前后镜抽读；机械审查与实际签收分别报告。",
        },
        "doc_issues": doc_issues,
        "samples": {
            "craft_hints": craft_hints[:5],
            "shot_evidence_candidates": evidence["review_candidates"][:5],
            "scene_context_candidates": inspections["scene_context"]["review_candidates"][:5],
            "dialogue_direction_groups": direction["review_candidates"][:5],
            "lock_placeholders": lock_placeholders[:5],
            "opening_state_conflicts": opening_conflicts[:5],
            "meta_directive_leaks": meta_leaks[:5],
            "audio_conflicts": audio_conflicts[:5],
            "physical_contradictions": physical_contradictions[:5],
            "time_of_day_mismatches": tod_mismatches[:5],
            "over_7_cps_shots": sr["over_7_samples"][:5],
            "dusk_day_scene_reviews": dusk_reviews[:5],
            "slow_dialogue_shots": sr["slow_review_samples"][:5],
            "punchline_offscreen": v231["punchline_offscreen_review"][:5],
            "dense_short_shot_review": v231["dense_review"][:5],
            "composite_speaker_without_pointer": v231["composite_speaker_no_pointer"][:5],
            "missing_delivery": craft["missing_delivery_samples"][:5],
            "backface_face_conflicts": craft["backface_face_conflicts"][:5],
            "appearance_leaks": craft["appearance_leaks"][:5],
            "wardrobe_scene_reviews": craft["wardrobe_scene_reviews"][:5],
            "cold_open_without_character": structure["cold_open_without_character"][:5],
            "slowmo_dolly_overuse": structure["slowmo_dolly_overuse"][:5],
            "merge_candidates": structure["merge_candidates"][:5],
            "ghost_speech_without_line": craft["ghost_speech_without_line"][:5],
            "under_5s_fragments": runtime_stats["under_5s_fragments"][:10],
        },
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Audit Humanoid storyboard MD prose & gate invariants.")
    parser.add_argument("markdown", type=Path, help="Path to storyboard MD (chunk or full series)")
    parser.add_argument("--cap", type=int, choices=range(4, 31), default=30, help="本项目单段上限，2.0 传 15；按实锁更低上限执行")
    parser.add_argument("--facts", type=Path, help="实图外观表 JSON：{\"角色名状态CH\": {\"absent\": [\"帽\", \"眼镜\"], \"summary\": \"...\"}}")
    parser.add_argument("--waivers", type=Path, help="门禁豁免 JSON：{\"HUMANOID_RECURRING_SPEAKER_ON_COMPOSITE\": \"原因\"}，仅限需补图才能解决的门禁")
    parser.add_argument("--direction-details", action="store_true", help="输出对白演法硬错、模板与连续短镜的完整复审名单")
    parser.add_argument("--shot-evidence-details", action="store_true", help="列出镜内时空、站位和声音的完整定位与复核依据")
    parser.add_argument("--review-details", action="store_true", help="完整稿的冻结候选、硬错与可选创作复看提示，可按批显示")
    parser.add_argument("--episodes", type=episode_scope, help="和 --review-details 配用，只显示本批，例如 6-10")
    args = parser.parse_args()
    if args.episodes is not None and not args.review_details:
        parser.error("--episodes 配合 --review-details，输入仍为完整分镜")
    if args.review_details:
        try:
            report = review_details(args.markdown.read_text(encoding="utf-8-sig"), args.episodes)
        except ValueError as error:
            parser.error(str(error))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(bool(report["hard_errors"]))
    if args.shot_evidence_details:
        report = inspect_shot_evidence(args.markdown.read_text(encoding="utf-8-sig"))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(bool(report["hard_errors"]))
    if args.direction_details:
        direction = inspect_dialogue_direction(args.markdown.read_text(encoding="utf-8-sig"))
        print(json.dumps(direction, ensure_ascii=False, indent=2))
        return int(bool(direction["hard_errors"]))
    facts = json.loads(args.facts.read_text(encoding="utf-8-sig")) if args.facts else None
    result = audit_markdown_file(args.markdown, facts, load_waivers(args.waivers), args.cap)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["mechanical_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
