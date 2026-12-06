"""Evidence an editor can inspect in the actual rendered shots. These hints are advisory."""
from __future__ import annotations

import re

from dialogue_direction import finding
from shot_evidence import cards_in, visible
from prop_continuity_hints import prop_continuity_hints


# A wide view of a person can still show their hands. Look for a site-wide view
# and a request to make tiny physical lettering legible in that very shot.
SITE = r"(?:(?:整座|整个|整条|整片|全)(?:城[镇市]?|街道?|村[庄子]?|镇[子区]?|厂区|车站|广场|工地|山谷|港口)|(?:城市|街区|厂区|广场|村落|车站|工地|山谷|港口)全貌)"
WIDE = re.compile(r"(?:航拍|鸟瞰|俯[瞰拍]|高空远景|高位大全景|大远景)[^，。,；;]{0,14}?" + SITE
                  + r"|" + SITE + r"(?:的)?(?:高空远景|航拍全景|鸟瞰全景)")
SURFACE = r"(?:掌中|手中|手里|牌面|证件|工牌|通行证|借据|票根|收据|表盘|票面|纸条|铭牌|邮票|信封|戒圈)"
DETAIL = re.compile(SURFACE + r"[^，。,；;]{0,14}?(?:小(?:字|图)|细字|编号|签名|刻字|末位|最后一位|落款|刻度|姓氏|金额|字迹)")
READ = re.compile(r"读[得]?清|看[得]?清|拍[得]?清|辨[得]?清|清晰(?:可辨|可见|可读)|清楚可(?:辨|见|读)|逐字(?:可辨|可见|读出)|清楚地?呈现")
HIDDEN = re.compile(r"看不(?:见|清)|读不[出清]|辨不[出清]|(?:没能?|不(?:能|必|用|需|能让人)|无法|难以|未能)[^，。,；;]{0,6}(?:拍|读|辨|看)|(?:字迹|编号|小字)[^，。,；;]{0,4}(?:被挡|模糊|遮住)")
FOREGROUND_DETAIL = re.compile(r"(?:前景|近处|镜头前|贴近镜头)[^，。,；;]{0,18}" + SURFACE
                               + r"|" + SURFACE + r"[^，。,；;]{0,10}(?:在前景|在镜头前|贴近镜头|凑到镜头前)")
SCALE_MOVE = re.compile(r"(?:推近|降到|落到|俯冲到|跟至|一路跟到|连续推到|拉远|升到|升至)[^，。,；;]{0,16}"
                        r"(?:手边|手上|手中|掌中|跟前|面前|牌面|纸面|桌边|地面|近景|特写|高空|上空|远景)")
MEDIATED = re.compile(r"倒影|投影|画中画|照片(?:里|中|上)|(?:在|从|透过)(?:屏幕|监视器)|(?:屏幕|监视器)(?:上|中|里|显示)")


def scale_hint(view):
    wide = WIDE.search(view)
    if not wide or FOREGROUND_DETAIL.search(view) or SCALE_MOVE.search(view) or MEDIATED.search(view):
        return
    for sentence in re.split(r"[。；;！!？?]", view):
        detail = DETAIL.search(sentence)
        if not detail or not READ.search(sentence) or HIDDEN.search(sentence):
            continue
        # A character can read something the camera never has to resolve.
        if re.search(r"低头|垂眼|凑近|默读", sentence) and not re.search(r"镜头|画面|观众|清晰可辨|逐字可见", sentence):
            continue
        return wide[0], detail[0]


# Require the same discrete object, an observable response and a second written
# impact with an audible result. Everyday continuing room tone is irrelevant.
OBJECT = r"(?:钥匙(?:圈|串)?|硬币|铜钱|银元|杯盖|茶盖|瓶盖|瓷杯|茶杯|茶盏|汤匙|勺子|筷子|木珠|铁牌|铁盒|铁环|锁扣|印章|铜章)"
SOUND = r"(?:一响|响了一声|[叮当哐啪嗒]{1,3}(?:地)?一声|(?:的)?一声(?:脆响|轻响|闷响))"
ONSET = re.compile(r"(?P<prop>" + OBJECT + r")" + SOUND)
LAND = re.compile(r"(?P<prop>" + OBJECT + r")(?:[便才就往向把将又轻猛]|忽然|随即|径直){0,3}"
                  r"(?:落(?:到|在|进|地|上)|掉(?:到|在|进)|砸(?:到|在|上)|磕(?:上|到|在)|碰(?:上|到)|撞(?:上|到))")
