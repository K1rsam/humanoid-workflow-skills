"""Locate ambiguous visible space, physical staging and story-dependent sound in actual shots."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from dialogue_direction import EPISODE, FORMAL_CARD, FRAGMENT, MARK, SCENE, SHOT, at, finding


DECL = re.compile(r"^([^@：:，。\n]{1,32}?)是\s*@\[([^\]\n]+?)(CH|SC)\]")
QUOTES = re.compile(r'“[^”]*”|「[^」]*」|『[^』]*』|‘[^’]*’|"[^"]*"|【(?:屏幕文字|屏幕内容|手机内容|UI文字)[：:][^】]*】')
TOD = re.compile(r"^([^\s]{1,10})\s+(内外|内|外)$")
THRESHOLD = re.compile(r"(?:门|槛|屋|院|车|窗)(?:槛|口|框|边)?(?:里|外|内)(?:侧)?")
TRANSFER = re.compile(r"递(?:给|过去|过来|过手)|交(?:给|到[^，。；]{1,8}手里)|接(?:过|到手)|塞(?:给|进[^，。；]{1,8}手里)|从[^，。；]{1,10}手(?:中|里)接")
OFFER = re.compile(r"递(?:给|过去|过来|过手|到|出|来)|交(?:给|到)|塞(?:给|进)|取出|掏出")
ACCEPT = re.compile(r"接过|接到手|接住|接稳|托住|捧住|收下|拿稳|从[^，。；]{1,10}手(?:中|里)接")
OBJECT_NOUN = re.compile(r"纸包|包裹|水杯|杯子|茶杯|瓷杯|酒杯|账本|信封|钥匙|竹筐|篮子|饭碗|纸袋|"
                         r"文件夹|报纸|合同|单据|手帕|药瓶")
PROP_TAG = re.compile(r"@\[([^\]]+PR)\]")
BRIDGE_BREAK = re.compile(r"闪回|转场|切至另|换个地方|转交|转递|换手|调包|夺走|抢走|落地|放回|放下|摔碎")
BLOCK = re.compile(r"堵住|横挡|挡住|遮住|拦住|隔开|截住")
HOLD = re.compile(r"(?:[左右双两]手|指尖|掌心|怀里|手里|手中|手心|手腕|拿稳|握住|握稳|捏住|托着|攥着|捧着|抱住|松手|脱手|放手)")
DEPTH = re.compile(r"画[左右]|前景|后景|背后|身后|身前|面前|之间|对面|隔着|迎面|同侧|另一侧|身侧|身旁|并排|横在|越过|背对|面对|"
                   r"(?:桌|椅|诊桌|柜台|门框|墙角|拐角|田埂|门槛)(?:前|后|边|上|旁|外|内)|肩挨着肩")
DOOR_CROSS = re.compile(r"(?:跨|迈|退|挤|撞|拖|赶|奔|走)(?:过|出|进)(?:了|这道)?(?:门槛|门口|屋门|门外|屋外|门内|院门|房门|车门)")
LOCATION_ACTION = re.compile(r"(?:站|坐|蹲|趴|躺|靠|倚|跪|躲)(?:在|到|着)|(?:跨|迈|走|奔|挤)(?:进|出|到)|守在|穿过|推门|探出")
TRANSMITTED = re.compile(r"屏幕(?:里|中|上|显示)|(?:手机|照片|画像|监控)(?:里|中|上)|画外音|内心独白|电话那头|隔窗(?:看|望)|透过[^，。；]{0,8}(?:玻璃|窗)|倒映|镜中映出")
# A counter is a possible set within a shop, a ward within a hospital, etc. One landmark is only
# suspicious alongside an undeclared actor in a physical action; declared location names work too.
SET_LANDMARKS = (
    ("柜台|药柜|收银台|货架", "商店|药房|药铺|店|超市|银行|柜台|商场|吧台|前台|酒馆|大厅"),
    ("病床|手术台|输液架", "医院|急诊|病房|手术|诊所|卫生院|医务"),
    ("讲台|黑板|课桌", "学校|教室|讲堂|教研|课堂|会议室"),
    ("灶台|灶膛|炉灶", "厨|灶|农家|饭馆|餐厅"),
    ("方向盘|驾驶座|副驾驶座", "车|驾驶|公路|路边|停车场"),
)
DAYLIGHT = re.compile(r"(?:正午|午后|清晨|晨间|白天)(?:的)?(?:阳光|日光|晨光|太阳|朝阳)")
NIGHTLIGHT = re.compile(r"(?:深夜|午夜|子夜|夜里)(?:的)?(?:月光|月色|夜色|星光)|星光满天")
MORNING_TOD = re.compile(r"^(?:早晨|清晨|晨|早)(?!晚)")
DUSK_TOD_HEAD = re.compile(r"傍晚|黄昏|日落|薄暮")
DUSKLIGHT = re.compile(r"(?:傍晚|黄昏)?(?:的)?(?:斜阳|夕阳|夕照|落日|晚霞|暮色|余晖)")
MORNINGLIGHT = re.compile(r"(?:清晨|晨间|破晓)?(?:的)?(?:晨光|朝阳|晨曦|朝霞)")
OFFSCREEN_UNSEEN_CH = re.compile(
    r"(?:(?:只听(?:见)?|听见|听到)(?:门外|屋外|窗外|帘外|墙外|楼下|走廊外|画外)"
    r"|(?:门外|屋外|窗外|帘外|墙外|楼下|走廊外)(?:传来|响起)"
    r"|(?:电话那头|听筒里|对讲机里|广播里|画外)(?:传来|响起)?)"
    r"[^，。；：“”\n]{0,12}?@\[([^\]]+CH)\]"
)
VISIBLE_THROUGH = re.compile(r"透过|隔窗(?:看见|望见|拍到)|门缝里(?:看见|露出)|屏幕(?:里|上|显示)|切(?:至|到)(?:门外|屋外|窗外)")
DAY = re.compile(r"^(?:日|昼|早晨|清晨|上午|正午|中午|午后|下午|白天)")
NIGHT = re.compile(r"夜|凌晨|子夜")
IMAGE_INSERT = re.compile(r"闪回|回切|插叙|回忆画面|记忆画面|切至|切入|切到")
OPTICAL = re.compile(r"(?:望远镜|夜视仪|瞄准镜|猫眼)(?:的)?(?:主观)?(?:视角|视野|镜中|中看)|"
                     r"(?:透过|从|通过)(?:[^，。；]{0,8})(?:望远镜|夜视仪|瞄准镜|猫眼)(?:中|里)?(?:望|看|观察)")
CUT_DESTINATION = re.compile(r"(?:切到|切回|转回|切至|换个地方[，、]?(?:来到|在|到)?|回到)"
                             r"(?P<destination>[^，。；：:、！？]{2,18})")
SITE_NAME = re.compile(r"(?:[\u4e00-\u9fff]{1,3}(?:家|宅)(?:院门|门口|院内|堂屋|院外)|"
                       r"村口|派出所|药房|药铺|急诊室|住院部|火车站|候车厅|学校门口|酒吧门口)")
TIME_ELAPSED = re.compile(r"(?:将近|足足|整整|约莫|约|已经|又)?(?:[一二两三四五六七八九十半数几\d]+个?(?:钟头|小时)|"
                          r"(?:半|一整|好几|[两三四五六七八九十\d]+)天)(?:的时间)?(?:过去|过后|之后|以后)")
TIME_RENDER = re.compile(r"延时(?:摄影|画面|镜头)|时钟(?:的)?指针飞转|(?:时间|日夜)蒙太奇|叠化|字幕提示")
DISPERSED = re.compile(r"(?:各自|各回各)(?:回家|返家|归家|家)")
ABSTRACT_GROUP = re.compile(r"生怕|唯恐|都怕|不敢让.{0,8}看见|一个个都担心")
SOUND = re.compile(
    r"(?:脚步|鞋底|风|雨|铃|钟|敲门|拍门|叫喊|喊|尖叫|撞击|碰撞|开门|关门|引擎|发动机|汽笛|"
    r"喇叭|喧闹|争吵|哭|咳嗽|喘息|呼吸|衣料|布裂|水流|流水|枪|雷|掌|马蹄|键盘|轮轨)声|"
    r"轻响|闷响|脆响|巨响|爆响|短响|木响|水响|低响|作响|响起|撞响|敲响|摔响|碰响|"
    r"鼓点|谈笑声?|大喊|尖叫|呼喊|吵嚷|敲击声|纸声|发出[^，。；]{0,6}响声|"
    r"咔[哒嗒嚓]|哐[当啷]|叮[当咚铃]|噼啪|啪嗒|扑通|吱呀|吱嘎|窸窣|淅沥|沙沙|砰(?:的)?一声|"
    r"蝉鸣|虫鸣|犬吠|狗吠|汽笛|鸣笛|呼哨|风啸|轰鸣|敲(?:了[一两三几]下|门)|拍(?:响|门)"
)
HEARING = re.compile(r"循(?:着)?声|闻声|应声(?:回头|转身|望去|抬头)|听到(?:这|那|了)?(?:声|响|动静)|"
                     r"听见(?:了|一阵|一声|有)?(?:声|响|动静)|(?:听|辨)(?:清|出)?声(?:音|响)从|"
                     r"(?:被|让)(?:这|那|一阵)?(?:声音|响动|动静)(?:惊|吓)|侧耳(?:去听|辨认|分辨)|被惊动")
SILENCE = re.compile(r"寂静|无声|静默|没有(?:半点|一点|任何)?(?:声|动静)|听不(?:见|清)|听不到|(?:故意|暂时)?(?:声源不明|听不出来源)|静得只剩")
CAUSE = re.compile(r"拍(?:桌|门)|砸(?:桌|门|墙)|鸣笛|按(?:了)?喇叭|擂门|撞(?:上|翻)|"
                   r"(?:砖|碗|杯|桶|钥匙|金属|门环)(?:[^，。；]{0,4})(?:落地|砸地|相撞)|拨动门闩")
RETELL = re.compile(r"方才|刚才|当年|回想|回忆起|那天|上次|比画|提起|忆起")
DOOR_POSITION = re.compile(r"(?:还|仍|正|一直|已经)?(?:(?:站|守|留|靠|等|坐|蹲|跪)在?|在)(?:房|院|屋)?(门|槛)(?:槛|口)?([内里外])")
REPOSITION = re.compile(r"进(?:了)?门|出(?:了)?门|跨|走(?:到|进|出)|挤(?:过|出|进)|绕(?:回|到)|闪回|切到|撤到|退(?:回|出|过)|迈")
AXIS_LABEL = re.compile(r"(?:以|沿用)[^，。；、]{0,54}(?:为轴线(?:参照)?|的轴线)|(?:同场)?沿用上段轴线")
SPATIAL_PLACEMENT = re.compile(
    r"(?:站|坐|靠|倚|蹲|横|挡|立|等|贴|隔|守|夹|压|搁|躺|扶|搭|抵|停|落)(?:在|着|住|于|到)"
    r"[^，。；、：:]{1,20}(?:前|后|旁|侧|边|里|内|外|间|上|下|对面|跟前)|"
    r"(?:背对|面对|正对|紧挨|隔着|倚着|靠着|贴着|扶着|并肩靠|肩挨着)[^，。；、：:]{1,16}"
)
FRAME_ANCHOR = re.compile(r"(?:画(?:面)?[左右](?:侧|边)?|前景|后景)\s*(?:是|为|留给|放着|站着|留着|摆着|有)?([^，。、；：:与和及/\s]{1,20})")
HUMAN_LABEL = re.compile(r"母女|父子|兄妹|父女|母子|跟班|客人|孩子|来人|门卫|司机|两人|他|她")
LANDMARK_SIDE = re.compile(r"(?:门|槛|屋|院|墙|窗|桌|柜台|床|椅|长凳|车|台阶|走廊|屏风|树干|柜子|墙角)"
                           r"(?:口|框|槛|沿|边|的)?(?:[内外里旁侧前后]|左侧|右侧|东侧|西侧)")
BARE_POSTURE = re.compile(r"[\u4e00-\u9fff]{2,9}(?:站|坐|蹲|跪|倚)(?:门|桌|床|窗|车|柜台)(?:口|沿)?[外内旁前后边侧]")
GENERIC_SUFFIX = re.compile(r"主任|医生|护士|老板|先生|小姐|大爷|大婶|队长|经理|跟班|路人|村民|家人|服务员|[甲乙丙丁一二三四]$")


def has_spatial_anchor(lock, actors):
    """Lower-bound text evidence of a staged relationship, never an acceptance percentage."""
    lock = visible(lock)
    short_names = Counter(a[-2:] for a in actors if len(a) == 3 and not GENERIC_SUFFIX.search(a))
    for clause in re.split(r"[，。；、：:/]", AXIS_LABEL.sub("", lock)):
        if SPATIAL_PLACEMENT.search(clause) or BARE_POSTURE.search(clause):
            return True
        frame = FRAME_ANCHOR.search(clause)
        if frame and not re.search(r"^(?:是|为|有)$|画[左右]|待[定补]|参照|不变|沿用|保持|轴线", frame[1]):
            return True
        subject = (any(a in clause for a in actors) or HUMAN_LABEL.search(clause) or
                   any(n in clause and count == 1 for n, count in short_names.items()))
        if subject and (LANDMARK_SIDE.search(clause) or
                        re.search(r"之间|对面|身[旁后侧前]|隔着|外侧拦|内侧拦", clause)):
            return True
    return False


@dataclass
class Card:
    episode: int
    scene: str
    fragment: int
    tod: str = ""
    interior: str = ""
    lock: str = ""
    sounds: str = ""
    actors: set = field(default_factory=set)
    sets: dict = field(default_factory=dict)
    shots: list = field(default_factory=list)


def visible(line):
    return MARK.sub("", QUOTES.sub("", line))


def cards_in(text):
    cards = []
    card = None
    episode, scene, direct = 0, "", None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().strip("#* ").strip()
        if m := FORMAL_CARD.fullmatch(line):
            episode, scene, direct = int(m[1]), m[2], False
            fragment = int(m[4] or 0)
            for char in m[3] or "":
                fragment = 26 * fragment + ord(char) - ord("A") + 1
            card = Card(episode, scene, fragment)
            cards.append(card)
        elif line.startswith("【剧本核对区"):
            direct = False
        elif line.startswith("【Seedance直接执行区"):
            direct = True
        elif m := EPISODE.match(line):
            episode, scene, card, direct = int(m[1]), "", None, None
        elif direct is False:
            continue
        elif direct is not True and (m := SCENE.match(line)):
            scene, card = m[1].replace("－", "-"), None
        elif m := FRAGMENT.match(line):
            card = Card(episode, scene, int(m[1]))
            cards.append(card)
        elif card is not None:
            if m := DECL.match(line):
                if m[3] == "CH":
                    card.actors.add(m[1])
                else:
                    card.sets[m[1]] = m[2]
            elif m := TOD.match(line):
                card.tod, card.interior = m[1], m[2]
            elif re.match(r"站位锁定[：:]", line):
                card.lock = visible(line[5:])
            elif re.match(r"前缀[：:]", line):
                card.sounds = visible(line[3:])
            elif m := SHOT.match(line):
                card.shots.append((at(episode, scene, card.fragment, int(m[1]), n), m[2]))
    return cards


def scene_risk(card, raw, view, names, other_sets, next_scene=(), *, v240: bool = True):
    """Two independent signs for a foreign set. Keep uncertain geography for human review."""
    on_camera = re.findall(r"@\[([^\]]+)SC\]", QUOTES.sub("", raw))
    if card.sets and any(s not in card.sets.values() for s in on_camera):
        sc = next(s for s in on_camera if s not in card.sets.values())
        return sc, "镜内 SC 未列入本段，核对转场和本段绑定。"
    sections = re.split(r"[。；]|，(?=(?:随后|接着|随即|但|又)?(?:镜头)?(?:硬切|切到|切回|转回|切至|换个地方))", view)
    view = "。".join(s for s in sections if not (TRANSMITTED.search(s) or OPTICAL.search(s)))
    if not view or not card.sets:
        return
    current = " ".join([*card.sets, *card.sets.values()])
    for transition in CUT_DESTINATION.finditer(view):
        destination = transition["destination"]
        place = next((s for s in other_sets if destination.startswith(s)), None)
        if not place:
            landmark = SITE_NAME.match(destination)
            place = landmark[0] if landmark else None
        portal = re.match(r"(.{1,3}[家宅])(?:门口|院外|院门)", place or "")
        same_door = portal and any(re.match(re.escape(portal[1]) + r"(?:门口|院外|院门)", s) for s in card.sets)
        if place and not same_door and place not in current and not any(s.startswith(place) for s in card.sets):
            return place, f"同镜转向{place}，核对该地是否已在本段绑定、是否需要明确的另场切点。"
    for site in next_scene:
        if len(site) >= 3 and site not in current and re.search(r"(?:踩上|跌进|掉进|跨入|踏入|闯进|跃入)" + re.escape(site), view):
            return site, f"尾镜人物已进入下一场的{site}。核对本镜可见边界、目的地参考和下一镜起态。"
    if elapsed := TIME_ELAPSED.search(view):
        # An explicit later starting state or visible time compression is legitimate.
        before = view[:elapsed.start()].strip()
        if (re.search(r"[。；]", before) or len(before) > 16) and not TIME_RENDER.search(view):
            return elapsed[0], "镜中发生大幅时间跳跃，核对可见的省略、转场或下一镜的时点。"
    if (dispersed := DISPERSED.search(view)) and ABSTRACT_GROUP.search(view):
        return dispersed[0], "一个机位概括多人各自去向及内心，核对当场可见的动作和留在现场的人。"
    if v240 and (unseen := OFFSCREEN_UNSEEN_CH.search(QUOTES.sub("", raw))):
        clause_start = max(raw.rfind(sep, 0, unseen.start()) for sep in "。；！？") + 1
        clause_end = next((i for i in (raw.find(sep, unseen.end()) for sep in "。；！？") if i >= 0), len(raw))
        clause_raw = raw[clause_start:clause_end]
        if not VISIBLE_THROUGH.search(clause_raw):
            return unseen[1], "纯画外/门外/听筒声源不应绑定在画人物 @[...CH]，仅在实际入画时绑定。"
    if NIGHT.search(card.tod):
        light = DAYLIGHT.search(view)
    elif v240 and MORNING_TOD.search(card.tod):
        light = NIGHTLIGHT.search(view) or DUSKLIGHT.search(view)
    elif v240 and DUSK_TOD_HEAD.search(card.tod):
        light = MORNINGLIGHT.search(view)
    elif DAY.search(card.tod):
        light = NIGHTLIGHT.search(view)
    else:
        light = None
    if light and not IMAGE_INSERT.search(view):
        return light[0], "画面出现与本段时辰相反的自然光，核对时间或另场起点。"
    if not LOCATION_ACTION.search(view):
        return
    for match in names.finditer(view):
        actor = match[0]
        if actor in card.actors or any(actor in alias for alias in card.actors):
            continue
        action = LOCATION_ACTION.match(view[match.end():].lstrip("正还已也又"))
        if not action:
            continue
        # Inspect the actor's own clause; a second set named elsewhere in dialogue is irrelevant.
        clause = re.split(r"[，。；！？]", view[match.end():], maxsplit=1)[0]
        foreign = next((m[0] for p, allowed in SET_LANDMARKS
                        if not re.search(allowed, current) and (m := re.search(p, clause))), "")
        if not foreign:
            foreign = next((site for site in other_sets if site in clause and site not in current), "")
        if foreign:
            return actor, f"本段已绑定{current.split()[0]}，镜内另一个人物在{foreign}行动。核对可见范围、人物和时空切换。"
    # Standalone cards do not have a season-wide cast list. An independently named
    # other setting together with one of its fixtures can still expose a visual insert.
    for fixtures, settings in SET_LANDMARKS:
        if re.search(settings, current):
            continue
        fixture = re.search(fixtures, view)
        setting = re.search(r"(?:" + settings + r")(?:里|中|内)", view)
        if fixture and setting and not re.search(fixtures, setting[0]) and not IMAGE_INSERT.search(view):
            return fixture[0], f"本段场景为{next(iter(card.sets))}，镜中同时出现{setting[0]}、{fixture[0]}及人物动作，复核是否混入另场。"


def blocking_risk(view, start, actors):
    actually_named = {name for name in actors if name in view}
    if m := TRANSFER.search(view):
        figurative = re.search(r"(?:镜头|眼光|视线|画面|目光|话头|把话|主导权|决定权)(?:[^，。；]{0,4})$", view[:m.start()])
        recipient = re.search(r"对方|给他|给她|给我|给同伴|手递手|柜台|门外|门内", view)
        if len(actually_named) < 2 and not (figurative or recipient or HOLD.search(view)):
            return m[0], "交接动作的交出方、接收方或持物结果缺少可辨线索。"
    if m := BLOCK.search(view):
        # A literal person approaching or being blocked is different from wings or emotions.
        before = re.split(r"[，。；！？]", view[:m.start()])[-1]
        after = view[m.end():].lstrip("了")
        people_block = (any(after.startswith(a) for a in actually_named) or
                        re.match(r"他|她|两人|去路|对方|来人", after) or
                        any(re.search(r"(?:被|把)" + re.escape(a) + r"(?:给|一把|伸手)?$", before)
                            for a in actually_named))
        if (people_block and not RETELL.search(view) and len(actually_named) >= 2 and
                not DEPTH.search(start + view) and not THRESHOLD.search(start + view)):
            return m[0], "多人拦挡缺少深度、门槛或人物相对关系，核对谁挡住谁、从哪侧仍能看见。"
    if m := DOOR_CROSS.search(view):
        # The crossing states its own direction. Check only when another person acts across it.
        if len(actually_named) >= 2 and re.search(r"隔门|门两边|门两侧", view) and not THRESHOLD.search(start + view):
            return m[0], "两侧人物发生越门互动，核对开镜内外及过槛后位置。"


def transfer_events(raw, actors, verbs, cue=None):
    """Bind a physical verb to its performer and object in the same sentence."""
    events = []
    for sentence in re.split(r"[。；！？]", QUOTES.sub("", raw)):
        clauses = sentence.split("，")
        subject = ""
        prior_objects = (set(), set())
        for clause in clauses:
            view = MARK.sub("", clause)
            mentions = sorted((view.find(a), a) for a in actors if a in view)
            tags = set(PROP_TAG.findall(clause))
            nouns = {("水杯" if n in {"水杯", "杯子", "茶杯", "瓷杯"} else n)
                     for n in OBJECT_NOUN.findall(view)}
            for verb in verbs.finditer(view):
                if cue and not (cue.startswith(verb[0]) or verb[0].startswith(cue)):
                    continue
                # “接过水杯的老人” puts the performer after the verb. In ordinary
                # clauses use the closest preceding actor, or the subject carried over.
                following = [a for offset, a in mentions if offset > verb.end() and
                             re.fullmatch(r"[^，。；]{0,12}的", view[verb.end():offset])]
                preceding = [a for offset, a in mentions if offset < verb.start()]
                actor = (following or preceding[-1:] or [subject])[0]
                if actor and not re.search(r"没(?:有)?|未|拒绝|不肯|没有要", view[max(0, verb.start()-5):verb.start()]):
                    objects = (tags, nouns) if tags or nouns else prior_objects
                    if any(objects):
                        events.append((actor, *objects))
            if mentions and not re.match(r"(?:看见|见到?|看向|望着|朝着|等着)", view):
                subject = mentions[-1][1]
            if tags or nouns:
                prior_objects = tags, nouns
    return events


def adjacent_handoff(card, index, cue):
    giving = bool(OFFER.match(cue))
    own_verb, partner_verb = (OFFER, ACCEPT) if giving else (ACCEPT, OFFER)
    own = transfer_events(card.shots[index][1], card.actors, own_verb, cue)
    step = 1 if giving else -1
    for distance in (1, 2):
        other = index + step * distance
        if other < 0 or other >= len(card.shots):
            break
        adjacent = card.shots[other][1]
        for actor, tags, nouns in own:
            for partner, tags2, nouns2 in transfer_events(adjacent, card.actors, partner_verb):
                # If both sides bind PR, an equal household noun cannot override a
                # different ID. Unkeyed props can still be recognized in the action.
                if actor != partner and (tags & tags2 if tags and tags2 else nouns & nouns2):
                    return True
        middle = visible(adjacent)
        if (not QUOTES.search(adjacent) and not re.search(r"反应|目光|抬眼|侧脸|点头|停顿", middle)
                or OFFER.search(middle) or ACCEPT.search(middle) or BRIDGE_BREAK.search(middle)):
            break
    return False


def door_positions(view, actors):
    positions = {}
    for actor in actors:
        for m in re.finditer(re.escape(actor), view):
            side = DOOR_POSITION.match(view[m.end():])
            if side:
                positions[actor] = ("外" if side[2] == "外" else "内", side[0])
    return positions


def inspect_shot_evidence(text: str, *, v240: bool = True) -> dict:
    cards = cards_in(text)
    people = {a for c in cards for a in c.actors}
    sites = {s for c in cards for s in c.sets if len(s) >= 2}
    names = re.compile("|".join(map(re.escape, sorted(people, key=lambda a: (-len(a), a)))) or r"(?!)")
    candidates = []
    prefix_sound = body_sound = either_sound = 0
    for card_index, card in enumerate(cards):
        if not card.shots:
            continue
        prefix_has_sound = bool(SOUND.search(card.sounds))
        has_shot_sound = False
        previous, prior_dialogue = "", False
        sides = door_positions(card.lock, card.actors)
        other_sets = sorted(sites - card.sets.keys(), key=lambda s: (-len(s), s))
        next_scene = ()
        if card_index + 1 < len(cards):
            neighbor = cards[card_index + 1]
            if neighbor.episode == card.episode and neighbor.scene != card.scene:
                next_scene = neighbor.sets
        for shot_index, (pos, raw) in enumerate(card.shots):
            view = visible(raw)
            issues = []
            if risk := scene_risk(card, raw, view, names, other_sets,
                                  next_scene if shot_index + 1 == len(card.shots) else (), v240=v240):
                issues.append(("visual_space", *risk))
            positions = door_positions(view, card.actors)
            flips = [a for a in positions if a in sides and positions[a][0] != sides[a][0]]
            if flips and not REPOSITION.search(previous + view):
                actor = sorted(flips)[0]
                issues.append(("blocking_continuity", positions[actor][1], f"{actor}由门{sides[actor][0]}变为门{positions[actor][0]}，核对两镜之间有无可见过槛或换场。"))
            elif risk := blocking_risk(view, card.lock + "。" + previous, card.actors):
                matched_handoff = TRANSFER.fullmatch(risk[0]) and adjacent_handoff(card, shot_index, risk[0])
                if not matched_handoff:
                    issues.append(("blocking_continuity", *risk))
            sides = positions
            sound = SOUND.search(view)
            has_shot_sound |= bool(sound)
            if m := HEARING.search(view):
                lead = re.split(r"[，。；]", view[:m.start()])[-1]
                prefix_anchor = prefix_has_sound and re.search(r"门[内外后]|窗[外下]|楼[上下]|隔壁|脚下|身后|墙后", card.sounds)
                lock_source = not previous and SOUND.search(card.lock)
                if not (sound or SOUND.search(previous) or CAUSE.search(view + "。" + previous) or RETELL.search(lead) or prefix_anchor or lock_source
                        or SILENCE.search(view) or prior_dialogue or (QUOTES.search(raw) and raw.find(m[0]) > QUOTES.search(raw).end())):
                    issues.append(("sync_sound", m[0], "人物依声音作反应，本镜及紧接的上一镜缺少可辨声源。核对发声动作、方向或有意留悬。"))
            for code, cue, evidence in issues:
                if cue not in raw:  # Asset tags sometimes interrupt the diagnostic phrase.
                    cue = next((part for part in re.split(r"@\[[^\]]*\]", raw)
                                if part and part in cue), raw)
                candidates.append(finding(code, pos, cue=cue, evidence=evidence,
                                          risk="high" if code == "visual_space" or (code == "blocking_continuity" and flips) else "medium",
                                          shot_lines=[pos["line"]]))
            previous, prior_dialogue = view, bool(re.search(r"[：:]\s*[“「『\"]", raw))
        prefix_sound += prefix_has_sound
        body_sound += has_shot_sound
        either_sound += prefix_has_sound or has_shot_sound
    return {"hard_errors": [], "review_candidates": candidates, "metrics": {
        "fragments": sum(bool(c.shots) for c in cards), "shots": sum(len(c.shots) for c in cards),
        "sound_in_shots": body_sound, "specific_sound_in_prefix": prefix_sound,
        "specific_sound_fragments": either_sound, "candidate_counts": dict(Counter(c["code"] for c in candidates))}}
