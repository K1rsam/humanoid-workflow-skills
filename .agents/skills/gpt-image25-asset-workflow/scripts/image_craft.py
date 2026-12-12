"""Compile technical directions for one frozen image row without mutating its story text."""
from __future__ import annotations

import re

from check_base_image_prompts import (
    LITERAL, _find_positive_hit, age_bounds, is_single_character, subject_evidence,
    CASTING_FIELDS, validate_design_row,
)


MEDIUM = {
    "live_action": "仿真人摄影质感，尺度、材质和光线符合实景。",
    "2d": "沿用本剧二维画风，线条、形状和色块层次统一。",
    "3d": "沿用本剧三维造型，体块、表面材质和受光层次统一。",
}
PANEL_NAME = re.compile(r"系统(?:面板|界面|浮窗|光[屏幕])|(?:悬浮|任务|属性|进度|奖励|交易)(?:面板|光[屏幕])|HUD", re.I)
TRANSPARENT = re.compile(r"(?:真|全)?透明(?:背景|底图?|画布|通道)|背景(?:为|采用|保持)?(?:真|全)?透明|RGBA透明")
SOLID = re.compile(r"不透明(?:背景|底图?|画布)|纯色(?:底|背景)|背景(?:为|采用|保持)?(?:不透明|纯色)")
PROP_GRID = re.compile(
    r"(?:四|九|4|9)宫格(?:拼[图板]|分屏|展示|排版|构图|呈现|硬拼|排列|布局|$)"
    r"|(?:三|四|五|六|七|八|九|[3-9])(?:个|种)?状?态(?:同[板图台]|并列|拼[板图])"
)
TEXT = "仅逐字保留指定的画内原文与读数，主字清晰，次要细字化作不可读的笔触或刻度，不补写内容。"


def is_panel(row: dict) -> bool:
    """Screen graphics only. A physical switch panel is an ordinary prop."""
    key = str(row.get("reference", ""))
    if not key.endswith("PR"):
        return False
    subtype = str(row.get("sub_type") or row.get("asset_kind") or "").lower().replace("_", "-")
    if subtype in {"panel", "system-panel", "panel-solid", "panel-rgba", "hud"}:
        return True
    return bool(PANEL_NAME.search(key) or re.match(r"^\s*(?:【)?(?:系统面板|悬浮界面|HUD)\b",
                                                 str(row.get("prompt", "")), re.I))


def _single(row):
    if row.get("board_layout") in {"extras", "group", "group_board", "animal"}:
        return False
    return is_single_character(row["reference"], kind=row.get("asset_kind"), board_layout=row.get("board_layout"))


def _child(row):
    stage = str(row.get("age_stage") or "").lower()
    return stage in {"infant", "baby", "toddler", "child", "儿童", "幼年", "童年", "婴儿", "幼儿"}


def render_design(row):
    """Produce the visible V12 design before signing. Never append observations, sources or peers."""
    design = row["casting_design"]
    parts = [design[key] for key in CASTING_FIELDS]
    signature = row.get("wardrobe_signature")
    if signature and not any(signature in part for part in parts):
        parts.insert(3, signature)
    return "".join(part.strip().rstrip("。") + "。" for part in parts)