IMPACT_SOUND = re.compile(r"(?:一声|发出|响起|响出|带出)[^，。,；;]{0,3}(?:脆响|轻响|闷响|金属声|碰响)|"
                          r"[叮当哐啪嗒]{1,3}(?:地)?一声|(?:轻|脆|一)响")
REACTION = re.compile(r"循声|回(?:过)?头|转(?:过)?头|抬(?:起)?(?:眼|头)|停(?:住|下手)|"
                      r"(?:目光|视线)(?:落|转|扫|移)|(?:看|望)(?:向|过去)|手一顿|猛一惊")
DISTINCT = re.compile(r"第二[下声次枚把]|第三[下声次]|两(?:声|下|次)|又响|再响|再次|接连|另(?:一|外)|"
                      r"回放|重放|重播|回忆|回声|余音|余响|尾音|声先入|声音先入|[^。]{0,4}音桥|同一声|接上(?:一|前)镜")
COUNTERFACTUAL = re.compile(r"若(?:是)?|假如|要是|万一|仿佛|好像|以为|想起|想象|担心|等着|还没|没有|没听见|并未|不会|不让|如果")
OTHER_SOURCE = re.compile(r"门[铃板]|电话|另一|窗外|隔壁|远处|从门外|在门外")


def sound_hint(first, following=""):
    for onset in ONSET.finditer(first):
        start = max(first.rfind(stop, 0, onset.start()) for stop in "。；！？") + 1
        if COUNTERFACTUAL.search(first[start:onset.start()]) or DISTINCT.search(first[start:onset.end()]):
            continue
        # Adjacent shots are also checked, but a quotation, title or effect in
        # another scene cannot supply the second half of the event.
        tail = first[onset.end():]
        sequence = tail + ("。" + following if following else "")
        for impact in LAND.finditer(sequence):
            if impact["prop"] != onset["prop"]:
                continue
            intervening = sequence[:impact.start()]
            if not REACTION.search(intervening) or DISTINCT.search(intervening):
                continue
            landing = re.split(r"[。；;！!？?]", sequence[impact.start():], 1)[0]
            noise = IMPACT_SOUND.search(landing, len(impact[0]))
            near = re.split(r"[，。,；;！!？?]", intervening)[-1][-12:]
            if not noise or COUNTERFACTUAL.search(near) or OTHER_SOURCE.search(landing[:noise.start()]):
                continue
            if DISTINCT.search(near + landing) or COUNTERFACTUAL.search(landing):
                continue
            return onset[0], landing[:noise.end()], impact.start() >= len(tail)


def inspect_craft_hints(text):
    """Use only actual execution prose and adjacent shots on the same set."""
    cards = [card for card in cards_in(text) if card.shots]
    hints = []
    previous = None
    for card in cards:
        scene_key = (card.episode, card.scene, card.tod, card.interior, card.sets)
        for pos, raw in card.shots:
            view = visible(raw)
            if scale := scale_hint(view):
                far, detail = scale
                hints.append(finding("camera_scale_detail", pos, cue=far, shot_lines=[pos["line"]],
                                     evidence=f"同镜写了「{far}」和「{detail}」。从这个机位能读清吗？核前景距离、连续运镜或切入细节的位置。"))
            if previous and previous[0] == scene_key:
                _, prior_pos, prior_view = previous
                pair = sound_hint(prior_view, view)
                if pair and pair[2]:
                    hints.append(sound_finding(prior_pos, pos, pair))
            heard = sound_hint(view)
            if heard:
                hints.append(sound_finding(pos, pos, heard))
            previous = (scene_key, pos, view)
    hints.extend(prop_continuity_hints(cards, text))
    return sorted(hints, key=lambda row: (row["line"], row["code"]))


def sound_finding(pos, last, match):
    first, later, _ = match
    return finding("sound_before_impact", pos, last, cue=first, shot_lines=sorted({pos["line"], last["line"]}),
                   evidence=f"「{first}」已有可见反应，后面又写「{later}」。核原文有几声，哪一下落物或碰触使人转头。")
