"""Bind each retained editorial decision to evidence in the rendered storyboard."""

import re
from dataclasses import dataclass


def check(condition, message):
    if not condition:
        raise ValueError(message)


def evidence_text(text):
    return re.sub(r"\s+", "", re.sub(r"@\[[^\]]+\]", "", text))


SHOT_RISKS = {"visual_space", "blocking_continuity", "sync_sound"}


@dataclass
class Target:
    scene: str
    code: str
    bodies: list
    cue: str
    dialogue: str


def direction_findings(text, inspect, *additional_inspectors):
    lines = text.splitlines()
    by_episode = {}
    for inspector in (inspect, *additional_inspectors):
        findings = inspector(text)
        hard = findings["hard_errors"]
        check(not hard, "发现需返修的实证缺陷（含演法与实词冲突），先修改对应镜头：" + str(hard[:4]))
        for item in findings["review_candidates"]:
            first, last = item["line"], item["end_line"]
            check(1 <= first <= last <= len(lines), f"镜号超出正文 {item['id']}")
            # The first member is the shot identified in the ID. Later members are
            # preserved solely to reproduce the V4 receipt's original check.
            targets = item.get("shot_lines") or [first]
            check(targets[0] == first, f"候选编号与标记镜不一致 {item['id']}")
            bodies = []
            cue = evidence_text(item.get("cue", ""))
            for number in targets:
                check(first <= number <= last, f"镜组成员超出候选范围 {item['id']}")
                match = re.search(r"镜头\s*\d+[：:]\s*(.+)", lines[number - 1])
                check(match, f"复审项未定位到镜头正文 {item['id']}")
                body = match[1]
                if item["code"] == "visual_space" and cue:
                    # An undeclared set can be identified only inside its asset handle.
                    body = body.replace(f"@[{cue}SC]", cue)
                bodies.append(evidence_text(body))
            entries = by_episode.setdefault(item["episode"], {})
            check(item["id"] not in entries, f"复审项重名 {item['id']}")
            entries[item["id"]] = Target(item["scene"], item["code"], bodies,
                                         cue, evidence_text(item.get("dialogue", "")))
    return by_episode


# These are prompts for the reader, with deliberately broad lexical checks for
# obviously unrelated answers. Judging whether an explanation is true is editorial work.
VOICE = r"声|音|听|喊|耳|低语|气口|尾字|压低|放轻|抬高|收尾|重读|轻读|咬|读重|放慢|拖长|停顿|断句|换气|哽|噎|吞|发颤|悄|语速|语气|调门|耳语|轻说|慢说|快说|抢话|打断|说轻|说重|silence|voice|whisper|pitch|stress|pause"
CUT = r"切|反打|反应|落幅|焦点|景别|视线|看清|看见|看到|特写|同框|给到|转向|镜内|停在|动作接|cut|reaction|focus"
QUESTIONS = {
    "HUMANOID_CUE_TOPIC_REVIEW": ("这句原话的声音落在哪里、为什么这样读", VOICE),
    "HUMANOID_DIALOGUE_SCAFFOLD_REVIEW": ("这一镜的声音或切镜让观众听见或看清什么", VOICE + "|" + CUT),
    "HUMANOID_RAPID_SINGLE_RUN_REVIEW": ("这次短切提供了哪个当下可见或可听的变化", CUT + "|" + VOICE),
    "visual_space": ("当镜用什么实物、光源或光影变化交代时空", r"光|影|灯|窗|门|亮|暗|晨|昼|夜|暮|天色|时空|时间|场景|地点|环境|方位|道具|景深|空间|布景|位置|室内|室外|墙|桌|柜|椅|床|灶|招牌|街|楼|屋|柱|院|树|河|钟|room|light|location"),
    "blocking_continuity": ("谁相对什么在何处，或怎样接住上一个动作", r"站|位|身|侧|轴|左|右|内|外|前|后|远|近|手|脚|接|动线|进|出|跨|走|退|迈|挡|对面|转向|朝向|门|桌|窗|block|axis|side"),
    "sync_sound": ("声音由谁或何物发出、何时听见或收住", VOICE + r"|响|敲|碰|踩|嗒|啪|咔|砰|铃|静|拍点|摩擦|回荡|入画|出画|sound|noise|ring"),
}


