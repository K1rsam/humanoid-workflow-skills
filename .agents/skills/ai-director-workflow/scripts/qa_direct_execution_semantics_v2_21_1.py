#!/usr/bin/env python3
"""Reject backend-state leakage and contradictory compact-shot grammar."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from shot_authoring import card_placeholders
from humanoid_prompt_quality import (
    PREFIX_LINE, SHOT_LINE, audit_prefix, audit_shot, explicit_shot_bindings_required, without_literal_text,
)

DIRECT_MARKER = "【Seedance直接执行区｜整段复制】"
SHOT_RE = SHOT_LINE
INTERNAL_SLOT_RE = re.compile(r"(?<![A-Za-z0-9])(?:H|C)\d+(?:\s*[→>-]\s*(?:H|C)\d+)?(?![A-Za-z0-9])", re.I)
INTERNAL_SLOT_LABEL_RE = re.compile(r"(?:首现|定位)\s*(?:H\s*/\s*C|H|C)\s*码", re.I)
EDIT_ENUM_RE = re.compile(r"\b(?:MATCH_CONTINUE|EDITORIAL_CUT|SCENE_BREAK)\b", re.I)
CANONICAL_HASH_RE = re.compile(r"canonical(?:[_\s-]*(?:state[_\s-]*)?hash|哈希)", re.I)
INTERNAL_PHASE_RE = re.compile(r"(?:阶段|phase)\s*[=＝:：]", re.I)
PREVIOUS_CARD_DONE_RE = re.compile(r"上卡已毕")
CLEAN_SINGLE_RE = re.compile(r"clean\s*single|净单人|干净单人", re.I)
RELATION_SINGLE_RE = re.compile(r"关系单人|dirty\s*OTS|过肩", re.I)
FOREGROUND_SHOULDER_RE = re.compile(r"关系单人|dirty\s*OTS|虚焦肩外|(?<!无)(?:虚焦)?前景肩", re.I)
CHARACTER_HANDLE_RE = re.compile(r"([\u4e00-\u9fffA-Za-z0-9_]+)@\[[^\]]+CH\]")
FIRST_APPEARANCE_HANDLE_RE = re.compile(
    r"([\u4e00-\u9fffA-Za-z0-9_]+)@\[[^\]]+CH\][^，。；\n]{0,12}第一次入镜"
)
PROP_TRANSFER_RE = re.compile(r"塞回|塞过去|塞给|递给|交给|还给|退回|接过|交接|各递|一并接")
SINGLE_CLOSE_RE = re.compile(r"(?:关系)?单人(?:反应)?近景|clean\s*single|净单人近景|干净单人近景", re.I)
WIDE_START_RE = re.compile(r"(?:中景|中远景|全景|远景)起幅")
CLOSE_TRANSITION_RE = re.compile(
    r"(?:中景|中远景|全景|远景)起幅[^。；\n]{0,24}(?:推进|推近|前移|收紧|切换)"
    r"(?:至|到|成|为|进入)[^，。；\n]{0,8}(?:单人)?(?:反应)?近景"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def direct_zone(text: str) -> str:
    return text.split(DIRECT_MARKER, 1)[1] if DIRECT_MARKER in text else ""


def validate_text(text: str, label: str = "<memory>") -> list[dict]:
    raw_direct = direct_zone(text)
    direct = without_literal_text(raw_direct)
    if not direct:
        return [{"code": "DIRECT_EXECUTION_ZONE_MISSING", "file": label}]
    issues: list[dict] = []
    for match in INTERNAL_SLOT_RE.finditer(direct):
        issues.append({"code": "INTERNAL_POSITION_SLOT_LEAK", "file": label, "evidence": match.group(0)})
    for match in INTERNAL_SLOT_LABEL_RE.finditer(direct):
        issues.append({"code": "INTERNAL_POSITION_SLOT_LEAK", "file": label, "evidence": match.group(0)})
    for match in EDIT_ENUM_RE.finditer(direct):
        issues.append({"code": "EDIT_INTERFACE_ENUM_LEAK", "file": label, "evidence": match.group(0)})
    for match in CANONICAL_HASH_RE.finditer(direct):
        issues.append({"code": "CANONICAL_HASH_LEAK", "file": label, "evidence": match.group(0)})
    for match in INTERNAL_PHASE_RE.finditer(direct):
        issues.append({"code": "INTERNAL_ACTION_PHASE_LEAK", "file": label, "evidence": match.group(0)})
    for match in PREVIOUS_CARD_DONE_RE.finditer(direct):
        issues.append({"code": "RELATIVE_TERMINAL_SHORTHAND_LEAK", "file": label, "evidence": match.group(0)})

    issues.extend({"code": "AUTHOR_SHOT_REQUIRED", "file": label, "shot": shot, "evidence": value}
                  for shot, value in card_placeholders(raw_direct))
    for match in SHOT_RE.finditer(direct):
        shot = int(match.group(1))
        body = match.group(2)
        clean = bool(CLEAN_SINGLE_RE.search(body))
        if clean and FOREGROUND_SHOULDER_RE.search(body):
            issues.append({"code": "CLEAN_SINGLE_FOREGROUND_SHOULDER_CONFLICT", "file": label, "shot": shot})
        if clean:
            focal_match = CHARACTER_HANDLE_RE.search(body.split("，", 1)[0])
            focal_name = focal_match.group(1) if focal_match else ""
            other_first = [
                match.group(1) for match in FIRST_APPEARANCE_HANDLE_RE.finditer(body)
                if focal_name and match.group(1) != focal_name
            ]
            if other_first:
                issues.append({
                    "code": "CLEAN_SINGLE_OTHER_CHARACTER_APPEARANCE_CONFLICT",
                    "file": label,
                    "shot": shot,
                    "characters": sorted(set(other_first)),
                })
        if clean and PROP_TRANSFER_RE.search(body):
            issues.append({"code": "CLEAN_SINGLE_PROP_TRANSFER_CONFLICT", "file": label, "shot": shot})
        if SINGLE_CLOSE_RE.search(body) and WIDE_START_RE.search(body) and not CLOSE_TRANSITION_RE.search(body):
            issues.append({"code": "SINGLE_CLOSEUP_WIDE_START_CONFLICT", "file": label, "shot": shot})
    return issues


def evaluate_project(project_root: str | Path) -> dict:
    root = Path(project_root)
    cards = sorted((root / "episodes").glob("EP*/cards/*.md"))
    issues: list[dict] = []
    artifacts = []
    state = root / "state"
    check_bindings = False
    try:
        check_bindings = explicit_shot_bindings_required(state)
    except (OSError, ValueError) as exc:
        issues.append({"code": "PROJECT_CONFIG_INVALID", "detail": str(exc)})
    planned_cards = {}
    if check_bindings:
        plan_path = state / "production_plan.json"
        try:
            production = json.loads(plan_path.read_text(encoding="utf-8-sig"))
            for item in production["cards"]:
                card_id = item["id"]
                if (
                    not isinstance(card_id, str) or not card_id
                    or card_id in planned_cards or not isinstance(item["shots"], list)
                ):
                    raise ValueError(f"无效或重复的片段 {card_id}")
                planned_cards[card_id] = item["shots"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            issues.append({"code": "HUMANOID_SHOT_BINDING_PLAN_INVALID", "detail": str(exc)})
    if not cards:
        issues.append({"code": "FORMAL_CARDS_MISSING", "file": "episodes/EP*/cards/*.md"})
    for path in cards:
        relative = path.relative_to(root).as_posix()
        artifacts.append({"path": relative, "sha256": _sha256(path)})
        text = path.read_text(encoding="utf-8")
        issues.extend(validate_text(text, relative))
        if check_bindings:
            direct = direct_zone(text)
            prefix = PREFIX_LINE.search(direct)
            issues.extend({**issue, "file": relative} for issue in audit_prefix(prefix[2] if prefix else ""))
            shots = list(SHOT_RE.finditer(direct))
            expected_shots = planned_cards.get(path.stem)
            if expected_shots is None or len(expected_shots) != len(shots):
                issues.append({"code": "HUMANOID_SHOT_BINDING_PLAN_COVERAGE", "file": relative})
                continue
            for index, (shot, planned) in enumerate(zip(shots, expected_shots), 1):
                expected = planned.get("visible_asset_refs") if isinstance(planned, dict) else None
                if int(shot[1]) != index or expected is None:
                    issues.append({"code": "HUMANOID_SHOT_BINDING_PLAN_INVALID", "file": relative, "shot": index})
                for issue in audit_shot(shot[2], expected):
                    issues.append({**issue, "file": relative, "shot": index})
    if check_bindings:
        for card_id in sorted(planned_cards.keys() - {path.stem for path in cards}):
            issues.append({"code": "HUMANOID_SHOT_BINDING_PLAN_COVERAGE", "card": card_id})
    return {
        "workflow_version": "2.21.1",
        "status": "PASS" if not issues else "FAIL",
        "formal_cards": len(cards),
        "formal_artifacts": artifacts,
        "hard_failures": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="V2.21.1 direct-execution semantic gate")
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    result = evaluate_project(args.project)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        report = Path(args.report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
