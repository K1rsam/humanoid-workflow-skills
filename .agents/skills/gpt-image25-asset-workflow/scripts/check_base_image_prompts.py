#!/usr/bin/env python3
"""Check the text actually queued for Humanoid base-image generation against the selected project aesthetic."""

from __future__ import annotations

import argparse
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
import json
import re
import sys
from pathlib import Path
from asset_plan_review import review_asset_plan, validate_asset_plan_review


REFERENCE = re.compile(r"[^\[\]@\r\n]+(?:CH|SC|PR)")
LITERAL = re.compile(
    r"“[^”\r\n]*”|「[^」\r\n]*」|『[^』\r\n]*』|\"[^\"\r\n]*\""
    r"|【(?:剧内文字|画内文字|屏幕内容|屏幕文字|照片内容|可读字样)[：:][^】\r\n]*】"
)
EVIDENCE = re.compile(
    r"(?<!\w)(?:真源|剧本真源|剧本原文|剧情原文|原文证据|剧本摘录|剧情(?:造型|空间|状态)?依据)\s*[：:]"
    r"|以下(?:短句|原文)仅用于(?:判断|参考)"
)
ACTION = re.compile(
    r"(?:[一二两三四五六七八九十]+|\d+)(?:名|位|个)?(?:同伴|乘客|司机|演员|人物|人)"
    r"[^，,。；;]{0,8}(?:下车|上车|走进|走出|交谈)"
    r"|(?:车内|车中)(?:有|坐着)?[一二两三四五六七八九十]+(?:名|位|个)?人"
    r"|(?:车内|车中)(?:有|坐着)(?:司机|乘客)(?!座椅|座位|头枕)"
    r"|(?:提|拎)着(?:鱼桶|水桶|桶)?走"
)
EXCLUSION = re.compile(r"不(?:应|要|得|可)|禁止|排除|移除|避免|去除|无(?:人|乘客|司机)|没有")
STAMP_EXCLUSION = re.compile(
    r"严禁|禁止|杜绝|切忌|绝不|排除|移除|避免|去除|没有|零|无|"
    r"不(?:应|要|得|可|含|带|出现|绘制|添加|印|盖|画)"
)
JOINT_AUTHOR_ITEM = re.compile(r"[与和及].{1,8}?(?:手写|合写|合影|合照|联名|共同|共用|合签)")
# Single document whose title/content contains a conjunction: 野猪蹄印与田鸡素描本 / 母猪接生和产后护理旧农书
DOC_NOUN_END = re.compile(r"(?:书|本|册|画册|报|单|证|信|家书|图|谱|表|簿|账本|日记|笔记|课本|教材|手册|画报|海报)(?:状态)?$")
DOC_NOUN_ANY = re.compile(
    r"票|单据|证|合同|协议|支票|账本|报纸|信件|家书|契|字据|存折|欠条|名片|通知书|收据|发票|凭条|执照|成绩单|档案"
)
# Container + contents (麻袋装水蜜桃与绿叶) or object + its own part/accessory (望远镜与帆布套 / 木秤与铁秤砣)
CONTAINER_CONTENTS = re.compile(r"(?:[袋箱筐篮盒罐桶盆碗筛兜坛缸匣]装|盛着|盛满|装满|里的|内的)")
PART_ACCESSORY_RIGHT = re.compile(r"^[^与和及]{0,6}?(?:套|盖|罩|鞘|秤砣|砣|滚筒|铁框|铅字|配件|支架|底座|托架|提手|背带|绳扣|锁扣|电池|弹匣)(?:状态)?$")
# Independent handheld / wearable / consumable items that are usually handed over, worn or used separately
INDEPENDENT_HANDHELD = re.compile(
    r"树杈|锄头|镰刀|斧|棍|棒|鞭|枪|刀|剑|伞|汽水|酒瓶|烟|裙|袄|裤|衣|帽|鞋|围巾|手绢|手帕|"
    r"包|背篓|篮|钞票|纸币|压岁钱|钱|安全带|白绳|算盘|杆秤|大杆秤|手电|哨|望远镜|饭盒|饭盆|狗窝|眼镜|手表|怀表|钥匙|收音机|相机|手机|呼机"
)
EMPTY_TEMPLATE = re.compile(
    r"剧本未明示更多外观细节|某某有限公司|XX铁路局|XX%|XX万元|待补充|TODO|TBD"
)
GROUP_BOARD = re.compile(r"合板|群演|群像|群众|众人|同伴群|同学群|乘客群")
GROUP_EXACT_COUNT = re.compile(r"([二两三四五六七八]|\d)(?:人|名)")
GROUP_EXACT_GUARD = re.compile(r"仅限|严格|恰好|不多不少|禁止多画|不得多出|禁止额外人物|仅画|固定\s*(?:[二两三四五六七八]|\d)\s*(?:人|名)")
ANIMAL_BOARD = re.compile(r"(?:野猪|双鹰|猛虎|老虎|赤狐|野狼|猎犬|幼犬|宠物|动物|野獾|黑熊|雄鹿|母鹿|骏马|黄牛|水牛|山羊|猎鹰|老鹰)(?:默认|冬季|夏季|幼年|成年|受伤|奔跑)?(?:状态)?$")


def is_single_character(reference: str, *, kind=None, board_layout=None) -> bool:
    """Prefer the declared subject; a human surname, hairstyle or prop is no species signal."""
    if kind in {"extras", "group", "animal", "layout", "opening_reference"}:
        return False
    if kind == "character" or board_layout == "five_view":
        return True
    name = reference.removeprefix("角色-").removesuffix("CH")
    return not (GROUP_BOARD.search(name) or ANIMAL_BOARD.search(name))


FIVE_VIEW_INVERTED = re.compile(
    r"左(?:侧|边)[^，,。；;\n]{0,24}(?:头像|大头|头部特写|正脸与三分之四侧脸)"
    r"|右(?:侧|边)[^，,。；;\n]{0,24}(?:三栏|三列)[^，,。；;\n]{0,12}全身"
)
HEADLESS_CROP_ANCHOR = re.compile(r"锁骨|颈根")
HEADLESS_EXPLICIT = re.compile(
    r"(?:头(?:部)?|下巴)[^，,。；\n]{0,12}(?:不入画|出画|出框|在框外|不出现|完全不入画)|无头"
)
# Whitelist for naturally unified container/inseparable pair props
NATURAL_PAIRED_PROP_ALLOW = re.compile(
    r"茶壶与茶杯|茶杯与茶盖|碗与筷|碗筷|锅与锅盖|锅与铲|壶与杯|瓶与盖|针与线|纸与笔|笔与墨|笔与纸|"
    r"背篓与背带|绳与扣|锁与钥匙|桌与椅|书与书签|信封与信纸|信与信封|盒与盖|桶与盖|匣与盖|盆与水|锅与汤|"
    r"箱与锁|弓与箭|琴与弓|鼓与槌|锣与槌|秤与秤砣|算盘与算珠|枪与刺刀|刀与鞘|剑与鞘"
)
BUNDLED_PROP_CONJUNCTION = re.compile(r"(.{2,16})[与和及](.{2,16})")
DENSE_TEXT_PROP_REF = re.compile(
    r"挂历|日历|账本|明细账|合同|协议|信件|家书|校样|存折|欠条|凭条|凭据|寄存单|额度单|核准单|收据|水单|发票|名册|旧书|农书|报纸"
)
SENSITIVE_STAMP_POSITIVE = re.compile(r"国旗|国徽|警徽|毛泽东(?:画像|肖像)|红色五角星|五星红旗|五角星圆章|红色公章|鲜红公章|红色印章|红印泥|红指印")
MERGED_SPACE_SCENE = re.compile(
    r"(?:村口|院子|堂屋|灶间|卧室|走廊|大厅|病房|抢救室|门外|院落|门口|雪林|街道|办公室|包间).{0,6}[与和及].{0,6}"
    r"(?:农家院|院子|堂屋|灶间|卧室|走廊|大厅|病房|抢救室|北坡|村道|牧场|门口|办公室|打饭窗口)"
)
# V2.5.0 精致年代偶像风：降级词（剧情明确状态写 state_reason 后降为提醒）
CH_DOWNGRADE = re.compile(
    r"不磨皮|耐造|粗布|旧劳动布|风霜|沧桑|黝黑|黑黄|蜡黄|皲裂|晒黑|皮肤粗糙|粗糙皮肤|蓬头垢面|邋遢|蓬乱|"
    r"油腻|干枯|打补丁|补丁|破洞|破旧|污渍|油污|泥渍|泥点|皱巴巴|灰扑扑|土气|土里土气"
)
SC_DOWNGRADE = re.compile(r"垃圾|污水|霉斑|霉点|蛛网|破败|坍塌|脏乱|油污|污渍|残破|破洞|满地杂物|杂物堆积")
PR_DOWNGRADE = re.compile(r"霉斑|霉点|油污|污渍|破损|残破|破洞|锈穿|烂掉|发霉")
SCENE_PROP_SOFT_DOWNGRADE = re.compile(r"斑驳|简陋|破旧|陈旧|褪色|磨损|粗糙|老旧")
SKIN_ANCHOR = re.compile(r"白皙|通透|细腻|干净健康|肤色干净|光洁")
FABRIC_ANCHOR = re.compile(
    r"羊绒|山羊绒|毛呢|呢子|花呢|小香风|针织|羊毛|灯芯绒|府绸|的确良|真丝|桑蚕丝|丝绸|仿丝|醋酸|缎面|"
    r"乔其纱|哔叽|华达呢|皮革|小羊皮|小牛皮|真皮|麂皮|丝光棉|高支棉|高支|棉麻|亚麻|天丝|莫代尔|"
    r"卡其|斜纹|牛仔|涤卡|帆布|精纺|精梳|绒面|雪纺|丝绒|天鹅绒|蕾丝"
)
HAIR_ANCHOR = re.compile(r"发型|辫|卷发|短发|马尾|刘海|盘发|背头|侧分|寸头|发卡|发箍|发圈|波浪|齐肩|内扣")
# Age and role belong to this state of the subject. Other people in the prompt do not classify it.
AGE_VALUE = re.compile(r"(\d{1,3})(?:\s*岁?\s*[-–—~～至到]\s*(\d{1,3}))?\s*(?:周岁|岁)?")
AGE_IN_PROMPT = re.compile(r"(\d{1,3}(?:\s*岁?\s*[-–—~～至到]\s*\d{1,3})?\s*(?:周岁|岁))")
SUBJECT_AGE = re.compile(r"^(?:本图(?:主体)?|当前(?:角色|状态|母版)|本人|主体|年龄|角色年龄|继承母版|约|年约|时年|现年|年龄为|为|[：:\s])*" + AGE_IN_PROMPT.pattern)
MINOR_ROLE = re.compile(r"儿童|幼童|女童|男童|童年|幼年|未成年|小女孩|小男孩|小学生|初中生|高中生|中学生|小丫头")
PROTECTED_ROLE = re.compile(r"大娘|大婶|婶子|大伯娘|阿婆|婆婆|奶奶|老太太|老妇|大妈|丑角|老年|长辈")
MALE_ROLE = re.compile(r"男主|男配|男性|男青年|男知青|男大学生|男孩|小伙|大叔|大爷|老爷子|汉子|先生|男士|少年")
PROTECTED_STAGES = {"infant", "baby", "toddler", "child", "minor", "teen", "teenager", "adolescent", "elder", "elderly", "senior",
                    "婴儿", "幼儿", "童年", "儿童", "少年", "未成年", "中老年", "老年"}