def _character(row, text):
    if not _single(row):
        return ["保持各主体的数量、个体特征和轮廓，彼此不遮挡。"]
    rules = []
    age = age_bounds(row.get("age"))
    if age and not subject_evidence(row["reference"], text)[0]:
        current = str(age[0]) if age[0] == age[1] else f"{age[0]}–{age[1]}"
        rules.append(f"本图主体{current}岁，面貌和体态符合当前年龄。")
    stage = str(row.get("age_stage") or "").lower()
    if _child(row) or (age and age[0] < 18) or stage in {"teen", "minor", "teenager", "adolescent", "未成年", "少年"}:
        rules.append("按实际年龄塑造自然比例与日常穿着，保留稚龄特征。")
    elif (age and age[0] >= 60) or stage in {"elder", "elderly", "senior", "老年"}:
        rules.append("用面部软组织、颈部与手部的自然年龄感和站姿表现年岁，避免年轻面孔配白发。")
    if row.get("board_layout") == "five_view" or "五视" in text:
        rules.append("左三背身与右侧两张头像完整保留发顶，最高头饰上方各留约12%–15%净空。")
    # A previously compiled board header names the right portrait column, not a one-sided accessory.
    styling = text.replace("右侧两张头像", "") if "casting_design" in row else text
    if re.search(r"单侧|单肩|斜挎|偏分|[左右](?:侧|肩|耳|手|腰|眉|脸|臂|腕)", styling):
        rules.append("配件始终在本人同一侧，原地转身180°后正背视图中的画面左右对调。")
    if any(parent.endswith("CH") for parent in row.get("depends_on") or []):
        if row.get("same_age_as"):
            rules.append("沿用同龄母版的骨相、五官间距、发际线和头身比例。")
        else:
            rules.append("继承本人母图的辨识特征，面貌与身形服从本状态年龄。")
        if row.get("wardrobe_continuity_reason"):
            rules.append("沿用本场连续衣装，仅改变指定的局部状态。")
        elif row.get("wardrobe_signature") or "换装" in row["reference"]:
            rules.append("以本状态衣装为准，领口、袖口和配件逐处匹配，排除母图旧装残留。")
    return rules


def _scene(row, text):
    rules = ["16:9单机位满幅空景，无黑边、路人剪影或人物倒影，前中后景清晰。"]
    if any(parent.endswith("SC") for parent in row.get("depends_on") or []):
        rules.append("以母图为准保持固定地标、通道和陈设的相对位置，视角与时段只按本次设定变化。")
    time = row["reference"] + text
    if re.search(r"日景|晨景|白天|清晨|午后|日间|正午", time) and not re.search(r"夜|黄昏|傍晚", time):
        if not re.search(r"点燃|点亮|燃着|亮着|烛光|明火|烛火|火焰|燃灯|长明灯|常亮|点灯|灯火", text):
            rules.append("自然日光为主，已有装饰性灯笼、烛台保持熄灭。")
    return rules


def _prop(row, text, transparent):
    if _find_positive_hit(PROP_GRID, text):
        raise ValueError("PROP_STATE_LAYOUT_CONFLICT 请把多态拼板拆成同一物件的一至两态自然陈列")
    rules = []
    if is_panel(row):
        # Keep the motif, material and information hierarchy authored by the director.
        if not (re.search(r"框|包边|边饰|镶边|边缘", text)
                and re.search(r"铜|铁|金|银|木|钢|玉|石|晶|玻璃|搪瓷|陶|釉|瓷|螺钿|贝母|纸|革|纱|绸|漆|钛|铝|树脂|竹|塑料|珐琅|布|皮|墨|水彩|霓虹|像素", text)
                and re.search(r"纹|徽|图腾|标志|图标|印记|顶冠|剪影|浮雕|标识", text)
                and re.search(r"分区|分栏|[上中下左右顶底主副](?:区|栏|层|部|方|列|格)|标题区|进度[格条]|数值区|读数区", text)):
            raise ValueError("PANEL_DESIGN_REQUIRED 请写清本剧情境下的边框材质、主题纹样或图标及信息分区")
        if transparent:
            rules.append("框外为真透明通道，收净外缘，光效限在框内，无外溢灰雾和棋盘格。")
        else:
            rules.append("面板完整置于高反差不透明纯色底，框外无烟雾、光晕或颗粒。")
    else:
        rules.append("干净不透明纯色底，同一件物品至多自然并置两种状态，保持同尺度和朝向。")
    if any(parent.endswith("PR") for parent in row.get("depends_on") or []):
        rules.append("对照母图保留同一物件的形制、材质和标记，仅更新指定状态。")
    if is_panel(row) or re.search(r"画内原文|文字|账|合同|票据|信件|读数|金额|牌匾|门牌|姓名|标签|证件", row["reference"] + row["prompt"]):
        rules.append(TEXT)
    return rules


