"""Bind the independent reader's retained editing choices to the actual shot text."""

import re


def check(condition, message):
    if not condition:
        raise ValueError(message)


def evidence_text(text):
    return re.sub(r"\s+", "", re.sub(r"@\[[^\]]+\]", "", text))


def direction_findings(text, inspect):
    findings = inspect(text)
    hard = findings["hard_errors"]
    check(not hard, "演法与实词冲突，先修改对应镜头：" + str(hard[:4]))
    lines = text.splitlines()
    by_episode = {}
    for item in findings["review_candidates"]:
        episode = item["episode"]
        first, last = item["line"], item["end_line"]
        check(1 <= first <= last <= len(lines), f"镜号超出正文 {item['id']}")
        # A scene-level finding may skip intervening shots.
        targets = item.get("shot_lines") or [first]
        bodies = []
        for number in targets:
            check(first <= number <= last, f"镜组成员超出候选范围 {item['id']}")
            match = re.search(r"镜头\s*\d+[：:]\s*(.+)", lines[number - 1])
            if match:
                bodies.append(evidence_text(match[1]))
        check(bodies, f"复审项未定位到镜头正文 {item['id']}")
        entries = by_episode.setdefault(episode, {})
        check(item["id"] not in entries, f"复审项重名 {item['id']}")
        entries[item["id"]] = (item["scene"], item["code"], bodies)
    return by_episode


def reviewed_choices(row, scope, findings):
    pending = {key: value for episode in scope for key, value in findings.get(episode, {}).items()}
    decisions = row.get("direction_review", [])
    check(isinstance(decisions, list), "direction_review 应为逐场复审记录列表")
    for decision in decisions:
        check(isinstance(decision, dict), "镜头复审记录格式不符")
        ids, witness = decision.get("ids"), decision.get("witness")
        check(isinstance(ids, list) and ids and all(isinstance(k, str) for k in ids)
              and len(set(ids)) == len(ids) and all(k in pending for k in ids),
              f"复审项已变更、重复或不在本批 {ids}")
        check(len({pending[k][:2] for k in ids}) == 1, "仅可同场合并同类镜头复审")
        check(isinstance(witness, str) and witness in ids, "缺少已读的代表镜头编号")
        excerpt, reason = decision.get("excerpt"), decision.get("reason")
        check(isinstance(excerpt, str) and len(re.findall(r"[\w]", evidence_text(excerpt))) >= 4
              and any(evidence_text(excerpt) in body for body in pending[witness][2]),
              f"提供代表镜头里至少四个字的实际短句 {witness}")
        check(isinstance(reason, str) and reason.strip() not in {"", "通过", "已审", "保留", "PASS", "OK"},
              f"写明此处保留的动作、反应或切镜依据 {witness}")
        for key in ids:
            del pending[key]
    check(not pending, "存在未决镜头，请独审实际画面：" + str(list(pending)[:8]))
    return decisions
