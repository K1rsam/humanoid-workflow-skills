#!/usr/bin/env python3
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))
from model_container_capability_resolver import resolve
from cross_segment_edit_interface_gate import evaluate
from cross_segment_edit_interface_gate import evaluate_ledger as evaluate_edit_ledger
from prompt_control_budget_gate import evaluate_plan, evaluate_text
from continuity_edit_gate import _expected_same_scene_boundaries
from continuity_edit_gate import validate_reference_blocking_confirmations


def load(name):
    return json.loads((ROOT / "tests" / "fixtures" / name).read_text(encoding="utf-8"))

checks=[]

def check(name, cond, detail=None):
    checks.append((name, bool(cond), detail))

# Capability resolver
r=resolve("Seedance 2.5",15,"MODEL_DEFAULT","Seedance 2.0")
check("2.0->2.5 default container upgrades to 30", r["status"]=="PASS" and r["director_container_ceiling_seconds"]==30, r)
r=resolve("Seedance 2.5",15,"USER_EXPLICIT","Seedance 2.0")
check("2.5 explicit 15 remains 15", r["status"]=="PASS" and r["director_container_ceiling_seconds"]==15, r)
r=resolve("Seedance 2.0",30,"USER_EXPLICIT",None)
check("2.0 explicit 30 rejected", r["status"]=="ERROR" and r["error"]=="USER_CONTAINER_EXCEEDS_MODEL_CAP", r)
r=resolve("Seedance 2.5",None,"MODEL_DEFAULT",None)
check("2.5 missing request resolves model default 30", r["status"]=="PASS" and r["director_container_ceiling_seconds"]==30, r)
r=resolve("Seedance 2.5",0,"USER_EXPLICIT",None)
check("non-positive explicit container rejected", r["status"]=="ERROR" and r["error"]=="INVALID_CONTAINER_VALUE", r)

# Editorial interfaces
for name, should_pass, expected_error in [
    ("edit_good_reaction.json", True, None),
    ("edit_good_door.json", True, None),
    ("edit_bad_same_closeup.json", False, "CROSS_CARD_SAME_SUBJECT_SAME_SCALE"),
    ("edit_bad_reenact.json", False, "CROSS_CARD_REENACTMENT"),
]:
    d=load(name); res=evaluate(d["outgoing"],d["incoming"],d["interface"])
    if should_pass:
        check(name, res["status"]=="PASS", res)
    else:
        check(name, res["status"]=="FAIL" and expected_error in res["errors"], res)

res=evaluate(
    {"visual_owner":"男二","shot_size":"MCU","camera_angle_deg":355,"motion_state":"STATIC"},
    {"visual_owner":"男二","shot_size":"CU","camera_angle_deg":5,"motion_state":"STATIC"},
    {"bridge_type":"NONE","visual_discontinuity_mask_method":None,"padding_only":False},
)
check("adjacent close scales and wrapped angle are high risk", "CROSS_CARD_SAME_SUBJECT_SAME_SCALE" in res["errors"], res)

res=evaluate(
    {"visual_owner":"甲","shot_size":"MS","camera_angle_deg":0,"motion_state":"MOVING","terminal_canonical_state_hash":"A"},
    {"visual_owner":"乙","shot_size":"CU","camera_angle_deg":90,"motion_state":"STATIC","start_canonical_state_hash":"B"},
    {"bridge_type":"REACTION_RECEIVER","visual_discontinuity_mask_method":"SUBJECT_CHANGE","padding_only":False},
)
check("canonical state mismatch rejected", "EDIT_INTERFACE_WORLD_STATE_BREAK" in res["errors"], res)

