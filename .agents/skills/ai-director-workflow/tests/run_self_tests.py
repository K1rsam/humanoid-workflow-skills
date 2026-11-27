#!/usr/bin/env python3
import json, importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('gate',ROOT/'tools/scene_frame_continuity_gate.py')
g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
fx=ROOT/'tests/fixtures'
load=lambda n: json.loads((fx/n).read_text(encoding='utf-8'))
checks=[]
checks.append(('valid_local_move', g.compare_states(load('state_A.json'),load('state_B_valid.json'))==[]))
checks.append(('detect_global_translation','CROSS_CARD_GLOBAL_TRANSLATION' in g.compare_states(load('state_A.json'),load('state_B_translation.json'))))
checks.append(('detect_frame_reset','SCENE_FRAME_REINITIALIZED' in g.compare_states(load('state_A.json'),load('state_B_frame_reset.json'))))
checks.append(('detect_global_rotation','CROSS_CARD_GLOBAL_ROTATION' in g.compare_states(load('state_A.json'),load('state_B_rotation.json'))))
checks.append(('detect_fixed_anchor_drift','FIXED_ANCHOR_DRIFT' in g.compare_states(load('state_A.json'),load('state_B_anchor_drift.json'))))
checks.append(('detect_fixed_anchor_missing','FIXED_ANCHOR_MISSING' in g.compare_states(load('state_A.json'),load('state_B_anchor_missing.json'))))
valid=g.validate_prompt((fx/'prompt_valid_B.txt').read_text(encoding='utf-8'),True,True)
checks.append(('valid_prompt',valid==[]))
bad=g.validate_prompt((fx/'prompt_relational_only.txt').read_text(encoding='utf-8'),True,True)
checks.append(('detect_reference_only','SCENE_FRAME_REFERENCE_ONLY' in bad))
checks.append(('detect_relational_only','RELATIONAL_ONLY_ANCHOR' in bad))
bad_a=g.validate_prompt((fx/'prompt_relational_only_A.txt').read_text(encoding='utf-8'),True,False)
checks.append(('detect_relational_only_without_start_anchor','RELATIONAL_ONLY_ANCHOR' in bad_a))
contaminated=g.validate_prompt(
    (fx/'prompt_fixed_anchor_contaminated.txt').read_text(encoding='utf-8'),
    True,True,character_names=['甲','乙'],
)
checks.append(('fixed_anchor_must_not_own_character_state','FIXED_ANCHOR_CONTAINS_CHARACTER_STATE' in contaminated))
checks.append(('fixed_anchor_must_not_own_dynamic_action','FIXED_ANCHOR_CONTAINS_DYNAMIC_ACTION' in contaminated))
terminal_copy=g.evaluate_ledger(load('continuity_bad_terminal_copy.json'))
checks.append(('detect_wrong_terminal_copy',any(i['code']=='TERMINAL_STATE_COPIED_FROM_START' for i in terminal_copy['issues'])))
terminal_evidence=g.evaluate_ledger(load('continuity_bad_terminal_copy.json'),require_records=True)
checks.append(('formal_terminal_reducer_required',any(i['code']=='TERMINAL_REDUCER_EVIDENCE_MISSING' for i in terminal_evidence['issues'])))
formal_state=load('state_A.json')
formal_ok=g.evaluate_ledger({'continuity_records':[{
    'segment_id':'FORMAL','start_state':formal_state,'terminal_state':formal_state,
    'terminal_state_source':'FORMAL_SHOT_REPLAY',
    'formal_terminal_hash':g.canonical_state_hash(formal_state),
}]},require_records=True)
checks.append(('formal_terminal_reducer_hash_passes',formal_ok['status']=='PASS'))
props=g.compare_states(load('state_dict_props_prev.json'),load('state_dict_props_bad_next.json'),boundary_strict=True)
checks.append(('dict_snapshot_character_state_supported',any(e.startswith('CHARACTER_STATE_MISMATCH') for e in props)))
checks.append(('prop_conservation_break_detected','PROP_CONSERVATION_BREAK' in props))
action_missing={
    'continuity_records':[{
        'segment_id':'X','start_state':load('state_A.json'),'terminal_state':load('state_A.json'),
        'action_events':[{'event_type':'MOVE','state_delta_required':True}],
    }]
}
action_result=g.evaluate_ledger(action_missing)
checks.append(('visible_action_requires_state_delta',any(i['code']=='ACTION_DELTA_MISSING' for i in action_result['issues'])))
for name,ok in checks: print(('PASS' if ok else 'FAIL'),name)
if not all(ok for _,ok in checks): raise SystemExit(1)
print('ALL_SELF_TESTS_PASS')
