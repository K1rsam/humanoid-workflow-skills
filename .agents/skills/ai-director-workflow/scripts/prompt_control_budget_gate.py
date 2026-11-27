#!/usr/bin/env python3
"""Prompt-control budget gate for compact live-action dialogue cards.

This gate measures *control density*, not natural runtime.  Runtime remains the
responsibility of ``runtime_critical_path_gate.py``.  The defaults are intended
to stop a card from becoming a second screenplay/cinematography manual while
preserving source dialogue, canonical state and action causality.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


PROFILE = "COMPACT_LIVE_ACTION_DIALOGUE"

# Each tier is selected by the card/unit duration.  Limits are deliberately
# generous enough for the mandatory prefix and absolute state anchors, while a
# 300+ character instruction on every shot will fail deterministically.
DEFAULT_TIERS = (
    {"max_seconds": 10, "max_chars": 520, "max_sentences": 14,
     "max_character_mentions": 10, "max_mentions_per_character": 6},
    {"max_seconds": 15, "max_chars": 720, "max_sentences": 20,
     "max_character_mentions": 15, "max_mentions_per_character": 8},
    {"max_seconds": 20, "max_chars": 900, "max_sentences": 26,
     "max_character_mentions": 20, "max_mentions_per_character": 10},
    {"max_seconds": 30, "max_chars": 1250, "max_sentences": 36,
     "max_character_mentions": 28, "max_mentions_per_character": 14},
)

DEFAULT_SHOT_TIERS = (
    {"max_seconds": 2, "max_chars": 100},
    {"max_seconds": 5, "max_chars": 160},
    {"max_seconds": 10, "max_chars": 220},
)

ISSUE_BY_METRIC = {
    "char_count": "PROMPT_CONTROL_BUDGET_CHAR_COUNT",
    "sentence_count": "PROMPT_CONTROL_BUDGET_SENTENCE_COUNT",
    "character_mentions": "PROMPT_CONTROL_BUDGET_CHARACTER_MENTIONS",
    "mentions_per_character": "PROMPT_CONTROL_BUDGET_PER_CHARACTER_MENTIONS",
}


def _direct_zone(text: str) -> str:
    if "【Seedance直接执行区" in text:
        return text.split("【Seedance直接执行区", 1)[1]
    return text


def _countable_text(text: str) -> str:
    # Asset postfixes are compiler syntax, not extra visual instructions.  Keep
    # the visible entity name once, remove only the postfix payload.
    return re.sub(r"@\[[^\]\n]+(?:CH|SC|PR)\]", "", _direct_zone(text))


def _character_names(text: str, supplied=None) -> list[str]:
    names = {str(x).strip() for x in (supplied or []) if str(x).strip()}
    names.update(
        m.group("name").strip()
        for m in re.finditer(
            r"(?P<name>[\w\u4e00-\u9fff·-]{1,24})@\[(?P=name)CH\]", text
        )
        if m.group("name").strip()
    )
    # Longest first prevents a short alias from stealing occurrences that are
    # part of a longer registered name.
    return sorted(names, key=lambda value: (-len(value), value))


def _sentences(text: str) -> list[str]:
    parts = re.split(r"[。！？!?；;]+|\n+", text)
    result = []
    for part in parts:
        value = part.strip()
        if not value:
            continue
        if re.fullmatch(r"(?:时长\s*[：:]\s*\d+(?:\.\d+)?秒|[\w.-]+)", value):
            continue
        result.append(value)
    return result


def _shot_blocks(text: str) -> tuple[list[dict], list[dict]]:
    """Pair each shot with the immediately preceding duration header.

    Continuation lines belong to the current shot until the next duration or
    shot header.  Both ASCII and Chinese full-width colons are accepted.
    """
    duration_re = re.compile(r"^\s*时长\s*[：:]\s*(\d+(?:\.\d+)?)\s*秒\s*$")
    shot_re = re.compile(r"^\s*镜头\s*([一二三四五六七八九十0-9]+)\s*[：:]\s*(.*)$")
    pending_duration = None
    shots = []
    issues = []
    current = None
    for line_number, raw in enumerate(_direct_zone(text).splitlines(), 1):
        duration_match = duration_re.match(raw)
        if duration_match:
            if pending_duration is not None:
                issues.append({
                    "code": "PROMPT_CONTROL_BUDGET_SHOT_DURATION_PAIRING",
                    "line": line_number,
                })
            pending_duration = float(duration_match.group(1))
            current = None
            continue
        shot_match = shot_re.match(raw)
        if shot_match:
            if pending_duration is None:
                issues.append({
                    "code": "PROMPT_CONTROL_BUDGET_SHOT_DURATION_PAIRING",
                    "shot": shot_match.group(1), "line": line_number,
                })
            current = {
                "shot": shot_match.group(1),
                "duration_seconds": pending_duration,
                "parts": [shot_match.group(2).strip()],
                "line": line_number,
            }
            shots.append(current)
            pending_duration = None
            continue
        if current is not None and raw.strip():
            current["parts"].append(raw.strip())
    if pending_duration is not None:
        issues.append({"code": "PROMPT_CONTROL_BUDGET_SHOT_DURATION_PAIRING"})
    if not shots:
        issues.append({"code": "PROMPT_CONTROL_BUDGET_SHOT_DURATION_PAIRING"})
    for shot in shots:
        body = "\n".join(part for part in shot.pop("parts") if part)
        shot["body"] = body
        shot["char_count"] = len(re.sub(r"\s+", "", body))
    return shots, issues


def measure(text: str, character_names=None) -> dict:
    countable = _countable_text(text)
    compact = re.sub(r"\s+", "", countable)
    names = _character_names(text, character_names)
    mentions = Counter({name: len(re.findall(re.escape(name), countable)) for name in names})
    shots, pairing_issues = _shot_blocks(text)
    shot_lengths = [shot["char_count"] for shot in shots]
    return {
        "char_count": len(compact),
        "sentence_count": len(_sentences(countable)),
        "character_mentions": sum(mentions.values()),
        "mentions_per_character": max(mentions.values(), default=0),
        "character_mention_breakdown": dict(mentions),
        "shot_count": len(shots),
        "max_shot_chars": max(shot_lengths, default=0),
        "shot_char_counts": shot_lengths,
        "shots": shots,
        "pairing_issues": pairing_issues,
    }


def _merge_tiers(config: dict | None) -> list[dict]:
    cfg = config or {}
    raw = cfg.get("tiers") or cfg.get("thresholds")
    if not raw:
        return [dict(item) for item in DEFAULT_TIERS]
    if isinstance(raw, dict):
        normalized = []
        for seconds, values in raw.items():
            if isinstance(values, dict):
                normalized.append({"max_seconds": float(seconds), **values})
        raw = normalized
    defaults = {float(item["max_seconds"]): dict(item) for item in DEFAULT_TIERS}
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict) or "max_seconds" not in item:
            continue
        key = float(item["max_seconds"])
        base = defaults.get(key, dict(DEFAULT_TIERS[-1]))
        defaults[key] = {**base, **item, "max_seconds": key}
    return sorted(defaults.values(), key=lambda item: float(item["max_seconds"]))


def _limits(duration_seconds: float, config: dict | None) -> dict:
    tiers = _merge_tiers(config)
    for tier in tiers:
        if duration_seconds <= float(tier["max_seconds"]) + 1e-6:
            return dict(tier)
    return dict(tiers[-1])


def _exception_limits(limits: dict, exception: dict | None, *, is_action=False, is_vfx=False):
    if not exception:
        return limits, None, []
    issues = []
    reason = str(exception.get("reason") or "").strip()
    scope = str(exception.get("scope") or exception.get("kind") or "").upper()
    valid_scope = (
        (scope == "ACTION" and is_action)
        or (scope == "VFX" and is_vfx)
        or (scope in {"ACTION_VFX", "ACTION/VFX"} and (is_action or is_vfx))
    )
    if not reason or not valid_scope:
        issues.append({"code": "PROMPT_CONTROL_BUDGET_EXCEPTION_INVALID"})
        return limits, None, issues
    try:
        multiplier = float(exception.get("multiplier", 1.35))
    except Exception:
        multiplier = 1.35
    multiplier = min(max(multiplier, 1.0), 2.0)
    relaxed = dict(limits)
    for key in (
        "max_chars", "max_sentences", "max_character_mentions",
        "max_mentions_per_character",
    ):
        relaxed[key] = int(round(float(relaxed[key]) * multiplier))
    for key, value in (exception.get("threshold_overrides") or {}).items():
        if key in relaxed:
            relaxed[key] = int(value)
    return relaxed, {"scope": scope, "reason": reason, "multiplier": multiplier}, issues


def _shot_limit(duration: float, config: dict | None) -> int | None:
    raw = (config or {}).get("shot_tiers")
    tiers = raw if isinstance(raw, list) and raw else DEFAULT_SHOT_TIERS
    normalized = sorted(
        (item for item in tiers if isinstance(item, dict) and "max_seconds" in item and "max_chars" in item),
        key=lambda item: float(item["max_seconds"]),
    )
    for tier in normalized:
        if duration <= float(tier["max_seconds"]) + 1e-6:
            return int(tier["max_chars"])
    return None


def _lip_sync_conflicts(shots: list[dict]) -> list[dict]:
    issues = []
    offscreen = re.compile(r'(?:画外音|旁白|系统音|广播音|画外传来|\bV\.?O\.?\b|\bO\.?S\.?\b)', re.I)
    silent = re.compile(r'(?:嘴唇静止|嘴唇不动|不开口|不张口|不动嘴|口型不动|静唇)')
    positive = re.compile(r'(?:开口|张口|动嘴|口型同步|正在说话|对口型|念出)')
    for shot in shots:
        body = str(shot.get('body') or '')
        if offscreen.search(body) and silent.search(body) and positive.search(body):
            issues.append({
                'code': 'LIP_SYNC_SEMANTIC_CONFLICT',
                'shot': shot.get('shot'),
            })
    return issues


def _camera_target_conflicts(shots: list[dict]) -> list[dict]:
    """Reject a templated camera target with no matching visible action."""
    issues = []
    hand_or_prop_action = re.compile(
        r"(?:手|指|腕|掌|拳|递|接|交|塞|拿|放|挂|握|攥|抱|翻|写|圈|"
        r"资料|文件|纸|表|本子|头盔|道具|车把)"
    )
    for shot in shots:
        body = str(shot.get("body") or "")
        if "守手部落点" not in body:
            continue
        # Remove the instruction itself so its own 手 cannot satisfy the gate.
        evidence_text = body.replace("守手部落点", "")
        if not hand_or_prop_action.search(evidence_text):
            issues.append({
                "code": "CAMERA_TARGET_ACTION_MISMATCH",
                "shot": shot.get("shot"),
                "camera_target": "守手部落点",
            })
    return issues


def _prop_transfer_no_change_conflicts(shots: list[dict]) -> list[dict]:
    """Reject a handoff that contradicts the holder claim for the same prop.

    A generic unchanged-holder claim conflicts with every completed handoff.
    When the claim is explicitly scoped to ``本人资料``, a separately named
    prop (for example ``方案丙`` or ``对方给的材料``) may still be transferred.
    """
    issues = []
    transfer = re.compile(r"(?:塞回|递给|交给|还给|退回|接过|塞过去)")
    generic_no_change = re.compile(r"(?:不换手|持有人不变|仍由原人持有)")
    own_material_no_change = re.compile(
        r"本人资料(?:不换手|持有人不变|仍由原人持有)"
    )
    negated_transfer = re.compile(r"(?:不|未|没有|并未|并没有|不再)[^，。；！？]{0,8}$")

    def transfer_object(body, match):
        separators = "，。；！？\n"
        left = max((body.rfind(mark, 0, match.start()) for mark in separators), default=-1)
        right_candidates = [body.find(mark, match.end()) for mark in separators]
        right_candidates = [value for value in right_candidates if value >= 0]
        right = min(right_candidates) if right_candidates else len(body)
        clause = body[left + 1:right]
        term = match.group(0)
        if term == "接过":
            found = re.search(r"接过(?:了)?([^，。；！？]{1,24})", clause)
        else:
            found = re.search(
                r"(?:把|将)([^，。；！？]{1,24}?)(?:塞回|递给|交给|还给|退回|塞过去)",
                clause,
            )
        return found.group(1).strip() if found else ""

    def distinct_from_own_material(value):
        compact = re.sub(r"\s+", "", value)
        if not compact or "本人资料" in compact:
            return False
        if re.search(r"(?:方案[甲乙丙丁A-Za-z0-9一二三四五六七八九十]*|打印资料|对方给的材料)", compact):
            return True
        generic = re.fullmatch(
            r"(?:这|那)?(?:一|二|三|四|五|六|七|八|九|十|\d+)?(?:份|张|本)?(?:资料|表|文件)",
            compact,
        )
        return generic is None

    for shot in shots:
        body = str(shot.get("body") or "")
        if not generic_no_change.search(body):
            continue
        transfer_matches = [
            match for match in transfer.finditer(body)
            if not negated_transfer.search(body[max(0, match.start() - 12):match.start()])
        ]
        if not transfer_matches:
            continue
        generic_scope_text = own_material_no_change.sub("", body)
        has_unscoped_no_change = bool(generic_no_change.search(generic_scope_text))
        ambiguous_or_same = [
            match for match in transfer_matches
            if not distinct_from_own_material(transfer_object(body, match))
        ]
        if has_unscoped_no_change or ambiguous_or_same:
            issues.append({
                "code": "PROP_TRANSFER_NO_CHANGE_CONTRADICTION",
                "shot": shot.get("shot"),
                "transfer_terms": sorted({match.group(0) for match in transfer_matches}),
                "holder_claim_scope": "GENERIC" if has_unscoped_no_change else "本人资料",
            })
    return issues


def evaluate_text(
    text: str,
    duration_seconds: float,
    *,
    profile: str = PROFILE,
    character_names=None,
    config: dict | None = None,
    exception: dict | None = None,
    is_action: bool = False,
    is_vfx: bool = False,
) -> dict:
    cfg = config or {}
    if cfg.get("enabled") is False:
        return {"status": "SKIP", "profile": profile, "issues": [], "metrics": {}}
    if profile != PROFILE:
        return {
            "status": "SKIP", "profile": profile, "issues": [], "metrics": {},
            "reason": "PROFILE_NOT_GATED",
        }
    try:
        duration = float(duration_seconds)
    except Exception:
        return {
            "status": "FAIL", "profile": profile,
            "issues": [{"code": "PROMPT_CONTROL_BUDGET_DURATION_INVALID"}],
            "metrics": {},
        }
    limits = _limits(duration, cfg)
    limits, exception_applied, issues = _exception_limits(
        limits, exception, is_action=is_action, is_vfx=is_vfx,
    )
    metrics = measure(text, character_names)
    comparisons = {
        "char_count": "max_chars",
        "sentence_count": "max_sentences",
        "character_mentions": "max_character_mentions",
        "mentions_per_character": "max_mentions_per_character",
    }
    for metric, limit_name in comparisons.items():
        actual, limit = metrics[metric], int(limits[limit_name])
        if actual > limit:
            issues.append({
                "code": ISSUE_BY_METRIC[metric], "metric": metric,
                "actual": actual, "limit": limit,
            })
    issues.extend(metrics.get("pairing_issues", []))
    issues.extend(_lip_sync_conflicts(metrics.get("shots", [])))
    issues.extend(_camera_target_conflicts(metrics.get("shots", [])))
    issues.extend(_prop_transfer_no_change_conflicts(metrics.get("shots", [])))
    shot_multiplier = float((exception_applied or {}).get("multiplier", 1.0))
    shot_overrides = (exception or {}).get("shot_threshold_overrides", {}) if exception_applied else {}
    for shot in metrics.get("shots", []):
        shot_duration = shot.get("duration_seconds")
        if shot_duration is None:
            continue
        if float(shot_duration) <= 0:
            issues.append({
                "code": "PROMPT_CONTROL_BUDGET_SHOT_DURATION_UNSUPPORTED",
                "shot": shot.get("shot"), "duration_seconds": shot_duration,
            })
            continue
        limit = _shot_limit(float(shot_duration), cfg)
        if limit is None:
            issues.append({
                "code": "PROMPT_CONTROL_BUDGET_SHOT_DURATION_UNSUPPORTED",
                "shot": shot.get("shot"), "duration_seconds": shot_duration,
            })
            continue
        override = shot_overrides.get(str(int(shot_duration))) if isinstance(shot_overrides, dict) else None
        effective_limit = int(override) if override is not None else int(round(limit * shot_multiplier))
        if shot["char_count"] > effective_limit:
            issues.append({
                "code": "PROMPT_CONTROL_BUDGET_SHOT_LINE_CHARS",
                "shot": shot.get("shot"), "duration_seconds": shot_duration,
                "actual": shot["char_count"], "limit": effective_limit,
            })
    return {
        "status": "PASS" if not issues else "FAIL",
        "profile": profile,
        "duration_seconds": duration,
        "metrics": metrics,
        "limits": limits,
        "exception_applied": exception_applied,
        "issues": issues,
    }


def _segments(data):
    if isinstance(data, dict) and isinstance(data.get("segments"), list):
        return data["segments"]
    return []


def _strict_required(cfg: dict, gate_cfg: dict) -> bool:
    mode = str(
        cfg.get("strict_mode") or cfg.get("workflow_strict_mode")
        or cfg.get("workflow_version") or cfg.get("base_workflow_version")
        or cfg.get("platform_profile_version") or ""
    ).upper()
    return bool(
        cfg.get("prompt_budget_required")
        or cfg.get("machine_continuity_gates_required")
        or gate_cfg.get("required")
        or "2.21.1" in mode
    )


def evaluate_plan(prompts: dict, cfg: dict) -> dict:
    gate_cfg = cfg.get("prompt_control_budget") or {}
    default_profile = str(
        gate_cfg.get("profile") or cfg.get("prompt_control_profile") or PROFILE
    )
    results, issues = [], []
    segments = _segments(prompts)
    required = _strict_required(cfg, gate_cfg)
    if required and not segments:
        issues.append({"code": "PROMPT_CONTROL_BUDGET_SEGMENTS_MISSING"})
    for segment in segments:
        sid = str(segment.get("segment_uid") or segment.get("segment_id") or "?")
        explicit_units = segment.get("execution_units")
        if required and (not isinstance(explicit_units, list) or not explicit_units):
            issues.append({"code": "PROMPT_CONTROL_BUDGET_EXECUTION_UNITS_MISSING", "segment_id": sid})
            units = []
        else:
            units = explicit_units or [{"direct_prompt": segment.get("direct_prompt", "")}]
        for index, unit in enumerate(units, 1):
            direct_prompt = str(unit.get("direct_prompt") or "") if isinstance(unit, dict) else ""
            if required and not direct_prompt.strip():
                issues.append({
                    "code": "PROMPT_CONTROL_BUDGET_DIRECT_PROMPT_MISSING",
                    "segment_id": sid, "unit_index": index,
                })
                continue
            duration = (
                unit.get("duration_seconds") or segment.get("draw_duration_seconds")
                or cfg.get("director_container_ceiling_seconds")
            )
            exception = unit.get("prompt_budget_exception") or segment.get("prompt_budget_exception")
            result = evaluate_text(
                direct_prompt, duration,
                profile=str(unit.get("prompt_control_profile") or segment.get("prompt_control_profile") or default_profile),
                character_names=unit.get("character_names") or segment.get("character_names"),
                config=gate_cfg,
                exception=exception,
                is_action=bool(segment.get("is_action_segment")),
                is_vfx=bool(segment.get("is_vfx_segment") or segment.get("requires_vfx")),
            )
            result.update({"segment_id": sid, "unit_index": index})
            results.append(result)
            for issue in result.get("issues", []):
                issues.append({**issue, "segment_id": sid, "unit_index": index})
    return {
        "status": "PASS" if not issues else "FAIL",
        "profile": default_profile,
        "required": required,
        "segment_count": len(segments),
        "result_count": len(results),
        "results": results,
        "issues": issues,
    }


def evaluate_project(project_root: str | Path) -> dict:
    root = Path(project_root)
    state = root / "state"
    cfg = json.loads((state / "project_config.json").read_text(encoding="utf-8"))
    prompts = json.loads((state / "prompt_plan.json").read_text(encoding="utf-8"))
    return evaluate_plan(prompts, cfg)


def main():
    parser = argparse.ArgumentParser(description="Prompt control budget gate")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--project")
    group.add_argument("--text")
    parser.add_argument("--duration", type=float)
    parser.add_argument("--profile", default=PROFILE)
    parser.add_argument("--character", action="append", default=[])
    parser.add_argument("--config")
    parser.add_argument("--exception")
    parser.add_argument("--action", action="store_true")
    parser.add_argument("--vfx", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    if args.project:
        result = evaluate_project(args.project)
    else:
        if args.duration is None:
            parser.error("--duration is required with --text")
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8")) if args.config else {}
        exception = json.loads(args.exception) if args.exception else None
        result = evaluate_text(
            Path(args.text).read_text(encoding="utf-8"), args.duration,
            profile=args.profile, character_names=args.character, config=cfg,
            exception=exception, is_action=args.action, is_vfx=args.vfx,
        )
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] in {"PASS", "SKIP"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