PROTECTED_PROFILES = {"minor", "elder", "comic", "rural_auntie", "protected_non_glamour"}
SELECTED = "adult_glamour_female"
REVEALING_NECKLINE = re.compile(r"低胸|深[Vv]|露乳沟|露事业线|露沟|爆乳|半露酥胸|透视装|性感暴露|超短露脐")
GLAMOUR_BODY_WORDS = re.compile(
    r"前凸后翘|大胸|傲人上围|丰满傲人|丰腴傲人|丰盈饱满上围|饱满胸型|丰满胸型|"
    r"超模大长腿|大长腿模特|模特身材|魔鬼身材|沙漏身材|凹凸沙漏|S型曲线|性感曲线"
)
LONG_LEG_ANCHOR = re.compile(r"大长腿|修长双腿|修长美腿|修长腿|模特身材|模特比例|九头身|高挑修长|长腿|高腰线")
DATED_WARDROBE = re.compile(r"布鞋配(?:洁)?白(?:棉)?袜|老北京布鞋|肥大直筒|宽大直筒裤|男版直筒裤|大妈开衫|灰绿碎花|粗灯芯绒|旧棉布|土色棉袄")
# Match the named surface, not the entire picture. A white backdrop, cord or
# collar can coexist with a red subject. Avoid classifying names by 红 alone.
RED_SUBJECTS = (
    (r"红(?:色的?)?(?:纸折?|绸|布|竹篾)?灯笼", r"灯笼|灯身|灯面|灯罩"),
    (r"红(?:色的?)?(?:婚|棉|棉布|缎)?被", r"婚被|棉被|被面|被子"),
    (r"红(?:色的?)?(?:新|旧|灯芯绒)?棉袄", r"棉袄|袄身"),
    (r"红(?:色的?)?(?:纸|布)?(?:双喜|喜字)", r"喜字|双喜字?"),
    (r"红(?:色的?)?(?:纸)?请[柬帖]", r"请柬|请帖"),
    (r"红(?:色的?)?(?:纸)?(?:春联|对联)", r"春联|对联"),
    (r"红(?:色的?)?(?:纸)?鞭炮", r"鞭炮|炮衣"),
    (r"红(?:色的?)?头绳", r"头绳"),
    (r"红(?:色的?)?盖头", r"盖头"),
    (r"红(?:色的?)?(?:皮)?鸡蛋", r"鸡蛋|蛋壳"),
    (r"红枣(?!红)", r"干枣|枣子"),
    (r"西红柿", r"西红柿|番茄"),
    (r"红(?:色的?)?(?:账)?纸", r"纸包|纸面|纸张|纸条|纸袋|账纸"),
    (r"红(?:色的?)?(?:绸|布|棉布|灯芯绒)", r"绸缎|绸布|布面|布料|布包|布条|灯芯绒"),
    (r"红皮(?:账本|本子|书)", r"封皮|书皮|皮账本"),
    (r"红(?:色的?)?皮卡", r"皮卡|车身"),
)
OFF_RED = (r"(?:象牙白|米白|乳白|纯白|素白|雪白|灰白|白|暖浅灰|浅灰|暖灰|深灰|暗灰|灰|"
           r"暖米杏|米杏|暗藕褐|藕褐|暗褐|藕荷紫?|灰紫|紫|黑|蓝|绿)色?")
MATERIAL = r"(?:的|传统|竹篾|椭圆|素纸|宣纸|纸质|纸制|纸|斜纹|棉布|棉质|布艺|绸缎|丝绸|布|绸){0,4}"
PAINT = r"(?:的)?(?:主体|整体|主色调?|底色|颜色|表面|外层)?(?:[:：]|改成|改为|改用|换成|采用|使用|画成|画为|设为|选用|呈现|呈|为|是|用|做成|变成)?"
RED_BAN = re.compile(
    r"(?:严禁|禁止|不含|没有|无|不得|不许|不要|不准|不允许|不能|不|去除|去掉|避免|避开|排除|移除|禁用)"
    r"(?:出现|使用|保留|添加|画出|绘制)?(?:徽记|标志|徽章|标识)?(?:与|和|及|、)?"
    r"(?:任何|所有|一切|可识别的?){0,2}(?:鲜红|正红|大红|红色?){1,3}"
    r"(?:元素|装饰|点缀|物品|色块|颜色|色调|物件|部分|物体|出现)?(?=$|[、/与及和或！!）)])"
)
NEGATED_PAINT = re.compile(
    r"(?:严禁|禁止|不得|不要|不可|不是|并非|避免|拒绝|不能|不许|勿|不|无)"
    r"(?:再|把|将|它|其|出现|使用|采用|改为|改成|变成|变为|画成|画为|画|用|做成|选用|加|是|任何){0,3}"
    r"(?:大?红色?的?|朱红色?的?)?$"
)
NOT_DETAIL = r"(?!色?(?:的)?(?:底|背景|棚底|边|流苏|绳|提手|挂钩|袖口|领口|纽扣|盘扣|刺绣|图案|花纹|字体|字样|标签))"


def _red_rules(name, surface):
    target = f"(?:{surface})"
    return re.compile(name), re.compile(
        rf"{OFF_RED}{MATERIAL}{target}|{target}{PAINT}{OFF_RED}{NOT_DETAIL}"
        rf"|(?:严禁|禁止|不得|不要|不)(?:使用|绘制|画出?|出现|保留)红色?的?{MATERIAL}{target}"
    )


RED_RULES = tuple(_red_rules(*pair) for pair in RED_SUBJECTS)
RED_SAMPLE = re.compile(
    rf"(?:参考图|试样|样图)(?:中|的)?(?:纸面?|灯身|衣料|底色|主体|被面)?{PAINT}{OFF_RED}"
    r"(?!色?(?:纸|棉布|素纸|宣纸|布料)?(?:背景|底|棚底|作背景|作为背景))(?=色?(?:纸|棉布|素纸|宣纸|布料|被面|$))"
)
RED_PROP_BODY = re.compile(rf"^(?:物件|物体|道具)?(?:主体|主色调?|通体){PAINT}{OFF_RED}{NOT_DETAIL}")


