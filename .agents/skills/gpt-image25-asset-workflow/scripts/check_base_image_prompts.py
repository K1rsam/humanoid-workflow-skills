#!/usr/bin/env python3
"""Check the text actually queued for Humanoid base-image generation against the selected project aesthetic."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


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
    r"毛呢|呢子|花呢|针织|羊毛|灯芯绒|府绸|的确良|真丝|丝绸|仿丝|乔其纱|哔叽|华达呢|皮革|小羊皮|麂皮|棉麻|亚麻|"
    r"卡其|斜纹|牛仔|涤卡|帆布|精纺|绒面|雪纺|天鹅绒"
)
HAIR_ANCHOR = re.compile(r"发型|辫|卷发|短发|马尾|刘海|盘发|背头|侧分|寸头|发卡|发箍|发圈|波浪|齐肩|内扣")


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


def check_batch(batch: object, *, allow_bundled_props: bool = False, aesthetic_profile: str = "period_idol") -> dict:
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
            if single and aesthetic_profile == "period_idol":
                missing = [label for label, rx in (("肤色", SKIN_ANCHOR), ("面料", FABRIC_ANCHOR), ("发型", HAIR_ANCHOR)) if not rx.search(prompt)]
                if missing:
                    warnings.append({
                        "row": row_number,
                        "reference": reference,
                        "code": "AESTHETIC_ANCHOR_MISSING",
                        "detail": f"人物提示词缺少{'、'.join(missing)}描述（精致年代偶像风要求写清肤色、面料与发型）",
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

    return {
        "status": "FAIL" if issues else "PASS",
        "checked": len(batch),
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path, help="JSON array with reference and actual prompt fields")
    parser.add_argument("--allow-bundled-props", action="store_true", help="Downgrade bundled prop check to warning (legacy audits only)")
    parser.add_argument("--aesthetic-profile", choices=("period_idol", "project"), default="period_idol",
                        help="Use project for a different locked visual style; technical checks apply to both")
    args = parser.parse_args()
    try:
        result = check_batch(json.loads(args.batch.read_text(encoding="utf-8-sig")), allow_bundled_props=args.allow_bundled_props, aesthetic_profile=args.aesthetic_profile)
    except (OSError, ValueError) as exc:
        result = {"status": "FAIL", "checked": 0, "issues": [{"code": "BATCH_READ_ERROR", "detail": str(exc)}]}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
