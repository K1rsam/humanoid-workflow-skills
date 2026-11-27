#!/usr/bin/env python3
"""Validate and render evidence-based generated-video review reports."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

MODES = {"SINGLE", "VARIANTS", "SEQUENCE"}
DECISIONS = {"READY", "POST_FIX", "REGENERATE_SEGMENT", "REJECT", "INSUFFICIENT_EVIDENCE"}
EVIDENCE = {"VIDEO_DIRECT", "TIMECODED_FRAMES", "INSUFFICIENT_EVIDENCE"}
SEVERITIES = {"INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
ISSUE_STATUS = {"OPEN", "RESOLVED"}
REQUIRED_ISSUE_FIELDS = ("media_id", "category", "severity", "confidence", "observation", "impact", "recommendation", "remediation_method")


def evaluate_payload(data: dict) -> dict:
    issues = []
    mode = data.get("mode")
    decision = data.get("decision")
    media = data.get("reviewed_media")
    findings = data.get("issues")
    if mode not in MODES:
        issues.append({"code": "MEDIA_REVIEW_MODE_INVALID"})
    if decision not in DECISIONS:
        issues.append({"code": "MEDIA_REVIEW_DECISION_INVALID"})
    if not isinstance(media, list) or not media:
        issues.append({"code": "REVIEWED_MEDIA_MISSING"})
        media = []
    if mode == "VARIANTS" and len(media) < 2:
        issues.append({"code": "VARIANT_MODE_REQUIRES_MULTIPLE_MEDIA"})
    if mode == "SEQUENCE" and len(media) < 2:
        issues.append({"code": "SEQUENCE_MODE_REQUIRES_MULTIPLE_MEDIA"})

    media_ids = set()
    fully_covered = True
    evidence_insufficient = False
    for index, item in enumerate(media, 1):
        if not isinstance(item, dict):
            issues.append({"code": "REVIEWED_MEDIA_ITEM_INVALID", "index": index})
            fully_covered = False
            continue
        media_id = str(item.get("media_id") or "").strip()
        if not media_id or media_id in media_ids:
            issues.append({"code": "MEDIA_ID_MISSING_OR_DUPLICATE", "index": index})
        media_ids.add(media_id)
        duration = item.get("duration_seconds")
        try:
            duration = float(duration)
            if duration <= 0:
                raise ValueError
        except Exception:
            issues.append({"code": "MEDIA_DURATION_INVALID", "media_id": media_id})
            fully_covered = False
            duration = 0.0
        evidence = item.get("evidence") if isinstance(item.get("evidence"), dict) else {}
        basis = evidence.get("basis")
        if basis not in EVIDENCE:
            issues.append({"code": "MEDIA_EVIDENCE_BASIS_INVALID", "media_id": media_id})
            fully_covered = False
        if basis == "INSUFFICIENT_EVIDENCE":
            evidence_insufficient = True
            fully_covered = False
        else:
            try:
                start = float(evidence.get("coverage_start_seconds"))
                end = float(evidence.get("coverage_end_seconds"))
                if start > 0.05 or end + 0.05 < duration:
                    fully_covered = False
                    issues.append({"code": "MEDIA_EVIDENCE_COVERAGE_INCOMPLETE", "media_id": media_id})
            except Exception:
                fully_covered = False
                issues.append({"code": "MEDIA_EVIDENCE_COVERAGE_MISSING", "media_id": media_id})
            if basis == "TIMECODED_FRAMES" and int(evidence.get("frame_count") or 0) <= 0:
                issues.append({"code": "TIMECODED_FRAME_COUNT_MISSING", "media_id": media_id})

    if not isinstance(findings, list):
        issues.append({"code": "MEDIA_REVIEW_ISSUES_INVALID"})
        findings = []
    unresolved_high = False
    for index, finding in enumerate(findings, 1):
        if not isinstance(finding, dict):
            issues.append({"code": "MEDIA_REVIEW_ISSUE_INVALID", "index": index})
            continue
        for field in REQUIRED_ISSUE_FIELDS:
            if finding.get(field) in (None, ""):
                issues.append({"code": "MEDIA_REVIEW_ISSUE_FIELD_MISSING", "index": index, "field": field})
        if finding.get("severity") not in SEVERITIES:
            issues.append({"code": "MEDIA_REVIEW_SEVERITY_INVALID", "index": index})
        if finding.get("status") not in ISSUE_STATUS:
            issues.append({"code": "MEDIA_REVIEW_ISSUE_STATUS_INVALID", "index": index})
        if finding.get("media_id") not in media_ids:
            issues.append({"code": "MEDIA_REVIEW_ISSUE_MEDIA_UNKNOWN", "index": index})
        if not finding.get("time_range") and finding.get("frame") in (None, ""):
            issues.append({"code": "MEDIA_REVIEW_ISSUE_EVIDENCE_LOCATION_MISSING", "index": index})
        checks = finding.get("acceptance_checks")
        if not isinstance(checks, list) or not checks:
            issues.append({"code": "MEDIA_REVIEW_ACCEPTANCE_CHECK_MISSING", "index": index})
        try:
            confidence = float(finding.get("confidence"))
            if not 0 <= confidence <= 1:
                raise ValueError
        except Exception:
            issues.append({"code": "MEDIA_REVIEW_CONFIDENCE_INVALID", "index": index})
        if finding.get("status") == "OPEN" and finding.get("severity") in {"HIGH", "CRITICAL"}:
            unresolved_high = True

    claimed = data.get("media_validation_status")
    eligible = fully_covered and not evidence_insufficient and not unresolved_high and decision == "READY"
    expected = "MEDIA_CONTINUITY_VALIDATED" if eligible else "MEDIA_CONTINUITY_UNVERIFIED"
    if claimed != expected:
        issues.append({"code": "MEDIA_VALIDATION_STATUS_FALSE_CLAIM", "expected": expected, "actual": claimed})
    if evidence_insufficient and decision != "INSUFFICIENT_EVIDENCE":
        issues.append({"code": "INSUFFICIENT_EVIDENCE_DECISION_REQUIRED"})
    if decision == "READY" and (unresolved_high or not fully_covered):
        issues.append({"code": "MEDIA_READY_WITHOUT_COMPLETE_EVIDENCE"})
    return {"status": "FAIL" if issues else "PASS", "eligible_media_status": expected, "issues": issues}


def render_markdown(data: dict, result: dict) -> str:
    decision = data.get("decision", "UNKNOWN")
    lines = ["# 生成视频验收报告", "", f"- 模式：`{data.get('mode', 'UNKNOWN')}`", f"- 决策：`{decision}`", f"- 媒体状态：`{data.get('media_validation_status', 'UNKNOWN')}`", f"- 合同校验：`{result['status']}`", ""]
    if decision == "INSUFFICIENT_EVIDENCE":
        lines.extend(["> 证据不足，尚未完成媒体验收；本报告不得解释为可直接发布。", ""])
    lines.append("## 素材")
    lines.append("")
    for item in data.get("reviewed_media", []):
        basis = (item.get("evidence") or {}).get("basis")
        lines.append(f"- `{item.get('media_id', '?')}`：{item.get('path', '?')}，{item.get('duration_seconds', '?')}秒，证据 `{basis}`")
    lines.extend(["", "## 问题与修复", ""])
    findings = data.get("issues") or []
    if not findings:
        lines.append("- 未登记问题。")
    for item in findings:
        location = item.get("time_range") or f"frame {item.get('frame', '?')}"
        lines.append(f"- [{item.get('severity', '?')}] `{item.get('media_id', '?')}` {location}：{item.get('observation', '')}；影响：{item.get('impact', '')}；处理：{item.get('recommendation', '')}")
    lines.extend(["", "## 合同问题", ""])
    if not result.get("issues"):
        lines.append("- 无。")
    for item in result.get("issues", []):
        lines.append(f"- `{item.get('code')}`")
    return "\n".join(lines) + "\n"


def evaluate_file(path: Path) -> tuple[dict, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data, evaluate_payload(data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("--report")
    parser.add_argument("--markdown")
    args = parser.parse_args()
    input_path = Path(args.input).resolve()
    try:
        data, result = evaluate_file(input_path)
    except Exception as exc:
        result = {"status": "FAIL", "eligible_media_status": "MEDIA_CONTINUITY_UNVERIFIED", "issues": [{"code": "MEDIA_REVIEW_INPUT_INVALID", "detail": str(exc)}]}
        data = {}
    if args.report:
        output = Path(args.report).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        output = Path(args.markdown).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(render_markdown(data, result), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
