"""Read-only natural-runtime QA; never fits content by scaling durations.

Beat graphs describe simultaneous work inside a shot. Shots/cards themselves
are successive coverage, so their critical-path spans add. Evidence is an
estimate unless explicitly measured; a numeric PASS is not a video test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from decimal import Decimal
from pathlib import Path

from humanoid_prompt_quality import spoken_units
from shot_timing import MAXIMUM_SEGMENT_SECONDS, MINIMUM_SEGMENT_SECONDS, SHOT_SECONDS, project_segment_cap
AXES = ("floor", "preferred", "ceiling")
EVIDENCE = {"DIRECTOR_ESTIMATE", "USER_ESTIMATE", "VOICE_REHEARSAL", "VIDEO_MEASURED"}
RUNTIME_REPORT = Path("state/runtime_feasibility_report.json")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def project_runtime_required(root: Path) -> bool:
    config = root / "state/project_config.json"
    try:
        data = json.loads(config.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    mode = " ".join(
        str(data.get(key) or "")
        for key in ("strict_mode", "workflow_strict_mode", "workflow_version", "base_workflow_version")
    ).upper()
    return data.get("runtime_feasibility_required") is True or "2.21.1" in mode


def add_issue(report: dict, code: str, scope: str = "project", detail: str = "", *, hard: bool = True) -> None:
    report.setdefault("issues", []).append({
        "code": code,
        "scope": scope,
        "detail": detail,
        "severity": "HARD_FAIL" if hard else "NEEDS_REVIEW",
        "route": "05→08/11/13→14→15→16→17",
    })
    report["status"] = "FAIL" if hard else (
        "NEEDS_REVIEW" if report.get("status") == "PASS" else report.get("status", "NEEDS_REVIEW")
    )


def validate_strict_contract(data: dict, ids: list[str]) -> list[dict]:
    """Validate fields that freeze a formal V2.21.1 segmentation decision."""
    issues: list[dict] = []

    def issue(code: str, detail: str = "") -> None:
        issues.append({
            "code": code,
            "scope": "project",
            "detail": detail,
            "severity": "HARD_FAIL",
            "route": "05→08/11/13→14→15→16→17",
        })

    locked = data.get("locked_card_ids")
    if not isinstance(locked, list) or not locked:
        issue("LOCKED_CARD_IDS_MISSING")
    elif locked != ids:
        issue("LOCKED_CARD_BOUNDARY_CHANGED", f"expected={locked!r}; actual={ids!r}")

    minimum = data.get("minimum_necessary_card_count")
    if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum <= 0:
        issue("MINIMUM_NECESSARY_CARD_COUNT_MISSING")
    elif minimum != len(ids):
        issue("MINIMUM_NECESSARY_CARD_COUNT_MISMATCH", f"declared={minimum}; actual={len(ids)}")

    expected_pairs = list(zip(ids, ids[1:]))
    raw_boundaries = data.get("card_boundary_reasons")
    if expected_pairs:
        if not isinstance(raw_boundaries, list):
            issue("CARD_BOUNDARY_REASONS_MISSING")
        else:
            actual: dict[tuple[str, str], str] = {}
            malformed = False
            for item in raw_boundaries:
                if not isinstance(item, dict):
                    malformed = True
                    continue
                pair = (str(item.get("from_card") or ""), str(item.get("to_card") or ""))
                reason = str(item.get("reason") or "").strip()
                if not all(pair) or not reason or pair in actual:
                    malformed = True
                    continue
                actual[pair] = reason
            if malformed:
                issue("CARD_BOUNDARY_REASON_INVALID")
            expected = set(expected_pairs)
            if set(actual) != expected:
                issue(
                    "CARD_BOUNDARY_REASON_COVERAGE_MISMATCH",
                    f"missing={sorted(expected-set(actual))!r}; extra={sorted(set(actual)-expected)!r}",
                )
    elif raw_boundaries not in (None, []):
        issue("CARD_BOUNDARY_REASON_COVERAGE_MISMATCH", "single-card scope must not declare a split boundary")
    return issues


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("NONFINITE_OR_NONNUMERIC_DURATION")
    if value <= 0:
        raise ValueError("NONPOSITIVE_DURATION")
    return float(value)


def shot_runtime(shot):
    beats = shot["beats"]
    if not beats:
        raise ValueError("EMPTY_SHOT")
    nodes = {b["id"]: b for b in beats}
    if len(nodes) != len(beats):
        raise ValueError("DUPLICATE_BEAT_ID")
    roots = 0
    for b in beats:
        if b.get("kind") not in {"speech", "action", "vfx", "reaction", "feedback", "readability"}:
            raise ValueError("BEAT_KIND_MISSING")
        if not b.get("event_phase_id") or not b.get("description"):
            raise ValueError("SOURCE_PHASE_MISSING")
        ev = b.get("evidence", {})
        if ev.get("kind") not in EVIDENCE or not ev.get("basis"):
            raise ValueError("TIMING_EVIDENCE_MISSING")
        if ev.get("kind") in {"VOICE_REHEARSAL", "VIDEO_MEASURED"} and not ev.get("measurement_ref"):
            raise ValueError("MEASUREMENT_REFERENCE_MISSING")
        d = [number(b["seconds"][k]) for k in AXES]
        if d != sorted(d):
            raise ValueError("INVALID_DURATION_RANGE")
        if b["kind"] == "speech" and (not b.get("speaker") or not b.get("verbatim")):
            raise ValueError("SPEECH_SOURCE_MISSING")
        deps = list(b.get("after", []))
        sync = b.get("start_with")
        offset = b.get("start_offset_seconds", 0)
        if (isinstance(offset, bool) or not isinstance(offset, (int, float))
                or not math.isfinite(offset) or offset < 0 or (offset and not sync)):
            raise ValueError("INVALID_CONCURRENCY_OFFSET")
        if sync:
            deps.append(sync)
            if not b.get("concurrency_reason"):
                raise ValueError("CONCURRENCY_WITHOUT_REASON")
        if any(d not in nodes for d in deps):
            raise ValueError("UNKNOWN_BEAT_DEPENDENCY")
        if not deps:
            roots += 1
    if roots != 1:
        raise ValueError("IMPLICIT_PARALLELISM_OR_CYCLE")
    timelines = {}
    for axis in AXES:
        result, visiting = {}, set()

        def visit(key):
            if key in visiting:
                raise ValueError("TEMPORAL_CYCLE")
            if key in result:
                return result[key]
            visiting.add(key)
            b = nodes[key]
            earliest = max((visit(x)[1] for x in b.get("after", [])), default=0.0)
            if b.get("start_with"):
                sync = visit(b["start_with"])[0] + b.get("start_offset_seconds", 0)
                if earliest > sync + 1e-8:
                    raise ValueError("CONCURRENCY_CONTRADICTS_PRECEDENCE")
                earliest = sync
            result[key] = (earliest, earliest + b["seconds"][axis])
            visiting.remove(key)
            return result[key]

        for key in nodes:
            visit(key)
        timelines[axis] = result
    # A person cannot deliver two turns at once. Other incompatible activities
    # declare exclusive resources (e.g. body:actor); do not serialize ambience.
    for i, a in enumerate(beats):
        for b in beats[i + 1:]:
            ar = set(a.get("exclusive_resources", []))
            br = set(b.get("exclusive_resources", []))
            if a["kind"] == "speech":
                ar.add("voice:" + a["speaker"])
            if b["kind"] == "speech":
                br.add("voice:" + b["speaker"])
            if ar & br:
                for axis in AXES:
                    sa, ea = timelines[axis][a["id"]]
                    sb, eb = timelines[axis][b["id"]]
                    if min(ea, eb) - max(sa, sb) > 1e-8:
                        raise ValueError("INCOMPATIBLE_PARALLEL_ACTIONS")
    spans = {k: round(max(end for _, end in timelines[k].values()), 4) for k in AXES}
    return {"id": shot["id"], "runtime": spans, "timeline": timelines,
            "serial_sum_preferred": round(sum(b["seconds"]["preferred"] for b in beats), 4)}


def evaluate(data, *, strict_contract=False, pacing_v21=False, project_cap=MAXIMUM_SEGMENT_SECONDS):
    if not isinstance(data, dict):
        return {"status": "FAIL", "issues": [{"code": "INVALID_INPUT", "severity": "HARD_FAIL"}]}
    issues, cards, phases = [], [], set()
    visual_review = []

    def issue(code, scope, detail="", hard=False):
        issues.append({"code": code, "scope": scope, "detail": detail,
                       "severity": "HARD_FAIL" if hard else "NEEDS_REVIEW", "route": "05→08/11/13→14→15→16→17"})

    raw_cards = data.get("cards", [])
    if not raw_cards:
        issue("TEMPORAL_GRAPH_MISSING", "project", hard=True)
    ids = [c.get("id") for c in raw_cards]
    if len(set(ids)) != len(ids) or any(not x for x in ids):
        issue("CARD_ID_INVALID", "project", hard=True)
    if strict_contract:
        issues.extend(validate_strict_contract(data, ids))
    elif data.get("locked_card_ids") is not None and ids != data["locked_card_ids"]:
        issue("LOCKED_CARD_BOUNDARY_CHANGED", "project", hard=True)
    for c in raw_cards:
        sid = c.get("id", "?")
        try:
            cap = min(number(c["cap_seconds"]), project_cap)
            selected = number(c["selected_seconds"])
            if not selected.is_integer():
                raise ValueError("SELECTED_SECONDS_NOT_INTEGER")
            if selected < MINIMUM_SEGMENT_SECONDS:
                issue("SEGMENT_DURATION_BELOW_MINIMUM", sid, f"{selected:g}s < {MINIMUM_SEGMENT_SECONDS}s", hard=True)
            if selected > cap:
                issue("DRAW_DURATION_EXCEEDS_CAP", sid, f"{selected:g}s > {cap:g}s", hard=True)
            if pacing_v21:
                card_shots = c.get("shots", [])
                marked_establishing = any(
                    "独立建立远景" in str(b.get("description") or "")
                    for s in card_shots for b in s.get("beats", [])
                )
                allocated_values = [s.get("allocated_seconds") for s in card_shots]
                if marked_establishing and (selected != 4 or allocated_values != [4]):
                    issue("V21_ESTABLISHING_SHAPE_INVALID", sid, hard=True)
                # V2.26.4: natural dialogue/performance determines shot lengths.
                # Do not recreate the imported 3-second cap or a shot-count quota.
            shots = []
            if not c.get("shots"):
                raise ValueError("EMPTY_CARD")
            if [s["id"] for s in c["shots"]] != list(range(1, len(c["shots"]) + 1)):
                raise ValueError("SHOT_ORDER_INVALID")
            for s in c["shots"]:
                for b in s["beats"]:
                    phase = b["event_phase_id"]
                    if phase in phases:
                        issue("EVENT_PHASE_COUNTED_TWICE", f"{sid}/{s['id']}", phase, hard=True)
                    phases.add(phase)
                measured = shot_runtime(s)
                if pacing_v21:
                    for beat in s["beats"]:
                        if beat["kind"] != "speech" or not re.search(r"[\u3400-\u9fff]", beat["verbatim"]):
                            continue
                        units = spoken_units(beat["verbatim"])
                        seconds = beat["seconds"]["preferred"]
                        if Decimal(units) > 7 * Decimal(str(seconds)):
                            issue("SPEECH_WINDOW_OVER_7_CPS", f"{sid}/{s['id']}/{beat['id']}",
                                  f"{units}字的发音窗口仅{seconds}秒", hard=True)
                speech_seconds = sum(b["seconds"]["preferred"] for b in s["beats"] if b["kind"] == "speech")
                if not pacing_v21 and speech_seconds > 10:
                    issue("DIALOGUE_VISUAL_HOLD_OVER_10S", f"{sid}/{s['id']}", hard=True)
                if "allocated_seconds" in s:
                    alloc = number(s["allocated_seconds"])
                    if not pacing_v21 and not alloc.is_integer():
                        raise ValueError("SHOT_DURATION_NOT_INTEGER")
                    if pacing_v21:
                        reasons = []
                        if alloc < 1:
                            reasons.append("SUBSECOND_SHOT")
                        if alloc > 10:
                            reasons.append("LONG_SHOT")
                        if speech_seconds > 10:
                            reasons.append("LONG_DIALOGUE_HOLD")
                        if reasons:
                            visual_review.append({"card": sid, "shot": s["id"], "reasons": reasons,
                                                  "shot_count": len(c["shots"]),
                                                  "shot_seconds": alloc, "speech_seconds": round(speech_seconds, 4)})
                    if alloc + 1e-8 < measured["runtime"]["floor"]:
                        issue("SHOT_BELOW_RUNTIME_FLOOR", f"{sid}/{s['id']}", hard=True)
                    elif alloc + 1e-8 < measured["runtime"]["preferred"]:
                        issue("SHOT_PREFERRED_RUNTIME_SHORTFALL", f"{sid}/{s['id']}")
                shots.append(measured)
            totals = {k: round(sum(s["runtime"][k] for s in shots), 4) for k in AXES}
            integer_floor = sum(math.ceil(s["runtime"]["floor"] - 1e-8) for s in shots)
            if not pacing_v21 and integer_floor > selected:
                issue("INTEGER_SHOT_FLOOR_EXCEEDS_CARD", sid, f"minimum integer budget {integer_floor:g}s", hard=True)
            if selected + 1e-8 < totals["floor"]:
                issue("CARD_BELOW_RUNTIME_FLOOR", sid, hard=True)
            elif selected + 1e-8 < totals["preferred"]:
                issue("CARD_PREFERRED_RUNTIME_SHORTFALL", sid)
            if selected > totals["ceiling"] + 2 and not c.get("hold_evidence"):
                issue("DURATION_PADDING", sid, hard=True)
            allocated = [s.get("allocated_seconds") for s in c["shots"]]
            if any(v is not None for v in allocated):
                if any(v is None for v in allocated) or sum(Decimal(str(v)) for v in allocated) != Decimal(str(selected)):
                    issue("SHOT_DURATION_SUM_MISMATCH", sid, hard=True)
            cards.append({"id": sid, "selected_seconds": selected, "cap_seconds": cap,
                          "runtime": totals, "integer_shot_floor_seconds": integer_floor,
                          "preferred_gap_seconds": round(max(0, totals["preferred"] - selected), 4), "shots": shots})
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            issue("INVALID_TEMPORAL_GRAPH", sid, str(exc), hard=True)
    selected_total = sum(c["selected_seconds"] for c in cards)
    feedback = data.get("feedback")
    if feedback:
        try:
            if feedback["kind"] not in EVIDENCE or not feedback.get("basis"):
                raise ValueError("INVALID_FEEDBACK_PROVENANCE")
            if feedback["kind"] in {"VIDEO_MEASURED", "VOICE_REHEARSAL"} and not feedback.get("measurement_ref"):
                raise ValueError("MEASUREMENT_REFERENCE_MISSING")
            lo, hi = [number(v) for v in feedback["total_required_range"]]
            if lo > hi:
                raise ValueError("INVALID_FEEDBACK_RANGE")
            if selected_total < lo:
                issue("FEEDBACK_CAPACITY_SHORTFALL", "block", f"{lo-selected_total:g}–{hi-selected_total:g} seconds; {feedback['kind']}")
        except (KeyError, TypeError, ValueError) as exc:
            issue("INVALID_FEEDBACK", "block", str(exc), hard=True)
    status = "FAIL" if any(i["severity"] == "HARD_FAIL" for i in issues) else "NEEDS_REVIEW" if issues else "PASS"
    return {"schema_version": "1.0", "status": status, "scope": data.get("scope"),
            "claim_scope": "ESTIMATED_TEMPORAL_FEASIBILITY_NOT_VIDEO_VALIDATION", "cards": cards,
            "total_selected_seconds": selected_total,
            "total_runtime": {k: round(sum(c["runtime"][k] for c in cards), 4) for k in AXES},
            "feedback": feedback, "issues": issues, "visual_review_candidates": visual_review,
            "automatic_resplit": False,
            "automatic_speedup": False, "global_scaling_factor_applied": False,
            "strict_contract": bool(strict_contract)}


def validate_stored_report(root: str | Path, live_report: dict | None = None) -> list[dict]:
    """Prove the persisted Skill15 report still describes the live graph/code/cards."""
    root = Path(root)
    path = root / RUNTIME_REPORT
    if not path.is_file():
        return [{"code": "RUNTIME_FEASIBILITY_REPORT_MISSING", "scope": "project", "severity": "HARD_FAIL"}]
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [{"code": "RUNTIME_FEASIBILITY_REPORT_INVALID", "scope": "project", "detail": str(exc), "severity": "HARD_FAIL"}]
    issues = []
    live = live_report or evaluate_project(root, require_stored_report=False)
    if stored.get("status") != "PASS":
        issues.append({"code": "RUNTIME_FEASIBILITY_REPORT_NOT_PASS", "scope": "project", "severity": "HARD_FAIL"})
    for field in ("input_sha256", "gate_sha256", "formal_sha256", "formal_files"):
        if stored.get(field) != live.get(field):
            issues.append({
                "code": "RUNTIME_FEASIBILITY_REPORT_STALE",
                "scope": field,
                "severity": "HARD_FAIL",
            })
    return issues


def evaluate_project(root, *, require_stored_report=False):
    root = Path(root)
    p = root / "state/temporal_beat_graph.json"
    strict = project_runtime_required(root)
    if not p.exists():
        return {
            "status": "FAIL",
            "runtime_contract_required": strict,
            "gate_sha256": sha256(Path(__file__)),
            "issues": [{"code": "TEMPORAL_GRAPH_MISSING", "scope": "project", "severity": "HARD_FAIL"}],
        }
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        config_path = root / "state/project_config.json"
        config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
        version = tuple(int(x) for x in re.findall(r"\d+", str(config.get("workflow_version") or "0"))[:3])
        report = evaluate(
            data, strict_contract=strict, pacing_v21=version >= (2, 25, 0),
            project_cap=project_segment_cap(config),
        )
        report["runtime_contract_required"] = strict
        files = sorted((root / "episodes").glob("EP*/cards/*.md"))
        formal_files = {f.stem: f.relative_to(root).as_posix() for f in files}
        formal_hashes = {f.stem: sha256(f) for f in files}
        report["formal_files"] = formal_files
        report["formal_sha256"] = formal_hashes
        report["formal_artifacts"] = [
            {"segment_id": card_id, "path": formal_files[card_id], "sha256": formal_hashes[card_id]}
            for card_id in formal_files
        ]
        if not files:
            add_issue(report, "FORMAL_CARDS_MISSING")
        expected = set(formal_files)
        actual = {c["id"] for c in data.get("cards", [])}
        if expected and expected != actual:
            add_issue(
                report,
                "TEMPORAL_GRAPH_COVERAGE_MISMATCH",
                detail=f"missing={sorted(expected-actual)!r}; extra={sorted(actual-expected)!r}",
            )
        locks = data.get("formal_sha256")
        if strict and not isinstance(locks, dict):
            add_issue(report, "FORMAL_RUNTIME_HASH_BINDING_MISSING")
            locks = {}
        elif not isinstance(locks, dict):
            locks = {}
        if strict and set(locks) != expected:
            add_issue(
                report,
                "FORMAL_RUNTIME_HASH_COVERAGE_MISMATCH",
                detail=f"missing={sorted(expected-set(locks))!r}; extra={sorted(set(locks)-expected)!r}",
            )
        for f in files:
            if locks.get(f.stem) != formal_hashes[f.stem]:
                add_issue(report, "TEMPORAL_GRAPH_STALE_OR_UNBOUND", f.stem)
            card = next((c for c in data["cards"] if c["id"] == f.stem), None)
            if card:
                text = f.read_text(encoding="utf-8")
                direct = text.split("【Seedance直接执行区｜整段复制】", 1)[-1]
                actual_durations = [Decimal(v) for v in re.findall(rf"(?m)^时长：({SHOT_SECONDS})秒\s*$", direct)]
                allocated = [
                    Decimal(str(v)) if type(v) in (int, float) else None
                    for v in (s.get("allocated_seconds") for s in card["shots"])
                ]
                audit = re.search(r"抽卡时长：(\d+)秒", text)
                if (not audit or int(audit[1]) != card["selected_seconds"]
                        or not actual_durations or actual_durations != allocated):
                    add_issue(report, "FORMAL_RUNTIME_ALLOCATION_MISMATCH", f.stem)
        report["input_sha256"] = sha256(p)
        report["gate_sha256"] = sha256(Path(__file__))
        if require_stored_report:
            for stored_issue in validate_stored_report(root, report):
                add_issue(
                    report,
                    stored_issue["code"],
                    stored_issue.get("scope", "project"),
                    stored_issue.get("detail", ""),
                )
        return report
    except (ValueError, KeyError, TypeError) as exc:
        return {
            "status": "FAIL",
            "runtime_contract_required": strict,
            "gate_sha256": sha256(Path(__file__)),
            "issues": [{"code": "INVALID_TEMPORAL_GRAPH", "detail": str(exc), "severity": "HARD_FAIL"}],
        }


def main():
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--input", type=Path)
    group.add_argument("--project", type=Path)
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    if args.project:
        result = evaluate_project(args.project)
        if result.get("runtime_contract_required"):
            canonical = Path(args.project).resolve() / RUNTIME_REPORT
            if args.report is None:
                add_issue(result, "RUNTIME_REPORT_PATH_REQUIRED")
            elif args.report.resolve() != canonical:
                add_issue(result, "RUNTIME_REPORT_PATH_INVALID", detail=str(args.report))
    else:
        try:
            result = evaluate(json.loads(args.input.read_text(encoding="utf-8")))
            result["input_sha256"] = sha256(args.input)
        except (ValueError, KeyError, TypeError) as exc:
            result = {"status": "FAIL", "issues": [{"code": "INVALID_INPUT", "detail": str(exc)}]}
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "total_runtime": result.get("total_runtime"), "issues": result["issues"]}, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