def red_subject_conflict(reference, prompt):
    targets = [paint for name, paint in RED_RULES if name.search(reference)]
    if not targets:
        return None
    if reference.endswith("PR"):
        targets.append(RED_PROP_BODY)
    # Printed words are content, not instructions to recolour a depicted object.
    for part in re.split(r"[，,。；;\r\n]", LITERAL.sub(" ", prompt)):
        clause = re.sub(r"\s+", "", part)
        for pattern in (RED_BAN, RED_SAMPLE, *targets):
            for hit in pattern.finditer(clause):
                before = clause[:hit.start()]
                if pattern is RED_BAN and re.search(r"(?:背景|底板|底图|背板|边框|以外|之外|其余区域|其他部位)(?:中|上|里|内)?$", before):
                    continue
                if not NEGATED_PAINT.search(before):
                    return hit[0]
    return None


DRAB_COLOR = re.compile(r"藏青|深炭灰|炭灰|军绿|橄榄绿|深棕|深咖|灰绿|深灰蓝")
BRIGHT_ELEGANT_COLOR = re.compile(
    r"象牙白|奶油白|柔白|洁白|米白|浅樱粉|樱花粉|蜜桃|浅粉|灰粉|香槟|浅金|丁香|浅紫|藕荷|"
    r"晴空|天蓝|冰蓝|浅雾蓝|浅蓝|薄荷|浅绿|鹅黄|奶油黄|浅杏|奶杏|浅驼|浅焦糖|燕麦|珍珠灰|浅米"
)
UPGRADED_FABRIC = re.compile(
    r"羊绒|山羊绒|精纺|羊毛|真丝|桑蚕丝|丝绸|醋酸|缎面|丝光棉|高支|府绸|小香风|花呢|"
    r"天丝|莫代尔|雪纺|乔其纱|丝绒|天鹅绒|蕾丝|小羊皮|小牛皮|细腻麂皮|针织|精梳"
)
BASIC_DATED_FABRIC = re.compile(r"灯芯绒|普通棉布|棉布")


NEGATION_GUARD = re.compile(
    r"严禁|禁止|杜绝|切忌|绝不|排除|移除|避免|去除|没有|零|无|非|不是|"
    r"不(?:应|要|得|可|含|带|出现|绘制|添加|印|盖|画|穿|显|用|套用)|不$"
)


def age_bounds(age):
    if type(age) not in (str, int):
        return None
    match = AGE_VALUE.fullmatch(str(age).strip())
    if not match:
        return None
    lo = int(match[1])
    hi = int(match[2] or lo)
    return (lo, hi) if 0 <= lo <= hi <= 120 else None


CONTEXT_RELATIVE = re.compile(r"^(?:的)?(?:妹妹|姐姐|奶奶|婆婆|母亲|女儿|儿子|父亲|弟弟|哥哥)(?:的|给|替|为|在旁|站在|在一旁)")
CONTEXT_ACTION = re.compile(r"正在|替|陪|给|照顾|探望|看望|照料|送别|身旁|身边|和|与")
SUBJECT_ROLE = re.compile(r"^(?:本人|主体|当前角色|人物身份|角色身份)(?:为|是|[：: ])*")


def subject_evidence(reference, prompt):
    """Read the current subject's age and role; another person's age is not a casting instruction."""
    roles = [CONTEXT_ACTION.split(reference.removeprefix("角色-"), maxsplit=1)[0]]
    ages = []
    for clause in re.split(r"[，,。；;\r\n]", LITERAL.sub(" ", prompt)):
        clause = clause.strip()
        lead = SUBJECT_AGE.match(clause)
        if lead:
            age, role = lead[1], clause[lead.end():]
            if CONTEXT_RELATIVE.match(role):
                continue
        else:
            named = re.match(r"([\u3400-\u9fff·]{1,8})[（(：:\s]?" + AGE_IN_PROMPT.pattern, clause)
            if named and roles[0].startswith(named[1]):
                age, role = named[2], clause[named.end():]
            elif explicit := SUBJECT_ROLE.match(clause):
                age, role = None, clause[explicit.end():]
            else:
                continue
        if bounds := age_bounds(age):
            ages.append(bounds)
        roles.append(CONTEXT_ACTION.split(role, maxsplit=1)[0][:24])
    return ages, roles


def classify_character_figure_tier(reference, prompt, *, figure_profile=None, age=None, age_stage=None,
                                  figure_profile_reason=None):
    """Positive styling requires the director's explicit state decision and the subject's structured age."""
    declared = age_bounds(age)
    mentioned, roles = subject_evidence(reference, prompt)
    profile = figure_profile.strip() if isinstance(figure_profile, str) else ""
    stage = str(age_stage or "").strip().lower()
    if (profile in PROTECTED_PROFILES or stage in PROTECTED_STAGES
            or any(MINOR_ROLE.search(role) or PROTECTED_ROLE.search(role) for role in roles)
            or any(lo < 18 or hi >= 40 for lo, hi in ([declared] if declared else []) + mentioned)):
        return "protected_non_glamour"
    if profile == "male" or any(MALE_ROLE.search(role) for role in roles):
        return "male"
    if (profile == SELECTED and declared and isinstance(figure_profile_reason, str) and figure_profile_reason.strip()
            and all(max(lo, declared[0]) <= min(hi, declared[1]) for lo, hi in mentioned)):
        return SELECTED
    return "general"


def _find_positive_hit(pattern, prompt):
    for clause in re.split(r"[，,。；;\r\n]", LITERAL.sub(" ", prompt)):
        for hit in pattern.finditer(clause):
            before = re.split(r"但是|但|却|而是|改为|改用|同时|另外|随后", clause[:hit.start()])[-1]
            if not NEGATION_GUARD.search(before):
                return hit[0]
    return None


BUST_NOUN = r"(?:胸型|胸形|胸部|胸线|胸围|上围|前胸)"
FULLNESS = r"(?:丰满|丰盈|饱满|丰挺)"
BUST_FULLNESS = re.compile(
    BUST_NOUN + r"(?:的?(?:轮廓|体量|曲面|线条|量感))?(?:自然|明显|立体|圆润|较为|更显|依然|保持|足够|显得|十分|很)*" + FULLNESS
    + r"|" + FULLNESS + r"(?:而?(?:自然|立体|圆润))?的?" + BUST_NOUN
    + r"|(?:胸部|前胸|上围)(?:体量|容量|量感)(?:充足|充盈|充沛)"
)
# The front panel must reveal width/volume or a shaping seam. Side-on, look for
# projection or the contour returning below the bust. Layout/cropping words cannot supply either.
VIEW = re.compile(r"(?P<front>正面|正视图)|(?P<side>侧面|侧视图)|背面|背视图|头像|侧脸")
BUST_DETAIL = r"(?:前胸|上胸|下胸|胸前|胸部|胸型|胸形|胸线|胸廓|胸峰|胸围|胸侧|胸省|胸片|上围)"
LOCAL_DETAIL = r"(?:(?!裤|臀|腿|袖|裙摆|肩部|腰线|腰部)[^，,、。；;\n]){0,18}"
FRONT_SHAPE = re.compile(
    BUST_DETAIL + LOCAL_DETAIL + r"(?:弧面|弧线|弧度|圆弧|向两侧展开|向两侧延展|宽度|容量|余量|容积|撑起前片)"
    + r"|(?:弧形|立体|成形)(?:胸省|胸片)|(?:胸省|公主线)" + LOCAL_DETAIL + r"(?:塑出|托出|承托|勾勒)" + LOCAL_DETAIL + BUST_NOUN
)
SIDE_SHAPE = re.compile(
    BUST_DETAIL + LOCAL_DETAIL + r"(?:向前(?:自然)?(?:隆起|凸出|突出|延伸|撑起|起伏|展开)|前(?:凸|突|伸|隆|凸量|凸度)|前向投影|前伸量|突出量)"
    + r"|(?:前凸|前突|向前(?:隆起|突出|凸出))的?" + BUST_DETAIL
    + r"|(?:下胸|胸部下缘|胸下缘|胸峰下方)" + LOCAL_DETAIL + r"(?:回收|回落|收回|内收|收向)"
    + r"|(?:向外|向前|前缘)" + LOCAL_DETAIL + r"(?:前胸|胸部|胸型)(?:弧顶|弧峰)"
    + r"|胸峰到(?:腰腹|腰部|肋下)(?:前缘)?的(?:进深|深度差)"
)
BODY_NEGATIVE = re.compile(r"严禁|禁止|避免|没有|未(?:见|能|呈现|体现|显示|达到)|不(?:要|够|足|应|得|可|显|呈现|明显|突出|饱满|丰满)|欠缺|缺少|偏平|扁平|压平|已?削弱|待(?:修|补)")