# Strict ledger contract: boundary mode + camera side, with scene breaks exempt
# from same-state hashes and MATCH_CONTINUE requiring exact state equality.
d=load("edit_good_reaction.json")
res=evaluate(d["outgoing"],d["incoming"],d["interface"],require_machine_fields=True)
check("strict edit interface contract passes",res["status"]=="PASS",res)
ledger_entry={"from_segment_id":"A","to_segment_id":"B",**d}
ledger_res=evaluate_edit_ledger({"interfaces":[ledger_entry]},require_entries=True,expected_boundary_count=1)
check("strict edit ledger coverage passes",ledger_res["status"]=="PASS",ledger_res)
res=evaluate(
    {"visual_owner":"甲","shot_size":"MS","camera_angle_deg":0,"motion_state":"STATIC","terminal_canonical_state_hash":"A"},
    {"visual_owner":"乙","shot_size":"CU","camera_angle_deg":60,"motion_state":"STATIC","start_canonical_state_hash":"A"},
    {"bridge_type":"REACTION_RECEIVER"},require_machine_fields=True,
)
check("missing boundary mode and camera side rejected",
      "EDIT_INTERFACE_BOUNDARY_MODE_MISSING" in res["errors"] and "EDIT_INTERFACE_CAMERA_SIDE_MISSING" in res["errors"],res)
res=evaluate(
    {"visual_owner":"甲","shot_size":"MS","camera_angle_deg":0,"camera_side":"A","motion_state":"STATIC","terminal_canonical_state_hash":"OLD"},
    {"visual_owner":"甲","shot_size":"MS","camera_angle_deg":0,"camera_side":"B","motion_state":"STATIC","start_canonical_state_hash":"NEW"},
    {"boundary_mode":"SCENE_BREAK","same_scene":False,"bridge_type":"CUT"},require_machine_fields=True,
)
check("scene break permits a new canonical state",res["status"]=="PASS",res)
res=evaluate(
    {"visual_owner":"甲","shot_size":"MS","camera_angle_deg":0,"camera_side":"A","motion_state":"MOVING","terminal_canonical_state_hash":"OLD"},
    {"visual_owner":"甲","shot_size":"CU","camera_angle_deg":40,"camera_side":"A","motion_state":"MOVING","start_canonical_state_hash":"NEW"},
    {"boundary_mode":"MATCH_CONTINUE","same_scene":True,"bridge_type":"MATCH_ON_ACTION","same_subject_exception_reason":"动作匹配"},require_machine_fields=True,
)
check("match continue rejects state mismatch","EDIT_INTERFACE_WORLD_STATE_BREAK" in res["errors"],res)

# Prompt control budget: shot text uses its own duration tier (1-2/3-5/6-10s),
# supports full-width colons and includes continuation lines in the count.
compact="""前缀：真人电影质感。\n固定场景锚点：门与桌固定。\n站位锁定：甲站在桌边。\n时长：2秒\n镜头1：近景固定机位拍甲抬眼。"""
res=evaluate_text(compact,10,character_names=["甲"])
check("compact prompt passes duration-paired shot budget",res["status"]=="PASS",res)
overloaded="时长：2秒\n镜头1："+("复杂控制描述"*22)
res=evaluate_text(overloaded,30,character_names=["甲"])
check("2-second shot cannot borrow 30-second card budget",
      any(i["code"]=="PROMPT_CONTROL_BUDGET_SHOT_LINE_CHARS" and i["limit"]==100 for i in res["issues"]),res)
multiline="时长: 3秒\n镜头1: "+("甲向前。"*16)+"\n"+("继续叠加控制。"*16)
res=evaluate_text(multiline,10,character_names=["甲"])
check("multiline shot body is fully counted",
      any(i["code"]=="PROMPT_CONTROL_BUDGET_SHOT_LINE_CHARS" and i["limit"]==160 for i in res["issues"]),res)
