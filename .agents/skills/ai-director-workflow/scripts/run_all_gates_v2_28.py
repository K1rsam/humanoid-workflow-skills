#!/usr/bin/env python3
"""V2.28.0 统一门禁入口。

一次运行全部正式交付前校验，输出结构化失败码清单，供 Skill15/16/17 与回炉路由使用。
本脚本不改变任何 Gate 的判定：只按登记顺序调用既有 QA/finalizer 脚本，收集
exit code / 报告 status / HARD FAIL 码，生成 state/gates_v2_28_report.json。

结构（三层，避免重复执行）：
  A. 证据层：各专项 QA 脚本（格式、对白、空间、覆盖、预算等），细粒度失败码。
  B. 总检层：scripts/qa_validate.py —— 项目结构 + 权威 V2.21.1 合同 Gate 汇总。
  C. 条件层：动作/VFX 等只在该片段类型存在时需要运行的 Gate（无输入记 SKIP）。

用法：
    python scripts/run_all_gates_v2_28.py --project output/<project> [--json <path>]
    python scripts/run_all_gates_v2_28.py --project output/<project> --only compact_format_qa,qa_validate
    python scripts/run_all_gates_v2_28.py --list

约定：
- 缺少必需输入（账本/报告文件不存在）的 Gate 记 SKIP 并带 MISSING_INPUT，不崩溃、不伪造 PASS。
- 任何 Gate exit!=0 或报告 status 非 PASS 记 FAIL，并抽取报告与 stdout 中的失败码。
- 项目结构就绪且所选 Gate 无 FAIL 时 status=PASS；SKIP 列在 skipped 中，由 Skill17 按启用条件核对。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable or "python3"
S = "scripts"

# 失败码格式：大写蛇形且至少一个下划线段（如 INTERNAL_POSITION_SLOT_LEAK）
CODE_RE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){1,}\b")
GENERIC_CODES = {"HARD_FAIL", "SOFT_FAIL"}
# qa_validate 输出的 ERROR 行：'ERROR: CODE: 位置'
ERROR_LINE_RE = re.compile(r"^ERROR:\s*(.+)$", re.M)

SKIP_CODES = {"NO_ACTION_SEGMENTS", "NO_VFX_SEGMENTS", "XIANXIA_GATE_INACTIVE"}


def _required_lists():
    """复用 qa_validate 的结构清单，保证两处判定一致。"""
    sys.path.insert(0, str(ROOT / "scripts"))
    import qa_validate  # noqa: E402
    return list(qa_validate.REQUIRED_STATE), list(qa_validate.REQUIRED_DOCS)


def check_readiness(project: Path):
    """项目是否已具备运行正式门禁的最小结构；返回 (ok, missing_state, missing_docs)。"""
    req_state, req_docs = _required_lists()
    state = project / "state"
    missing_state = [f for f in req_state if not (state / f).exists()]
    missing_docs = [f for f in req_docs if not (project / f).exists()]
    return (not missing_state and not missing_docs), missing_state, missing_docs


def _p(project: Path, rel: str) -> Path:
    return project / rel


def _first(project: Path, rels):
    for rel in rels:
        if _p(project, rel).exists():
            return _p(project, rel)
    return None


def _gate(name, layer, argv, needs=(), out=None, note=""):
    return {"name": name, "layer": layer, "argv": argv, "needs": list(needs), "out": out, "note": note}


def build_registry(project: Path):
    inventory = _first(project, ["state/asset_inventory.txt", "state/asset_inventory.json"])
    exchange = _first(project, ["state/current_exchange_pair_ledger_v2_20_8.json", "state/current_exchange_pair_ledger.json"])
    reaction = _first(project, ["state/reaction_impact_ledger_v2_20_9.json", "state/reaction_impact_ledger.json"])
    ratio_ledger = _first(project, ["state/single_relation_ratio_ledger_v2_20_11.json", "state/single_relation_ratio_ledger.json"])
    bible = _first(project, ["state/character_performance_bible_v2_20_0.json"])
    segments = _first(project, ["state/segment_map.json"])

    gates = []
    # ---------- A. 证据层 ----------
    gates.append(_gate("compact_format_qa", "A",
        [f"{S}/qa_compact_shot_format_v2_21_0.py", "{project}", "--report", "state/compact_shot_format_qa_v2_21_0.json"],
        out="state/compact_shot_format_qa_v2_21_0.json"))
    gates.append(_gate("final_output_schema", "A",
        [f"{S}/qa_final_output_schema.py", "{project}/episodes", "--json"]))
    gates.append(_gate("split_dialogue_ownership", "A",
        [f"{S}/qa_split_dialogue_ownership_v2_19_9.py", "{project}"],
        out="state/qa_split_dialogue_ownership.json", note="V2.19.9 续说说话人/冒号后台词零标签"))
    gates.append(_gate("direct_dialogue_coverage", "A",
        [f"{S}/qa_direct_dialogue_coverage_v2_20_0.py", "{project}", "--report", "state/direct_dialogue_coverage_qa_v2_20_0.json"],
        out="state/direct_dialogue_coverage_qa_v2_20_0.json"))

    if bible:
        gates.append(_gate("character_performance_bible", "A",
            [f"{S}/qa_character_performance_bible_v2_20_0.py", str(bible), "--report", "state/character_performance_bible_qa_v2_20_0.json"],
            needs=[str(bible)], out="state/character_performance_bible_qa_v2_20_0.json"))
    else:
        gates.append(_gate("character_performance_bible", "A", None,
            needs=["state/character_performance_bible_v2_20_0.json"]))
    gates.append(_gate("character_stimulus_appraisal", "A",
        [f"{S}/qa_character_stimulus_appraisal_v2_20_9.py", "{project}"]))
    gates.append(_gate("character_performance_execution", "A",
        [f"{S}/character_performance_execution_gate.py", "--project", "{project}", "--report", "state/character_performance_execution_gate.json"],
        out="state/character_performance_execution_gate.json"))

    gates.append(_gate("scene_blocking_anchor_pyramid", "A",
        [f"{S}/qa_scene_blocking_anchor_pyramid_v2_20_0.py", "{project}", "--report", "state/scene_blocking_anchor_pyramid_qa_v2_20_0.json"],
        out="state/scene_blocking_anchor_pyramid_qa_v2_20_0.json"))
    gates.append(_gate("lite_spatial_shot_inheritance", "A",
        [f"{S}/qa_lite_spatial_shot_inheritance_v2_20_1.py", "{project}"]))

    gates.append(_gate("cinematic_decision_contract", "A",
        [f"{S}/qa_cinematic_decision_contract_v2_21_1.py", "{project}", "--report", "state/cinematic_decision_qa_v2_21_1.json"],
        out="state/cinematic_decision_qa_v2_21_1.json"))
    if inventory and exchange:
        args = [f"{S}/qa_current_exchange_pair_v2_20_8.py", "{project}", "--exchange-ledger", str(exchange), "--inventory", str(inventory)]
        if reaction:
            args += ["--reaction-ledger", str(reaction)]
        args += ["--json", "state/current_exchange_pair_qa_v2_20_8.json"]
        gates.append(_gate("current_exchange_pair", "A", args,
            needs=[str(exchange), str(inventory)], out="state/current_exchange_pair_qa_v2_20_8.json"))
    else:
        gates.append(_gate("current_exchange_pair", "A", None,
            needs=["state/current_exchange_pair_ledger_v2_20_8.json", "state/asset_inventory.txt"]))
    if inventory and reaction:
        gates.append(_gate("dialogue_action_reaction_coverage", "A",
            [f"{S}/qa_dialogue_action_reaction_coverage_v2_20_9.py", "{project}", "--reaction-ledger", str(reaction),
             "--inventory", str(inventory), "--json", "state/dialogue_action_reaction_coverage_qa_v2_20_9.json"],
            needs=[str(reaction), str(inventory)], out="state/dialogue_action_reaction_coverage_qa_v2_20_9.json"))
    else:
        gates.append(_gate("dialogue_action_reaction_coverage", "A", None,
            needs=["state/reaction_impact_ledger_v2_20_9.json", "state/asset_inventory.txt"]))
    if inventory:
        args = [f"{S}/qa_single_relation_ratio_v2_20_11.py", "--project-root", "{project}", "--inventory", str(inventory)]
        if ratio_ledger:
            args += ["--ratio-ledger", str(ratio_ledger)]
        args += ["--json", "state/single_relation_ratio_qa_v2_20_11.json"]
        gates.append(_gate("single_relation_ratio_4to1", "A", args,
            needs=[str(inventory)], out="state/single_relation_ratio_qa_v2_20_11.json"))
    else:
        gates.append(_gate("single_relation_ratio_4to1", "A", None, needs=["state/asset_inventory.txt"]))
    gates.append(_gate("group_emotion_coverage", "A",
        [f"{S}/qa_group_emotion_coverage_v2_20_3.py", "{project}", "--report", "state/group_emotion_coverage_qa_v2_20_3.json"],
        out="state/group_emotion_coverage_qa_v2_20_3.json"))
    gates.append(_gate("single_closeup_shot_logic", "A",
        [f"{S}/qa_single_closeup_shot_logic_v2_20_4.py", "{project}"]))
    gates.append(_gate("direct_execution_semantics", "A",
        [f"{S}/qa_direct_execution_semantics_v2_21_1.py", "{project}", "--report", "state/direct_execution_semantics_qa_v2_21_1.json"],
        out="state/direct_execution_semantics_qa_v2_21_1.json",
        note="Humanoid按实际镜头核开场声明、明确主体及当前CH/PR绑定"))
    gates.append(_gate("prompt_control_budget", "A",
        [f"{S}/prompt_control_budget_gate.py", "--project", "{project}"]))

    # ---------- C. 条件层 ----------
    gates.append(_gate("fight_impact_reaction", "C",
        [f"{S}/fight_impact_reaction_gate.py", "{project}"], note="无动作片段时应自报 SKIP"))
    gates.append(_gate("xianxia_vfx", "C",
        [f"{S}/qa_xianxia_vfx_gate.py", "{project}"], note="修仙双 Gate 未 ACTIVE 时应自报 SKIP"))
    gates.append(_gate("runtime_critical_path", "C",
        [f"{S}/runtime_critical_path_gate.py", "--project", "{project}", "--report", "state/runtime_feasibility_report.json"],
        out="state/runtime_feasibility_report.json", note="发布核对与总检读取本轮时序证据"))
    gates.append(_gate("release_contract", "C",
        [f"{S}/release_contract_gate.py", "--project", "{project}", "--report", "state/release_contract_report.json"],
        out="state/release_contract_report.json", note="读取当前版本的时序证据及发布清单"))

    # ---------- B. 总检层 ----------
    gates.append(_gate("qa_validate", "B", [f"{S}/qa_validate.py", "{project}"],
        note="汇总本轮 Gate，按启用状态校验报告及发布合同"))

    inputs = {"inventory": inventory, "exchange": exchange, "reaction": reaction, "ratio_ledger": ratio_ledger, "bible": bible}
    return gates, inputs


ROUTE_MAP = [
    (r"SOURCE|MAPPING|LOCATOR|SPEAKER|DIALOGUE_OWNER|VERBATIM", "01/14"),
    (r"TEMPORAL_GRAPH|NATURAL_RUNTIME|DURATION|BOUNDARY|CONTAINER|PACING|CARD_DURATION", "05"),
    (r"RUNTIME_FEASIBILITY|RUNTIME_RELEASE", "17"),
    (r"CARD_", "05"),
    (r"ANCHOR|BLOCKING|TERMINAL|CONTINUITY|HANDOFF|SPATIAL|SEAT|ZONE|PROP_|DELTA|CLOCK_FACE|DENSE_", "09"),
    (r"OWNER|AXIS|EYE_|COVERAGE|RELATION|CLOSEUP|WIDE|LARGE_SCALE|INFORMATION|GROUP_", "11"),
    (r"LENS|FOCUS|LIGHT|PHYSICAL|WEATHER|EXPOSURE|CROP", "12"),
    (r"CONTACT|IMPACT|PRECONTACT|VFX|RECOVERY|KINETIC|STYLE_IDENTITY|COMBO|FIGHT", "13"),
    (r"TAG|FORMAT|BUDGET|SEMANTIC|SCHEMA|ASSET_COVERAGE|BINDING|RAW|COMPACT|POSITION_SLOT", "14"),
    (r"RELEASE_|MANIFEST|SHA|PUBLISH|STALE|DELIVER", "17"),
]


def route_code(code: str) -> str:
    if code in {"HUMANOID_SHOT_SUBJECT_UNCLEAR", "HUMANOID_SHOT_BINDING_PLAN_INVALID", "HUMANOID_SHOT_BINDING_PLAN_COVERAGE"}:
        return "11/14"
    if code == "PROJECT_NOT_READY":
        return "14"
    if code.startswith("SHOT_DURATION"):
        return "05"
    if code.startswith("SPLIT_DIALOGUE"):
        return "14"
    if code.startswith("PROMPT_CONTROL_BUDGET"):
        return "14"
    if code in ("HARD_FAIL", "UNSPECIFIED_FAILURE"):
        return "14/17"
    for pat, route in ROUTE_MAP:
        if re.search(pat, code):
            return route
    return "14"


def extract_codes(text: str):
    codes = set(CODE_RE.findall(text or ""))
    # 仅保留带下划线的复合码；裸词（如 HARD_FAIL 之外的单词）不进路由清单
    return sorted(c for c in codes if "_" in c)


def report_status_from_file(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None, []
    status = str(data.get("status") or data.get("result") or data.get("overall") or "").upper() or None
    codes = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("code", "failure_code", "error_code") and isinstance(v, str):
                    codes.append(v)
                elif k in ("codes", "failures", "errors", "issues", "hard_fails", "hard_failures") and isinstance(v, list):
                    for item in v:
                        if isinstance(item, str):
                            codes.extend(extract_codes(item))
                        elif isinstance(item, dict):
                            c = item.get("code") or item.get("failure_code")
                            if c:
                                codes.append(str(c))
                walk(v)
        elif isinstance(o, list):
            for item in o:
                walk(item)
    walk(data)
    return status, sorted(set(codes))


def run_gate(gate, project: Path, timeout=300):
    name = gate["name"]
    t0 = time.time()
    if not gate["argv"]:
        return {"name": name, "layer": gate["layer"], "status": "SKIP", "exit": None,
                "codes": ["MISSING_INPUT"], "missing": gate["needs"], "note": gate["note"], "duration_ms": 0}
    missing = [n for n in gate["needs"] if not Path(n).exists()]
    if missing:
        return {"name": name, "layer": gate["layer"], "status": "SKIP", "exit": None,
                "codes": ["MISSING_INPUT"], "missing": missing, "note": gate["note"], "duration_ms": 0}
    script = ROOT / gate["argv"][0]
    if not script.exists():
        return {"name": name, "layer": gate["layer"], "status": "SKIP", "exit": None,
                "codes": ["SCRIPT_MISSING"], "missing": [gate["argv"][0]], "duration_ms": 0}
    argv = [str(a).replace("{project}", str(project)) for a in gate["argv"]]
    try:
        proc = subprocess.run([PY, "-X", "utf8", str(script)] + argv[1:], cwd=str(project),
                              capture_output=True, encoding="utf-8", timeout=timeout)
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return {"name": name, "layer": gate["layer"], "status": "FAIL", "exit": "TIMEOUT",
                "codes": ["GATE_TIMEOUT"], "duration_ms": int((time.time() - t0) * 1000), "tail": f">{timeout}s"}
    dur = int((time.time() - t0) * 1000)
    codes = extract_codes(out)
    # qa_validate 风格 ERROR 行：只保留码部分
    for line in ERROR_LINE_RE.findall(out):
        head = line.split(":", 1)[0].strip()
        codes.extend(extract_codes(head))
    file_status = None
    if gate.get("out"):
        op = project / gate["out"]
        if op.exists():
            file_status, file_codes = report_status_from_file(op)
            codes = sorted(set(codes) | set(file_codes))
    ok = proc.returncode == 0 and file_status in (None, "PASS")
    status = "PASS" if ok else "FAIL"
    # 脚本自定义的 SKIP 语义（如无动作片段）
    if ok and codes and set(codes) <= SKIP_CODES:
        status = "SKIP"
    tail = "\n".join([l for l in out.strip().splitlines() if l.strip()][-6:])
    return {"name": name, "layer": gate["layer"], "status": status, "exit": proc.returncode,
            "codes": codes, "file_status": file_status, "duration_ms": dur, "tail": tail, "note": gate["note"]}


def main():
    ap = argparse.ArgumentParser(description="V2.28 unified gate runner")
    ap.add_argument("--project")
    ap.add_argument("--json")
    ap.add_argument("--only", help="逗号分隔的 Gate 名过滤")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        if not args.project:
            ap.error("--list requires --project to resolve input paths")
        gates, _ = build_registry(Path(args.project).resolve())
        for g in gates:
            print(f"{g['layer']}  {g['name']:36s} {';'.join(g['argv'] or [])[:110]}")
        return 0
    if not args.project:
        ap.error("--project is required")
    project = Path(args.project).resolve()
    if not project.exists():
        print(json.dumps({"status": "ERROR", "code": "PROJECT_NOT_FOUND", "project": str(project)}, ensure_ascii=False))
        return 2

    gates, inputs = build_registry(project)
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        unknown = wanted - {g["name"] for g in gates}
        if unknown:
            ap.error("unknown gates: " + ", ".join(sorted(unknown)))
        gates = [g for g in gates if g["name"] in wanted]

    ready, missing_state, missing_docs = check_readiness(project)
    results, t_all = [], time.time()
    for g in gates:
        r = run_gate(g, project, timeout=args.timeout)
        # 假阳性防护：项目结构不完整时，单项脚本返回 PASS 也不可信（部分脚本对缺文件静默通过）
        if not ready and r["status"] == "PASS":
            r["status"] = "FAIL"
            r["codes"] = sorted(set(r.get("codes", [])) | {"PROJECT_NOT_READY"})
            r["note"] = (r.get("note") or "") + " [PASS suppressed: project structure incomplete]"
        results.append(r)
        print(f"[{r['status']:4}] {g['layer']} {r['name']:36s} {r.get('duration_ms',0):>6}ms  {','.join(r.get('codes',[])[:6])}")

    failed = [r for r in results if r["status"] == "FAIL"]
    skipped = [r for r in results if r["status"] == "SKIP"]
    passd = [r for r in results if r["status"] == "PASS"]

    upstream, seen = [], set()
    for r in failed:
        for code in (r["codes"] or ["UNSPECIFIED_FAILURE"]):
            key = (code, route_code(code))
            if key in seen:
                continue
            seen.add(key)
            upstream.append({"code": code, "route": route_code(code), "gate": r["name"]})

    report = {
        "workflow_version": "2.28.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": str(project),
        "status": "PASS" if ready and results and not failed else "FAIL",
        "gates": [{k: v for k, v in r.items() if k != "tail"} for r in results],
        "gate_tails": {r["name"]: r.get("tail", "") for r in results if r["status"] != "PASS"},
        "return_upstream": upstream,
        "summary": {"total": len(results), "pass": len(passd), "fail": len(failed), "skip": len(skipped)},
        "skipped": [r["name"] for r in skipped],
        "inputs_seen": {k: (str(v) if v else None) for k, v in inputs.items()},
        "readiness": {"ok": ready, "missing_state": missing_state, "missing_docs": missing_docs},
        "timings_ms": {r["name"]: r.get("duration_ms", 0) for r in results},
        "total_ms": int((time.time() - t_all) * 1000),
    }
    out = Path(args.json) if args.json else (project / "state" / "gates_v2_28_report.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nstatus={report['status']}  pass={len(passd)} fail={len(failed)} skip={len(skipped)}  "
          f"total={report['total_ms']}ms  report={out}")
    if upstream:
        print("return_upstream:")
        for u in upstream[:25]:
            print(f"  {u['code']} -> {u['route']} (from {u['gate']})")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