def positive_body_detail(pattern, clause):
    for part in re.split(r"[，,、。；;\r\n]|但是|但|而是|改为", clause):
        # 无省/无缝 describe the textile, not a rejected body shape.
        part = re.sub(r"无(?:胸省|省道|省|钢圈|缝)|不透(?:明|视)?", "", part)
        if not BODY_NEGATIVE.search(part) and _find_positive_hit(pattern, part):
            return True
    return False


def bust_observations(prose):
    """Return positive fullness, front shaping and side projection; keep each description with its view."""
    prose = LITERAL.sub(" ", prose)
    found = set()
    if positive_body_detail(BUST_FULLNESS, prose):
        found.add("fullness")
    for sentence in re.split(r"[。；;\r\n]", prose):
        views = list(VIEW.finditer(sentence))
        for index, view in enumerate(views):
            if view.lastgroup:
                end = views[index + 1].start() if index + 1 < len(views) else len(sentence)
                shape = FRONT_SHAPE if view.lastgroup == "front" else SIDE_SHAPE
                if positive_body_detail(shape, sentence[view.end():end]):
                    found.add(view.lastgroup)
    return found


# Neutral fit, a tailored waist or long legs alone belong in ordinary costume descriptions too.
SPECIAL_FIGURE = re.compile(GLAMOUR_BODY_WORDS.pattern
                            + "|" + BUST_FULLNESS.pattern
                            + r"|(?:丰满|丰盈|饱满)(?:挺拔|立体)?的?(?:胸|上围)|(?:胸型|胸线|上围)(?:立体)?(?:丰满|丰盈|饱满)"
                              r"|[翘挺]臀|臀线(?:挺翘|上翘)|沙漏(?:型|般)?(?:体态|身段|轮廓)|九头身(?:超模|模特)")
MODEST_FIT = re.compile(r"高领|闭合领口|封闭(?:式)?领口|领口[\u4e00-\u9fff]{0,6}(?:封闭|闭合|端庄|得体)|领扣[\u4e00-\u9fff]{0,4}扣齐|不露沟|不露乳沟")
WORK_CONTEXT = re.compile(r"保暖|御寒|寒冬|风雪|冬装|防护|狩猎|林场|劳作|劳动|作业|制服|负伤|受伤|落水|裹毯|逃难|丧服|守丧|连戏")
CONTINUITY = re.compile(r"同一|同套|原套|原衣|原装|连续|接戏|连戏|未换|来不及换|无暇换|仍穿|沿穿|制服|工装")


# Concrete design decisions in the signed garment phrase; historical suitability is read against the scene.
GARMENT_CUT = re.compile(r"收腰|腰线|高腰|合体|修身|落肩|插肩|泡袖|折袖|卷袖|七分袖|窄袖|小翻领|方领|圆领|立领|翻领|拼接|滚边|撞色|镶边|包边|开衩|褶|斜襟|双排扣|包扣|盘扣|暗扣|直筒|阔腿|锥形|百褶|束腰|短裁|腰带|公主线|明线|廓形|短款")
GARMENT_PALETTE = re.compile(r"[蓝绿白黑灰粉紫黄橙棕褐青靛绛赭金银米驼]|格纹|条纹|碎花|素色|印花|提花")
EVERYDAY_FABRIC = re.compile(r"棉|毛料|粗纺|平布|麻布|细布|布料|纱|皮质|丝质")

def concrete_wardrobe(signature):
    return bool(signature and sum(bool(p.search(signature)) for p in
                (GARMENT_CUT, GARMENT_PALETTE)) +
                bool(FABRIC_ANCHOR.search(signature) or EVERYDAY_FABRIC.search(signature)) >= 2)


CASTING_FIELDS = ("casting", "skin", "hair", "wardrobe", "fabric", "light", "keep", "change")
CASTING_TIERS = {"lead", "main", "antagonist", "support", "minor"}
PREGNANCY = re.compile(r"孕期|孕肚|显怀|怀孕|身孕|孕晚|晚孕|临产|分娩|孕[一二三四五六七八九十0-9]+个?月")
BODY_STATE = re.compile(PREGNANCY.pattern + r"|产后|术后|伤病|石膏|截肢")
MATERNITY_MONTH = re.compile(r"([一二三四五六七八九十1-9]|10)个?月(?:的)?(?:孕|身孕)|(?:怀孕|孕)([一二三四五六七八九十1-9]|10)个?月")
SHAPING = re.compile(r"(?:紧|窄|纤细|收|束|细)腰|腰(?:前|部|腹|线)?(?:流畅|自然|明显|迅速|向内)*回收|小蛮腰|平坦小腹|腹部平坦")
HAIR_STATE = re.compile(r"散发(?!出)|发丝散落|头发没梳|未梳|没梳|略散|凌乱|散开|散乱")
HAIR_CONFLICT = re.compile(r"梳(?:得)?整齐|光泽顺滑|一丝不乱|梳理得当|梳齐贴服")
FACE_BLOCK = re.compile(r"(?:手握|手持|手拿|手捧|叼着|衔着|嘴叼|口叼|嘴含|叼住)(?!空)|(?:嘴|口鼻|下颌|下巴)(?:被|由).{0,10}遮[住挡]")
LAYOUT_CONFLICT = re.compile(
    r"(?:左侧?三[栏列格]|前三[栏列格]|左[一二12](?:[和与、]左?[二2])?)(?!背面)"
    r"(?:(?!背面|左[三3]背|左[三3]从|右[上侧下]|锁骨|颈根|不入画)[^。；\n]){0,32}"
    r"(?:从?头顶(?:至|到)|含头|头部完整|头脸完整|完整[头人]|不裁头)"
    r"|右下(?:格|栏|方)?[^。；\n]{0,22}(?:无头|(?:锁骨|颈根)[^，。；\n]{0,8}裁切|头部出画|下巴不入画)"
    r"|三(?:幅|张|栏|列)(?:全身)?(?:脚底[与和到至])?头顶(?:均|都|全部|各自)?完整"
)
MEDIUM_CONFLICT = {
    "2d": re.compile(r"真人摄影|仿真人|真人毛孔|写实毛孔|皮肤毛孔|三维建模|3D建模", re.I),
    "3d": re.compile(r"真人摄影|仿真人|真人毛孔|写实毛孔|皮肤毛孔|二维平涂|2D平涂", re.I),
    "live_action": re.compile(r"三维建模|3D建模|二维平涂|2D平涂|卡通渲染", re.I),
}


def state_overrides_figure(row):
    """Use a documented persistent story state in place of generic styling instructions."""
    design = row.get("casting_design")
    return bool(isinstance(design, dict)
                and _find_positive_hit(BODY_STATE, str(design.get("change", "")))
                and _find_positive_hit(BODY_STATE, str(row.get("state_reason") or "")))


def design_key(phrase):
    return re.sub(r"[\W_]", "", phrase).casefold() if isinstance(phrase, str) else ""


def _months(text):
    numbers = "〇一二三四五六七八九十"
    return {int(t) if t.isdecimal() else numbers.index(t)
            for a, b in MATERNITY_MONTH.findall(text) for t in (a or b,)}


