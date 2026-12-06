"""Recognize unfilled direction and phrases emitted by old automatic camera fallbacks."""
from __future__ import annotations

import re

from dialogue_direction import MARK
from shot_evidence import QUOTES


# These exact instructions have written outcomes into locked shots (including a
# completed handoff where the character actually withdrew the offered object).
GENERIC_ACTION_CAMERA = "摄影机在行动轴同侧起幅，沿唯一动作方向跟拍，视线和呼吸随源事件变化，结果落定后落幅。"
GENERIC_SINGLE_ACTION_CAMERA = "摄影机在行动轴同侧起幅，视线和呼吸随源事件变化，结果后落幅。"
GENERIC_HANDOFF_CAMERA = "摄影机在行动轴同侧起幅，交接双方手部保持在动作通道内，沿唯一动作方向跟拍，结果后落幅。"
GENERIC_VFX_BOILERPLATE = "特效按源点→路径→接触→结果；交互光不遮脸。"
OLD_FALLBACKS = (
    GENERIC_ACTION_CAMERA, GENERIC_SINGLE_ACTION_CAMERA, GENERIC_HANDOFF_CAMERA, GENERIC_VFX_BOILERPLATE,
    "摄影机同侧起幅，视线与呼吸承接语义，落点后落幅。",
    "摄影机固定在行动轴同侧，以中景完整呈现起势、接触和结果，在接触结果处收镜。",
    "摄影机保持在行动轴同侧，仅沿道具从原持有者到接收者的路径短距横移，道具落手收镜。",
    "摄影机在人物同侧小幅推进，人物反应与界面依次入焦，界面稳定后收镜。",
    "摄影机位于行动轴同侧，与移动主体平行跟移，保持屏幕运动方向，主体到达落点收镜。",
    "摄影机从既定轴侧的环境中景缓慢推进至主体，空间关系清楚后收镜。",
    "摄影机位于行动轴同侧，随主体动作小幅摇移，动作落点收镜。",
    "行动轴同侧固定中景，保持主体和动作结果清楚，动作落点收镜。",
    "行动轴同侧固定单人近景，保持面部和当前动作清楚，反应落定收镜。",
)
FIELD = r"(?:摄影机(?:位|运动)?|机位|镜头(?:运动|收点|结尾)?|运镜|转场|声源|声音|音效|同期声|收镜(?:点)?|收点|切点)"
UNFILLED = r"(?:待填(?:写)?|待补(?:充)?|待定|待设计|TBD|TODO|按需(?:选择|处理)?|按(?:原文|剧情|情绪)(?:需要|处理|决定))"
PLACEHOLDER = re.compile(
    "|".join(re.escape(s.rstrip("。")) for s in OLD_FALLBACKS)
    + rf"|{FIELD}\s*[：:]?\s*{UNFILLED}(?=$|[。；，、！？;,.!?\s】>）)])", re.I,
)
# Formal MD quotes dialogue. Older cards may have an explicitly labelled but
# unquoted utterance or a screenplay name followed by a colon. Hide its clause
# as well, so a crew member can actually say “机位待定” in a film-set story.
UNQUOTED_SPEECH = re.compile(
    r"(?:说(?:道)?|问(?:道)?|答(?:道)?|喊(?:道)?|念(?:道)?|复述|低声道|旁白|内心声|VO|OV|OS)"
    r"\s*[：:]\s*[^。！？；;\n\ufffc]+", re.I,
)
NAMED_LINE = re.compile(r"(^|[。！？；;]\s*)([\u3400-\u9fff]{1,8})[：:]([^。！？；;\n\ufffc]+)")
PRODUCTION_LABEL = re.compile(FIELD + r"|画面|镜内|动作|摄影|剪辑|音响|特写|近景|中景|全景|远景|固定|直切|镜尾|灯光|构图|景别|音轨|镜语|备注|说明|提示|描述|设计|收尾|声画|特效")
CARD_SHOT = re.compile(
    r"(?ms)^镜头[ \t]*(\d+)[ \t]*[：:][ \t]*(.*?)(?=^(?:时长[：:]|镜头[ \t]*\d+[ \t]*[：:]|\*+[ \t]*分镜\d+)|\Z)"
)


def instruction_prose(body: str) -> str:
    """Isolate instructions from quoted speech, visible lettering and asset keys."""
    plain = MARK.sub("", QUOTES.sub("\ufffc", body))
    plain = UNQUOTED_SPEECH.sub("\ufffc", plain)

    def keep_direction(match: re.Match) -> str:
        return match[0] if PRODUCTION_LABEL.search(match[2]) else match[1] + "\ufffc"

    return NAMED_LINE.sub(keep_direction, plain)


def find_placeholder(body: str) -> str | None:
    """Return the exact unfilled instruction for a director to repair."""
    if not PLACEHOLDER.search(body):
        return None
    match = PLACEHOLDER.search(instruction_prose(body))
    return match[0] if match else None


def card_placeholders(direct: str):
    """Report unresolved shots in a Seedance execution zone, including wrapped lines."""
    for shot in CARD_SHOT.finditer(direct):
        if unresolved := find_placeholder(shot[2]):
            yield int(shot[1]), unresolved