def compile_prompt(row: dict, *, medium: str, transparent: bool = False) -> str:
    """Append only production constraints, never script evidence or a guessed subject."""
    prompt = row.get("prompt")
    key = row.get("reference")
    if not isinstance(prompt, str) or not prompt.strip() or not isinstance(key, str) or not key.endswith(("CH", "SC", "PR")):
        raise ValueError("需要导演队列的 reference 和非空 prompt")
    if medium not in MEDIUM:
        raise ValueError("未知媒介，请使用 live_action、2d 或 3d")
    # Literal on-screen text must never be interpreted as a drawing instruction.
    text = LITERAL.sub(" ", re.sub(r"(?m)^\s*画内原文[｜|].*$", "", prompt))
    if transparent and not is_panel(row):
        raise ValueError("透明输出仅用于本次明确要求的系统面板")
    subtype = str(row.get("sub_type") or "").lower().replace("_", "-")
    if transparent and (subtype == "panel-solid" or _find_positive_hit(SOLID, text)):
        raise ValueError("TRANSPARENCY_CONFLICT 真透明用途与纯色底板设计冲突")
    if not transparent and (_find_positive_hit(TRANSPARENT, text) or subtype == "panel-rgba"):
        raise ValueError("TRANSPARENCY_CONFLICT 请核对透明用途及本次输出参数")
    kind = row.get("asset_kind")
    if kind == "layout":
        rules = ["白底站位线稿，脸区以不透明纯白遮挡，保留开镜位置与方向。"]
    elif kind == "opening_reference":
        rules = [MEDIUM[medium], "只保留开镜时在场的主体和状态，按已审布局核对位置。"]
    elif key.endswith("CH"):
        if "casting_design" in row:
            validate_design_row(row, medium=medium)
        rules = [MEDIUM[medium], *_character(row, text)]
        if "casting_design" in row:
            rules.append({
                "live_action": "精品剧定妆照，正脸和斜侧脸保留自然肤质、眼神焦点及中间调，发丝与衣料纹理分开。",
                "3d": "精品三维角色设定，眉弓与面颊体块清楚，发束转折与面料受光分层。",
                "2d": "精品二维角色设定，五官和发束用简明线形概括，色块与轮廓清晰。",
            }[medium])
            rules.append("正侧脸口鼻清楚无遮挡，双手放松空置。")
            if row.get("depends_on"):
                rules.append("参考脸部时分开核对发区、衣领与肩线，发型、状态和衣装按本图设计。")
    elif key.endswith("SC"):
        rules = [MEDIUM[medium], *_scene(row, text)]
    else:
        rules = [MEDIUM[medium], *_prop(row, text, transparent)]
    suffix = "\n" + "".join(rules)
    return prompt if prompt.endswith(suffix) else prompt + suffix


def q_strip_prompt(row: dict) -> str:
    """Q is a separate, explicitly requested derivative of an approved character board."""
    key = row.get("reference", "")
    if not key.endswith("CH") or not _single(row):
        raise ValueError("Q 条只适用于单人人物母图")
    age = age_bounds(row.get("age"))
    ages, _ = subject_evidence(key, row.get("prompt", ""))
    if age:
        ages.append(age)
    stage = str(row.get("age_stage") or "").lower()
    if _child(row) or any(lo <= 12 for lo, _ in ages):
        raise ValueError("CHILD_ALREADY_Q_NO_EXTRA_PAIR 儿童不另做 Q 条")
    if not ages and stage not in {"teen", "teenager", "adult", "elder", "elderly", "senior", "成年", "老年"}:
        raise ValueError("Q 条须先核准当前人物年龄阶段")
    return ("1:3竖条，单人Q版正面全身。依照已采用的本人参考图保留脸型、发式、年龄特征、"
            "服装配色及配件方位，适度概括比例。头饰至鞋底完整居中，纯净浅底，无文字和分栏。")