def validate_design_row(row, *, medium=None):
    """Validate a single V12 row, including the exact prompt used for generation."""
    ref = row["reference"]
    prompt = row["prompt"]
    design = row.get("casting_design")

    def need(value, why):
        if not value:
            raise ValueError(f"{ref} {why}")

    need(isinstance(design, dict), "CASTING_DESIGN_REQUIRED 缺少逐人 casting_design")
    need(row.get("role_tier") in CASTING_TIERS, "CASTING_TIER_REQUIRED 请逐人确定角色层级")
    for key in ("story_character_id", "identity_id", "hair_version", "wardrobe_signature", "wardrobe_occasion"):
        need(design_key(row.get(key)), f"CASTING_FIELD_REQUIRED 缺少 {key}")
    need(row.get("board_layout") == "five_view", "CASTING_LAYOUT_REQUIRED 单人定妆须登记 five_view")
    seen = set()
    for key in (*CASTING_FIELDS, "contrast"):
        value = design.get(key)
        token = design_key(value)
        need(len(token) > 1 and token not in {"默认", "通过", "无", "正常", "同上", "精致", "好看", "待定", "沿用母版"}
             and not EMPTY_TEMPLATE.search(value), f"CASTING_FIELD_EMPTY {key} 须说明具体可见特征")
        need(token not in seen, f"CASTING_DUPLICATE_DETAIL {key} 与其他设计项重复")
        seen.add(token)
        if key != "contrast":
            need(value.strip() in prompt, f"CASTING_PROMPT_DRIFT 送模正文漏写或改写 {key}，请同步当前设计")
    need(row["wardrobe_signature"].strip() in prompt, "CASTING_PROMPT_DRIFT 送模正文漏写 wardrobe_signature")
    sources = design.get("reference_studies")
    need(isinstance(sources, list) and (sources or design_key(design.get("reference_gap"))),
         "CASTING_REFERENCE_REQUIRED 登记实看的参考图或无图原因")
    inputs, visited = set(), set()
    for study in sources:
        need(isinstance(study, dict) and design_key(study.get("source")) and design_key(study.get("observation"))
             and study.get("usage") in ("input", "study"), "CASTING_REFERENCE_REQUIRED 缺参考标识、用途或具体学习点")
        source = study["source"]
        need(source not in visited, "CASTING_REFERENCE_CONFLICT 相同参考不能多次登记")
        visited.add(source)
        if study["usage"] == "input":
            inputs.add(source)
    registered = row.get("reference_assets") or []
    need(isinstance(registered, list) and all(isinstance(k, str) for k in registered)
         and set(registered) == inputs, "CASTING_REFERENCE_CONFLICT 实际入模参考与 reference_assets 不一致")
    need(not _find_positive_hit(FACE_BLOCK, prompt) and not EVIDENCE.search(prompt),
         "CASTING_ACTION_CONFLICT 正式人物板应清除手持表演、遮脸物和原文证据")
    need(not LAYOUT_CONFLICT.search(prompt),
         "CASTING_LAYOUT_CONFLICT 左一、左二从锁骨裁切，左三保留后脑，右两格均为完整头像")
    if medium:
        need(medium in MEDIUM_CONFLICT and not _find_positive_hit(MEDIUM_CONFLICT[medium], prompt),
             "CASTING_MEDIUM_CONFLICT 按本剧媒介重写面部和材料表现")
    state = "。".join(str(row.get(k) or "") for k in ("reference", "wardrobe_occasion", "state_reason", "wardrobe_signature"))
    visible = design["change"] + "。" + design["hair"]
    if _find_positive_hit(PREGNANCY, state) or _find_positive_hit(PREGNANCY, design["change"]):
        need(state_overrides_figure(row) and _find_positive_hit(PREGNANCY, design["change"]),
             "CASTING_STATE_LOST 请在 state_reason 与 change 明确当前孕期形态")
        if _months(state):
            need(_months(state) == _months(design["change"]) and len(_months(state)) == 1,
                 "CASTING_STATE_LOST 当前孕月与 change 不符，明确时点和侧身轮廓")
        need(not _find_positive_hit(SHAPING, prompt), "CASTING_SHAPE_CONFLICT 孕态与常规收腰指令冲突")
    if _find_positive_hit(HAIR_STATE, state) or _find_positive_hit(HAIR_STATE, visible):
        need(_find_positive_hit(HAIR_STATE, visible) and not _find_positive_hit(HAIR_CONFLICT, prompt),
             "CASTING_HAIR_CONFLICT 散发状态丢失或与常规梳理指令冲突")


def figure_issues(row, prompt, period_idol, current_casting=True):
    problems = []
    selected = row.get("figure_profile") == SELECTED
    declared = age_bounds(row.get("age"))
    ages, _ = subject_evidence(row["reference"], prompt)
    if declared and any(max(lo, declared[0]) > min(hi, declared[1]) for lo, hi in ages):
        problems.append(("CHARACTER_AGE_CONFLICT", "本人送模年龄与当前登记不符，按这一时点的原稿纠正。"))
    tier = classify_character_figure_tier(row["reference"], prompt, figure_profile=row.get("figure_profile"),
                                          age=row.get("age"), age_stage=row.get("age_stage"),
                                          figure_profile_reason=row.get("figure_profile_reason"))
    linked = any(isinstance(row.get(key), str) and row[key].strip() for key in ("story_character_id", "identity_id"))
    if selected and (tier != SELECTED or not linked):
        problems.append(("FIGURE_SELECTION_CONFLICT",
                         "核对本人当前年龄、阶段、身份 ID 和导演选型依据；冲突时采用自然体态并修正登记。"))
    if tier != SELECTED and _find_positive_hit(SPECIAL_FIGURE, prompt):
        problems.append(("INAPPROPRIATE_GLAMOUR_BODY_TARGET",
                         "此状态未获成年女性专属造型授权；按本人年龄、身份和母版修正实际送模文字。"))
    if (period_idol or selected) and _find_positive_hit(REVEALING_NECKLINE, prompt):
        problems.append(("REVEALING_NECKLINE_FORBIDDEN", "修正实际领口与面料描述，采用端庄、不透的衣装。"))
    if tier == SELECTED:
        if not ages:
            problems.append(("FIGURE_AGE_NOT_IN_PROMPT", "在送模提示词写入本人当场年龄或已确认范围，含换装状态。"))
        if state_overrides_figure(row):
            if not _find_positive_hit(MODEST_FIT, prompt):
                problems.append(("MODEST_NECKLINE_MISSING", "按当前状态明确衣领和覆盖结构。"))
            return problems
        bust = bust_observations(prompt)
        if "fullness" not in bust:
            problems.append(("ADULT_FEMALE_BUST_FULLNESS_MISSING", "在本人着装造型中写清丰满的胸型或上围体量。"))
        if not {"front", "side"} <= bust:
            problems.append(("ADULT_FEMALE_BUST_VIEWS_MISSING", "分别写出正面前胸衣片的弧面或容量、侧面胸峰的前向轮廓；厚衣可按已审母版说明内层身形。"))
        for pattern, code, message in (
            (LONG_LEG_ANCHOR, "ADULT_FEMALE_CURVE_PROPORTION_MISSING", "补入与母版一致的修长比例。"),
            (MODEST_FIT, "MODEST_NECKLINE_MISSING", "写出正式衣装的得体领口或覆盖结构。"),
        ):
            if not _find_positive_hit(pattern, prompt):
                problems.append((code, message))
        signature = row.get("wardrobe_signature")
        reason = row.get("state_reason")
        justified = (isinstance(reason, str) and WORK_CONTEXT.search(reason)
                     and WORK_CONTEXT.search(str(row.get("wardrobe_occasion") or "") + str(signature or "")))
        if current_casting and isinstance(signature, str) and not concrete_wardrobe(signature) and not justified:
            problems.append(("WARDROBE_STYLE_DETAIL_MISSING",
                             "把当时、当场穿得起的衣装写具体，点明剪裁、面料、配色搭配中的实际细节。"))
        if period_idol and isinstance(signature, str) and signature:
            review = (_find_positive_hit(DATED_WARDROBE, signature)
                      or (_find_positive_hit(DRAB_COLOR, signature) and not _find_positive_hit(BRIGHT_ELEGANT_COLOR, signature))
                      or (_find_positive_hit(BASIC_DATED_FABRIC, signature) and not _find_positive_hit(UPGRADED_FABRIC, signature)))
            if review and not justified:
                problems.append(("WARDROBE_DESIGN_NEEDS_REPAIR",
                                 "核对该场的主衣装、面料、色块或按剧情填写具体的保暖/制服等依据。"))
    return problems


def wardrobe_issues(batch):
    """Compare the actual costume phrases for this person, including across standalone queue rows."""
    groups = defaultdict(list)
    issues = []
    for n, row in enumerate(batch, 1):
        if not isinstance(row, dict) or not isinstance(row.get("reference"), str) or not row["reference"].endswith("CH"):
            continue
        if is_single_character(row["reference"], kind=row.get("asset_kind"), board_layout=row.get("board_layout")):
            person = row.get("story_character_id") or row.get("identity_id")
            groups[person if isinstance(person, str) and person else ("unlinked", n)].append((n, row))
    for group in groups.values():
        used_states = sum(r.get("episodes") != [] for _, r in group)
        tracked = used_states > 1 or any(r.get("wardrobe_occasion") or r.get("wardrobe_signature") or r.get("figure_profile") == SELECTED
                      for _, r in group)
        if not tracked:
            continue
        signatures = defaultdict(list)
        for n, row in group:
            occasion, signature = row.get("wardrobe_occasion"), row.get("wardrobe_signature")
            if row.get("episodes") == [] and not (occasion or signature or row.get("figure_profile") == SELECTED):
                continue  # A parent used only for identity need not invent a costume occasion.
            if not (isinstance(occasion, str) and occasion.strip() and isinstance(signature, str) and signature.strip()
                    and isinstance(row.get("prompt"), str) and signature.strip() in row["prompt"]):
                issues.append(dict(row=n, reference=row["reference"], code="WARDROBE_STATE_NOT_IN_PROMPT",
                                   detail="逐态写明实际场合和衣装短句，并将该短句用于本行送模提示词。"))
                continue
            key = re.sub(r"[\W_]", "", signature)
            signatures[key].append((n, row, occasion.strip()))
        for same in signatures.values():
            if len({occasion for _, _, occasion in same}) <= 1:
                continue
            # An established uniform may be carried into another scene in either queue order.
            unexplained = [(n, row, occasion) for n, row, occasion in same
                           if not isinstance(row.get("wardrobe_continuity_reason"), str)
                           or not CONTINUITY.search(row["wardrobe_continuity_reason"])]
            if len({occasion for _, _, occasion in unexplained}) > 1:
                for n, row, occasion in unexplained:
                    issues.append(dict(row=n, reference=row["reference"], code="CROSS_OCCASION_COSTUME_REPEAT",
                                       detail=f"{occasion}与其他场合复用同套衣装。按场合换装，或登记连续戏/制服依据。"))
    return issues