def check_focused_evidence(target, excerpt, reason, witness):
    if target.code == "visual_space" and target.cue:
        excerpt = excerpt.replace(f"@[{target.cue}SC]", target.cue)
    quote = evidence_text(excerpt)
    # A one-character reply can be valid. Category handles, punctuation, or a
    # line from elsewhere in the scene cannot locate a performance.
    check(any(c.isalnum() for c in quote) and quote in target.bodies[0],
          f"摘取代表镜头编号所指的当镜正文，不能借用组内另一镜 {witness}")
    if target.code in SHOT_RISKS and target.cue:
        # Match positions: sharing a common syllable elsewhere in this shot is insufficient.
        overlaps = any(q.start() < cue.end() and cue.start() < q.end()
                       for q in re.finditer(re.escape(quote), target.bodies[0])
                       for cue in re.finditer(re.escape(target.cue), target.bodies[0]))
        check(overlaps, f"摘句须落在本镜标记处「{target.cue}」，可直接摘短句或带上前后动作 {witness}")
    if target.dialogue:  # the topic finding points to one specific actor's turn
        check(quote in target.dialogue or quote in target.cue, f"摘本轮的演法或确切原话 {witness}")
    question, vocabulary = QUESTIONS[target.code]
    generic = re.fullmatch(r"(?:此处|本镜|该镜|镜头|画面|切镜|声音|站位|空间|表现|处理|经复核|的)*"
                           r"(?:合理|清楚|正确|成立|自然|可行|无误|没问题|符合要求|通过|应?保留)[。！.]*", reason.strip())
    check(not generic and re.search(vocabulary, reason, re.I)
          and evidence_text(reason).strip("。！？；，：:") != quote.strip("。！？；，：:"),
          f"独审理由须回答「{question}」，并说明本镜为何保留 {witness}")


def reviewed_choices(row, scope, findings, *, strict=True):
    pending = {key: value for episode in scope for key, value in findings.get(episode, {}).items()}
    decisions = row.get("direction_review", [])
    check(isinstance(decisions, list), "direction_review 应为逐场复审记录列表")
    for decision in decisions:
        check(isinstance(decision, dict), "镜头复审记录格式不符")
        ids, witness = decision.get("ids"), decision.get("witness")
        check(isinstance(ids, list) and ids and all(isinstance(k, str) for k in ids)
              and len(set(ids)) == len(ids) and all(k in pending for k in ids),
              f"复审项已变更、重复或不在本批 {ids}")
        check(len({(pending[k].scene, pending[k].code) for k in ids}) == 1, "仅可同场合并同类镜头复审")
        check(isinstance(witness, str) and witness in ids, "缺少已读的代表镜头编号")
        excerpt, reason = decision.get("excerpt"), decision.get("reason")
        target = pending[witness]
        check(isinstance(excerpt, str), f"缺少代表镜头摘句 {witness}")
        check(isinstance(reason, str) and reason.strip() not in {"", "通过", "已审", "保留", "PASS", "OK"},
              f"写明此处保留的动作、反应或切镜依据 {witness}")
        if strict:
            check(target.code in QUESTIONS, f"未定义的复审问题 {target.code}")
            if target.code in SHOT_RISKS:
                check(len(ids) == 1, f"时空、站位、同期声候选须逐个标记镜签收 {witness}")
            check_focused_evidence(target, excerpt, reason, witness)
        else:  # historical V4 acceptance allowed any member of the named group
            check(len(re.findall(r"[\w]", evidence_text(excerpt))) >= 4
                  and any(evidence_text(excerpt) in body for body in target.bodies),
                  f"提供代表镜头里至少四个字的实际短句 {witness}")
        for key in ids:
            del pending[key]
    check(not pending, "存在未决镜头，请独审实际画面：" + str(list(pending)[:8]))
    return decisions
