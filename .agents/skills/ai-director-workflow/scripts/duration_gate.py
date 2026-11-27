#!/usr/bin/env python3
"""Deterministic QA for V2.12 duration budgets.
Input JSON schema:
{
  "execution_cap": 15,
  "block_runtime_preferred": 17.5,
  "cards": [
    {"id":"1-1A","runtime_preferred":9.3,"runtime_floor":8.5,"draw_duration":10,"split_reason":"BEAT_SAFETY_SPLIT"},
    {"id":"1-1B","runtime_preferred":8.2,"runtime_floor":7.4,"draw_duration":9,"split_reason":"MODEL_CAP_SPLIT"}
  ]
}
"""
import json, math, sys

from shot_timing import MINIMUM_SEGMENT_SECONDS

ALLOWED_EXTRA_SPLIT_REASONS={"MODEL_COMPLEXITY_SPLIT","SCENE_BOUNDARY","BEAT_SAFETY_SPLIT","MODEL_CAP_SPLIT"}

def validate(d):
    errs=[]
    cap=float(d["execution_cap"])
    block=float(d["block_runtime_preferred"])
    cards=d.get("cards",[])
    if not cards:
        return ["NO_CARDS"]
    total=0.0
    for c in cards:
        rid=c.get("id","?")
        rp=float(c["runtime_preferred"])
        rf=float(c.get("runtime_floor",rp))
        draw=float(c["draw_duration"])
        total+=draw
        if draw<MINIMUM_SEGMENT_SECONDS: errs.append(f"SEGMENT_DURATION_BELOW_MINIMUM:{rid}")
        if draw>cap+1e-9: errs.append(f"DRAW_DURATION_EXCEEDS_CAP:{rid}")
        if draw+1e-9<rf: errs.append(f"DIALOGUE_OR_ACTION_COMPRESSION:{rid}")
        extra=draw-rp
        occ=(rp/draw) if draw>0 else 0
        if occ<0.72 and extra>1.5 and not c.get("justified_hold",False):
            errs.append(f"LOW_RUNTIME_OCCUPANCY:{rid}")
        if math.isclose(draw,cap,abs_tol=1e-9) and rp<=cap-2 and not c.get("container_max_justified",False):
            errs.append(f"CONTAINER_AS_TARGET:{rid}")
    inflation=total-block
    if inflation>2 and (inflation/max(block,0.001))>0.20:
        errs.append("DURATION_INFLATION")
    if block<=cap and len(cards)>1:
        legal=all(c.get("split_reason") in ALLOWED_EXTRA_SPLIT_REASONS for c in cards[1:])
        complexity=any(c.get("split_reason") in {"MODEL_COMPLEXITY_SPLIT","SCENE_BOUNDARY"} for c in cards)
        if not (legal and complexity):
            errs.append("OVERSEGMENTATION")
    return errs

def main():
    d=json.load(sys.stdin)
    if d.get("schema_version")=="1.0" and any("shots" in c for c in d.get("cards",[])):
        from runtime_critical_path_gate import evaluate
        report=evaluate(d)
        print(json.dumps(report,ensure_ascii=False,indent=2))
        return 0 if report["status"]=="PASS" else 1
    errs=validate(d)
    print(json.dumps({"status":"PASS" if not errs else "FAIL","scope":"LEGACY_ARITHMETIC_ONLY","natural_runtime_status":"NOT_VERIFIED","errors":errs},ensure_ascii=False,indent=2))
    return 0 if not errs else 1

if __name__=="__main__":
    raise SystemExit(main())