def dependency_issues(batch) -> list[dict]:
    """Validate the complete queue, including dependencies outside a submitted slice."""
    issues = []
    rows = {}
    graph = {}
    singles = {}
    asset_ids = set()
    for n, row in enumerate(batch, 1):
        if not isinstance(row, dict) or not isinstance(row.get("reference"), str):
            continue  # Report malformed prompt rows in check_batch.
        ref = row["reference"]
        if ref in rows:
            issues.append(dict(row=n, reference=ref, code="DUPLICATE_REFERENCE", detail="导演队列逻辑键重复"))
        rows[ref] = row
        asset_id = row.get("asset_id", ref)
        if not isinstance(asset_id, str) or not asset_id.strip() or asset_id in asset_ids:
            issues.append(dict(row=n, reference=ref, code="INVALID_ASSET_ID", detail="资产 ID 为空或重号"))
        else:
            asset_ids.add(asset_id)
        deps = row.get("depends_on", [])
        if (not isinstance(deps, list) or not all(isinstance(dep, str) and dep for dep in deps)
                or len(set(deps)) != len(deps)):
            issues.append(dict(row=n, reference=ref, code="INVALID_DEPENDENCIES", detail="父依赖须为去重的逻辑键数组"))
            deps = []
        graph[ref] = deps
        if row.get("textOnlyFromParentReason"):
            issues.append(dict(row=n, reference=ref, code="PARENT_REFERENCE_BYPASS_FORBIDDEN", detail="母图不允许降为文字"))
        if ref.endswith("CH") and is_single_character(ref, kind=row.get("asset_kind"), board_layout=row.get("board_layout")):
            for field in ("originalName", "identity_id", "story_character_id"):
                if row.get(field) is not None and not isinstance(row[field], str):
                    issues.append(dict(row=n, reference=ref, code="INVALID_IDENTITY", detail=f"{field} 须为字符串"))
            singles[ref] = (n, row)
    for ref, deps in graph.items():
        missing = sorted(set(deps) - rows.keys())
        if missing:
            issues.append(dict(reference=ref, code="MISSING_PARENT_ASSET", detail=f"完整队列缺少母图 {missing}"))
        explicit = rows[ref].get("parent_asset_id")
        if explicit and not any(rows[d].get("asset_id", d) == explicit for d in deps if d in rows):
            issues.append(dict(reference=ref, code="PARENT_REFERENCE_BYPASS_FORBIDDEN",
                               detail=f"须将登记母版 {explicit} 解析至 depends_on 再提交"))
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        issues.append(dict(code="CYCLIC_PARENT_DEPENDENCY", detail=str(exc.args[1])))
    return issues or _identity_issues(singles, graph)


def _identity_issues(singles, graph):
    issues = []

    # Authoritative IDs distinguish namesakes. Only infer missing IDs from an unambiguous alias.
    owners = defaultdict(set)
    faces = defaultdict(set)
    names = {}
    for ref, (_, row) in singles.items():
        name = re.sub(r"\s+", "", str(row.get("originalName") or "")).casefold()
        names[ref] = name
        person, face = row.get("story_character_id"), row.get("identity_id")
        if person:
            if name:
                owners["name", name].add(person)
            if face:
                owners["face", face].add(person)
        if face:
            if name:
                faces["name", name].add(face)
            if person:
                faces["person", person].add(face)

    def only(values):
        return next(iter(values)) if len(values) == 1 else None

    identities = {}
    for ref, (n, row) in singles.items():
        name = names[ref]
        face = row.get("identity_id")
        person = row.get("story_character_id") or only(owners["face", face]) or only(owners["name", name])
        if not face:
            face = only(faces["person", person]) if person else only(faces["name", name])
        if not person and not face and name and (len(owners["name", name]) > 1 or len(faces["name", name]) > 1):
            issues.append(dict(row=n, reference=ref, code="AMBIGUOUS_ORIGINAL_NAME", detail="同名异人须补身份 ID"))
        identities[ref] = (person or None, face or None, name)

    def same_age(a, b):
        left, right = singles[a][1], singles[b][1]
        left_bounds, right_bounds = age_bounds(left.get("age")), age_bounds(right.get("age"))
        stage_a = str(left.get("age_stage") or "").strip().casefold()
        stage_b = str(right.get("age_stage") or "").strip().casefold()
        if not left_bounds and not right_bounds and stage_a == stage_b:
            return True
        # Local import avoids the validate_records -> check_base_image_prompts import cycle.
        from validate_records import stage_bounds
        if not left_bounds and not right_bounds:
            return bool(stage_bounds(stage_a) and stage_bounds(stage_a) == stage_bounds(stage_b))
        left_bounds = left_bounds or stage_bounds(stage_a)
        right_bounds = right_bounds or stage_bounds(stage_b)
        return bool(left_bounds and right_bounds and
                    max(left_bounds[0], right_bounds[0]) <= min(left_bounds[1], right_bounds[1]))

    roots = defaultdict(list)
    for ref, (n, row) in singles.items():
        person, face, name = identities[ref]
        linked = False
        for dep in graph[ref]:
            if dep not in singles:
                continue
            other_person, other_face, other_name = identities[dep]
            foreign = (person and other_person and person != other_person) or (
                not (person and other_person) and face and other_face and face != other_face) or (
                not (person or other_person or face or other_face) and name and other_name and name != other_name)
            if foreign:
                issues.append(dict(row=n, reference=ref, code="FOREIGN_CHARACTER_PARENT",
                                   detail=f"单人身份母图 {dep} 属于其他人物，核对角色登记"))
            if same_age(ref, dep) and (person, face) == (other_person, other_face) and not foreign:
                linked = True
        if not linked and (person or face or name):
            group = (person, face, name if not (person or face) else None)
            sibling = next((peer for peer in roots[group] if same_age(ref, peer)), None)
            if sibling:
                issues.append(dict(row=n, reference=ref, code="SAME_PERSON_MISSING_PARENT_REFERENCE",
                                   detail=f"与 {sibling} 同一身份同龄，须通过 depends_on 追到唯一已审母版"))
            roots[group].append(ref)
    return issues


def dependency_topology_warnings(batch, problems=None) -> list[dict]:
    """Keep legacy warnings available to callers that render them separately."""
    if problems is None:
        problems = dependency_issues(batch)
    warnings = [dict(issue, code="SAME_IDENTITY_MULTIPLE_ROOTS_WARNING") for issue in problems
                if issue["code"] == "SAME_PERSON_MISSING_PARENT_REFERENCE"]
    ch_rows = {}
    for n, row in enumerate(batch, 1):
        if not isinstance(row, dict) or not isinstance(row.get("reference"), str):
            continue
        ref = row["reference"]
        if ref.endswith("CH") and is_single_character(ref, kind=row.get("asset_kind"), board_layout=row.get("board_layout")):
            ch_rows[ref] = (n, row)
    if any(issue["code"] == "INVALID_DEPENDENCIES" for issue in problems):
        return warnings
    for ref, (n, row) in ch_rows.items():
        deps = [d for d in (row.get("depends_on") or []) if d in ch_rows]
        for dep in deps:
            grand_deps = [g for g in (ch_rows[dep][1].get("depends_on") or []) if g in ch_rows]
            if grand_deps:
                warnings.append({
                    "row": n,
                    "reference": ref,
                    "code": "MULTI_HOP_WARDROBE_CHAIN_WARNING",
                    "detail": (
                        f"角色换装存在多跳链式依赖（{grand_deps[0]} -> {dep} -> {ref}），"
                        "多轮 i2i 易产生累计脸部与身形漂移；建议改为星型单跳直连原始权威母版"
                    ),
                })
                break
    return warnings