res=evaluate_text("镜头1：近景固定机位拍甲。",10,character_names=["甲"])
check("unpaired shot duration is hard fail",any(i["code"]=="PROMPT_CONTROL_BUDGET_SHOT_DURATION_PAIRING" for i in res["issues"]),res)
lip_conflict="时长：3秒\n镜头1：系统音画外传来，甲嘴唇静止但同时开口对口型。"
res=evaluate_text(lip_conflict,10,character_names=["甲"])
check("VO static-lip contradiction rejected",any(i["code"]=="LIP_SYNC_SEMANTIC_CONFLICT" for i in res["issues"]),res)

bad_camera_target="""时长：2秒
镜头1：单人近景，摄影机同侧起幅，守手部落点，动作毕落幅，甲脸色骤变。"""
res=evaluate_text(bad_camera_target,2,character_names=["甲"])
check("hand landing camera target requires a matching hand or prop action",any(i["code"]=="CAMERA_TARGET_ACTION_MISMATCH" for i in res["issues"]),res)

good_camera_target="""时长：2秒
镜头1：动作近景，摄影机同侧起幅，守手部落点，甲把资料递给乙，乙双手接稳。"""
res=evaluate_text(good_camera_target,2,character_names=["甲","乙"])
check("hand landing camera target passes for a real prop handoff",not any(i["code"]=="CAMERA_TARGET_ACTION_MISMATCH" for i in res["issues"]),res)
exception={"scope":"ACTION","reason":"连续格斗因果与接触点不可删","multiplier":1.5}
res=evaluate_text(overloaded,30,character_names=["甲"],exception=exception,is_action=True)
check("explicit action exception is applied",res.get("exception_applied") is not None,res)
strict_cfg={"machine_continuity_gates_required":True,"prompt_control_budget":{"enabled":True,"profile":"COMPACT_LIVE_ACTION_DIALOGUE"}}
res=evaluate_plan(load("prompt_plan_empty.json"),strict_cfg)
check("strict prompt budget cannot pass zero segments",
      any(i["code"]=="PROMPT_CONTROL_BUDGET_SEGMENTS_MISSING" for i in res["issues"]),res)
res=evaluate_plan(load("prompt_plan_empty.json"),{"workflow_version":"2.21.1-project"})
check("workflow_version 2.21.1 activates strict prompt budget",
      any(i["code"]=="PROMPT_CONTROL_BUDGET_SEGMENTS_MISSING" for i in res["issues"]),res)
res=evaluate_plan(load("prompt_plan_empty_units.json"),strict_cfg)
check("strict prompt budget requires execution units",
      any(i["code"]=="PROMPT_CONTROL_BUDGET_EXECUTION_UNITS_MISSING" for i in res["issues"]),res)
res=evaluate_plan(load("prompt_plan_empty_direct.json"),strict_cfg)
check("strict prompt budget requires direct prompt text",
      any(i["code"]=="PROMPT_CONTROL_BUDGET_DIRECT_PROMPT_MISSING" for i in res["issues"]),res)

# Scene identity aliases and scene-asset blocking ownership.
scene_map={"segments":[{"segment_id":"A","production_scene_id":"P1"},{"segment_id":"B","production_scene_id":"P1"},{"segment_id":"C","source_scene_id":"S2"}]}
check("production_scene_id drives boundary count",_expected_same_scene_boundaries(scene_map)==1,scene_map)
bad_assets=validate_reference_blocking_confirmations(load("reference_blocking_false.json"))
good_assets=validate_reference_blocking_confirmations(load("reference_blocking_valid.json"))
check("empty scene image cannot confirm blocking",any(i["code"]=="SCENE_ASSET_FALSE_BLOCKING_CONFIRMATION" for i in bad_assets),bad_assets)
check("character blockout evidence may confirm blocking",good_assets==[],good_assets)

failed=[c for c in checks if not c[1]]
for name,ok,detail in checks:
    print(("PASS" if ok else "FAIL"), "-", name)
    if not ok:
        print(detail)
if failed:
    raise SystemExit(1)
print(f"ALL_SELF_TESTS_PASS ({len(checks)} checks)")