def classify_bundled_prop(stem: str) -> str:
    """Return ALLOW / REVIEW / BLOCK for prop names joining two items with 与/和/及."""
    name = re.sub(r"状态$", "", stem)
    match = BUNDLED_PROP_CONJUNCTION.search(name)
    if not match:
        return "ALLOW"
    if NATURAL_PAIRED_PROP_ALLOW.search(name) or JOINT_AUTHOR_ITEM.search(name):
        return "ALLOW"
    conj = re.search(r"[与和及]", name[2:])
    split_at = (conj.start() + 2) if conj else match.end(1)
    left, right = name[:split_at], name[split_at + 1:]
    if DOC_NOUN_END.search(right) and not DOC_NOUN_ANY.search(left) and not DOC_NOUN_END.search(left):
        return "ALLOW"  # one document whose title/content contains the conjunction
    if CONTAINER_CONTENTS.search(left):
        return "ALLOW"  # contents of one container
    if PART_ACCESSORY_RIGHT.search(right):
        return "ALLOW"  # object with its own part or accessory
    if DOC_NOUN_ANY.search(left) or DOC_NOUN_ANY.search(right):
        return "BLOCK"  # text/number props must be one per image
    if INDEPENDENT_HANDHELD.search(left) and INDEPENDENT_HANDHELD.search(right):
        return "BLOCK"  # two separately handled/worn items
    return "REVIEW"


def check_batch(batch: object, *, allow_bundled_props: bool = False, aesthetic_profile: str = "project",
                current_casting: bool = True, check_dependencies: bool = True,
                legacy_color_audit: bool = False) -> dict:
    if aesthetic_profile not in {"period_idol", "project"}:
        raise ValueError("Unknown image aesthetic profile")
    if not isinstance(batch, list) or not batch:
        return {"status": "FAIL", "checked": 0, "issues": [{"code": "EMPTY_OR_INVALID_BATCH"}], "warnings": []}

    issues = []
    warnings = []
    for row_number, row in enumerate(batch, 1):
        if not isinstance(row, dict):
            issues.append({"row": row_number, "code": "INVALID_ROW"})
            continue
        reference = row.get("reference")
        prompt = row.get("prompt")
        if not isinstance(reference, str) or not REFERENCE.fullmatch(reference):
            issues.append({"row": row_number, "code": "INVALID_REFERENCE"})
            continue
        if not isinstance(prompt, str) or not prompt.strip():
            issues.append({"row": row_number, "reference": reference, "code": "MISSING_PROMPT"})
            continue

        if tmpl := EMPTY_TEMPLATE.search(prompt):
            issues.append({
                "row": row_number,
                "reference": reference,
                "code": "PLACEHOLDER_OR_EMPTY_TEMPLATE",
                "detail": tmpl[0],
            })
            continue

        # Check positive mention of prohibited red/emblem stamps (outside exclusion clauses)
        for clause in re.split(r"[，,。；;\r\n]", prompt):
            matches = list(SENSITIVE_STAMP_POSITIVE.finditer(clause))
            em = next((match for match in matches if not STAMP_EXCLUSION.search(
                re.split(r"但是|但|却|而是|改为|改用|同时另|另外|随后", clause[:match.start()])[-1]
            )), None)
            if em:
                issues.append({
                    "row": row_number,
                    "reference": reference,
                    "code": "PROHIBITED_RED_OR_EMBLEM_STAMP",
                    "detail": f"提示词正向要求了违禁红章/敏感徽记：{em[0]}（须改用蓝灰/暗墨中性章或无章）",
                })
                break

        if conflict := red_subject_conflict(reference, prompt):
            # Only the verifier of pre-policy packets may request a read-only warning.
            (warnings if legacy_color_audit else issues).append({
                "row": row_number, "reference": reference, "code": "COLOR_NAME_PROMPT_CONFLICT",
                "detail": f"“{reference}”要求红色，提示词中的“{conflict}”与主体颜色冲突。请核对主体、背景和排除项。",
            })

        if aesthetic_profile == "period_idol":
            downgrade = CH_DOWNGRADE if reference.endswith("CH") else SC_DOWNGRADE if reference.endswith("SC") else PR_DOWNGRADE
            state_reason = row.get("state_reason")
            for clause in re.split(r"[，,。；;\r\n]", LITERAL.sub(" ", prompt)):
                hit = downgrade.search(clause)
                if hit and not STAMP_EXCLUSION.search(clause[:hit.start()]):
                    entry = {
                        "row": row_number,
                        "reference": reference,
                        "code": "AESTHETIC_DOWNGRADE_WORD",
                        "detail": (f"降级词“{hit[0]}”会让画面变土变旧（精致年代偶像风）；改写为干净合身、材质清楚的描述，"
                                   "剧情确需该状态时在该行写 state_reason"),
                    }
                    if isinstance(state_reason, str) and state_reason.strip():
                        entry["code"] = "AESTHETIC_STATE_ACCEPTED_WITH_REASON"
                        entry["state_reason"] = state_reason.strip()
                        warnings.append(entry)
                    else:
                        issues.append(entry)
                    break
            if not reference.endswith("CH"):
                soft = SCENE_PROP_SOFT_DOWNGRADE.search(LITERAL.sub(" ", prompt))
                if soft and not (isinstance(state_reason, str) and state_reason.strip()):
                    warnings.append({
                        "row": row_number,
                        "reference": reference,
                        "code": "AESTHETIC_SOFT_DOWNGRADE_REVIEW",
                        "detail": f"“{soft[0]}”易让场景道具显旧，优先写“保养良好、温润包浆、整洁有序”",
                    })

        if reference.endswith("CH"):
            single = is_single_character(reference, kind=row.get("asset_kind"), board_layout=row.get("board_layout"))
            if not single and (row.get("figure_profile") == SELECTED or _find_positive_hit(SPECIAL_FIGURE, prompt)):
                issues.append({"row": row_number, "reference": reference, "code": "INAPPROPRIATE_GLAMOUR_BODY_TARGET",
                               "detail": "专属造型需绑定导演实际选定的单人身份。"})
            if not single and not ANIMAL_BOARD.search(reference.removeprefix("角色-").removesuffix("CH")):
                if (cnt := GROUP_EXACT_COUNT.search(reference)) and not GROUP_EXACT_GUARD.search(prompt):
                    warnings.append({
                        "row": row_number,
                        "reference": reference,
                        "code": "GROUP_EXACT_HEADCOUNT_REMINDER",
                        "detail": f"群像名称指定了明确人数（{cnt[0]}），建议在提示词显式锁死“严格恰好{cnt[0]}，禁止多余背景人影”，并在实审逐一点数",
                    })
            if single:
                if "casting_design" in row:
                    try:
                        validate_design_row(row)
                    except ValueError as exc:
                        detail = str(exc)[len(reference) + 1:]
                        issues.append(dict(row=row_number, reference=reference, code=detail.split()[0], detail=detail))
                for code, detail in figure_issues(row, prompt, aesthetic_profile == "period_idol", current_casting):
                    issues.append({"row": row_number, "reference": reference, "code": code, "detail": detail})
            if single and aesthetic_profile == "period_idol":
                missing = [label for label, rx in (("肤色", SKIN_ANCHOR), ("面料", FABRIC_ANCHOR), ("发型", HAIR_ANCHOR)) if not rx.search(prompt)]
                if missing:
                    warnings.append({
                        "row": row_number,
                        "reference": reference,
                        "code": "AESTHETIC_ANCHOR_MISSING",
                        "detail": f"人物提示词缺少{'、'.join(missing)}描述（精致年代偶像风要求写清肤色、面料与发型）",
                    })

                if not row.get("state_reason") and _find_positive_hit(DATED_WARDROBE, prompt):
                    warnings.append({"row": row_number, "reference": reference, "code": "WARDROBE_DATED_STYLE_OR_PALETTE_REVIEW",
                                     "detail": "按本剧年代、职业与场合复核衣装版型、鞋履和做工。"})
            if not single and not ANIMAL_BOARD.search(reference.removeprefix("角色-").removesuffix("CH")):
                if (cnt := GROUP_EXACT_COUNT.search(reference)) and not GROUP_EXACT_GUARD.search(prompt):
                    warnings.append({
                        "row": row_number,
                        "reference": reference,
                        "code": "GROUP_EXACT_HEADCOUNT_REMINDER",
                        "detail": f"群像名称指定了明确人数（{cnt[0]}），建议在提示词显式锁死“严格恰好{cnt[0]}，禁止多余背景人影”，并在实审逐一点数",
                    })
            if single:
                if inv := FIVE_VIEW_INVERTED.search(prompt):
                    issues.append({
                        "row": row_number,
                        "reference": reference,
                        "code": "FIVE_VIEW_LEFT_RIGHT_INVERTED",
                        "detail": inv[0],
                    })
                    continue
                if row.get("board_layout") == "five_view" or re.search(r"五视|三栏|三列", prompt):
                    if not (HEADLESS_CROP_ANCHOR.search(prompt) and HEADLESS_EXPLICIT.search(prompt)):
                        issues.append({
                            "row": row_number,
                            "reference": reference,
                            "code": "FIVE_VIEW_HEADLESS_CROP_MISSING",
                            "detail": "单人五视图提示词须显式写清锁骨/颈根裁切且头部/下巴完全不入画（左3背面头顶须留白不裁顶）",
                        })
            continue

        if reference.endswith("PR"):
            stem = reference[:-2]
            verdict = classify_bundled_prop(stem)
            if verdict == "REVIEW":
                warnings.append({
                    "row": row_number,
                    "reference": reference,
                    "code": "BUNDLED_PROP_REVIEW",
                    "detail": "名称含两件物品：若剧中会分开交接、特写或分属不同人物，拆成一物一图；同框陈设可保留",
                })
            bundled = verdict == "BLOCK"
            if bundled:
                entry = {
                    "row": row_number,
                    "reference": reference,
                    "code": "BUNDLED_INDEPENDENT_PROP_FORBIDDEN",
                    "detail": (
                        f"道具“{reference}”疑似将两件独立物件（手持/穿戴/文字/不同角色所有物）捆绑进同一张图，"
                        "须拆分为一物一图；确属始终一起出现、从不分开交接的单一物件组时，"
                        "在该行写 bundle_ok=true 与 bundle_reason 说明依据"
                    ),
                }
                reason = row.get("bundle_reason")
                if allow_bundled_props or (row.get("bundle_ok") is True and isinstance(reason, str) and reason.strip()):
                    entry["code"] = "BUNDLED_PROP_ACCEPTED_WITH_REASON" if not allow_bundled_props else entry["code"]
                    if isinstance(reason, str) and reason.strip():
                        entry["bundle_reason"] = reason.strip()
                    warnings.append(entry)
                else:
                    issues.append(entry)
                    continue

            if DENSE_TEXT_PROP_REF.search(stem):
                if not re.search(r"大字|简短|极简|留白|少量|单日|仅.*行|虚化|折角", prompt):
                    warnings.append({
                        "row": row_number,
                        "reference": reference,
                        "code": "DENSE_TEXT_PROP_SIMPLIFY_REMINDER",
                        "detail": "高风险密集文字/表格/挂历类道具建议显式采用极简大字+留白构图并锁定本剧真实/中性地名，严防次要行出 AI 伪字或地域穿帮",
                    })

        if reference.endswith("SC") and MERGED_SPACE_SCENE.search(reference):
            warnings.append({
                "row": row_number,
                "reference": reference,
                "code": "MERGED_SPACE_SCENE_WARNING",
                "detail": "疑似将两个独立子空间合并为一张场景图，建议核查是否应拆分为独立场景资产",
            })

        prose = LITERAL.sub(" ", prompt)
        if EVIDENCE.search(prose):
            issues.append({"row": row_number, "reference": reference, "code": "SCRIPT_CONTEXT_IN_PROMPT"})
            continue
        for clause in re.split(r"[，,。；;\r\n]", prose):
            action = ACTION.search(clause)
            if action and not EXCLUSION.search(clause[:action.start()]):
                issues.append({"row": row_number, "reference": reference, "code": "STORY_ACTION_IN_PROMPT"})
                break

    issues.extend(wardrobe_issues(batch))
    # Draft prompt-only reviews can omit the graph. Submissions always validate the full queue.
    problems = dependency_issues(batch)
    if current_casting and check_dependencies and any(
            isinstance(r, dict) and ("depends_on" in r or r.get("originalName") or r.get("parent_asset_id")) for r in batch):
        issues.extend(problems)
    warnings.extend(dependency_topology_warnings(batch, problems))
    return {
        "status": "FAIL" if issues else "PASS",
        "checked": len(batch),
        "issues": issues,
        "warnings": warnings,
    }


def current_casting_for_batch(batch_path):
    folder = batch_path.resolve().parent.parent
    if (batch_path.resolve() != folder / "state" / "base_image_prompt_batch.json"
            or not (folder / "handoff.json").is_file()):
        return True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "humanoid-one-click" / "scripts"))
    import text_handoff
    if text_handoff.load(folder / text_handoff.MANIFEST)["schema"] in (
        text_handoff.FEATURED_SCHEMA, text_handoff.SCENE_SCHEMA, text_handoff.CUT_REVIEW_SCHEMA
    ):
        return True  # Preserve the V7/V8/V9 standalone prompt preflight.
    return text_handoff.check_files(folder)["schema"] in text_handoff.FEATURED_SCHEMAS


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path, help="JSON array with reference and actual prompt fields")
    parser.add_argument("--submissions", type=Path, help="按导演键校验实际送模的 key/imagegenArgs 子批次")
    parser.add_argument("--normalize-out", type=Path, help="将校验通过的送模子批次同步补齐 referenced_image_paths 与 image 字段后写出")
    parser.add_argument("--verify-receipts", type=Path, help="核对生图执行回执（run-result.json 或目录），拦截衍生图误走纯 T2I")
    parser.add_argument("--require-all-derived-receipts", action="store_true", help="要求队列中全部带 depends_on 的衍生项均有对应图生图回执")
    parser.add_argument("--manifest", type=Path, help="核对换装所用同人同龄母版的采用清单")
    parser.add_argument("--asset-plan", action="store_true", help="只读预览当前文字队列的低频资产与重点身份，不提交生成")
    parser.add_argument("--storyboard", type=Path, help="现行分镜 MD，默认批次的上级项目目录/分镜.md")
    parser.add_argument("--project-config", type=Path, help="默认批次同目录的 project_config.json")
    parser.add_argument("--cast", type=Path, help="默认优先读取批次同目录的 cast_coverage.json")
    parser.add_argument("--registry", type=Path, help="未冻结的导演工作区可指定资产登记以解析真实母版与选角")
    parser.add_argument("--allow-bundled-props", action="store_true", help="Downgrade bundled prop check to warning (legacy audits only)")
    parser.add_argument("--aesthetic-profile", choices=("period_idol", "project"), default="project",
                        help="Default project follows V2.1.6 script-faithful aesthetics; pass period_idol only when explicitly chosen")
    args = parser.parse_args()
    try:
        if args.asset_plan:
            # Reuse the same canonization as freeze when working on a draft batch.
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "humanoid-one-click" / "scripts"))
            import text_handoff as handoff
            storyboard = (args.storyboard or args.batch.parent.parent / "分镜.md").read_text(encoding="utf-8-sig")
            config = handoff.load(args.project_config or args.batch.parent / "project_config.json")
            cast_path = args.cast or args.batch.parent / "cast_coverage.json"
            cast = handoff.load(cast_path) if args.cast or cast_path.is_file() else None
            queue = handoff.load(args.batch)
            if args.registry or any("required_for_episodes" not in row for row in queue):
                registry = handoff.load(args.registry) if args.registry else None
                queue = handoff.queue_rows(queue, registry, handoff.collect_usage(handoff.episode_parts(storyboard)), cast=cast)
            print(json.dumps(review_asset_plan(queue, config, storyboard, cast=cast, v260=True), ensure_ascii=False, indent=2))
            return 0
        batch = json.loads(args.batch.read_text(encoding="utf-8-sig"))
        current_casting = current_casting_for_batch(args.batch)
        if args.verify_receipts:
            from submission_checks import verify_execution_receipts
            receipt_report = verify_execution_receipts(
                batch, args.verify_receipts, require_all_derived=args.require_all_derived_receipts,
                manifest_path=args.manifest
            )
            print(json.dumps({"status": "PASS", **receipt_report}, ensure_ascii=False))
            return 0
        if args.submissions:
            from submission_checks import check_submissions, normalize_submissions
            result = check_submissions(batch, args.submissions, args.manifest, args.aesthetic_profile,
                                       allow_bundled_props=args.allow_bundled_props, current_casting=current_casting)
            if result["status"] == "PASS" and args.normalize_out:
                normalized = normalize_submissions(json.loads(args.submissions.read_text(encoding="utf-8-sig")),
                                                   base_dir=args.submissions.parent)
                args.normalize_out.parent.mkdir(parents=True, exist_ok=True)
                args.normalize_out.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                result["normalized_out"] = str(args.normalize_out)
        else:
            result = check_batch(batch, allow_bundled_props=args.allow_bundled_props,
                                 aesthetic_profile=args.aesthetic_profile, current_casting=current_casting)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {"status": "FAIL", "checked": 0, "issues": [{"code": "BATCH_READ_ERROR", "detail": str(exc)}]}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
