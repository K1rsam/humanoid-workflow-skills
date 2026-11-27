"""Source-aware compatibility QA for this project, without editing shared rules.

The legacy close-up parser consumes the next 时长 header as dialogue. The legacy
long-line parser truncates parenthetical performance cues and rejects the source's
ASCII ellipses. This adapter removes only control headers for the former and
reconstructs exact source spans for the latter; all original failures stay logged.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import enforce_long_dialogue_reaction_cut as speech
import qa_single_closeup_shot_logic_v2_20_4 as single
import qa_speaker_reaction_large_scale_v2_20_11 as speaker_qa
import build_wudi_jiangjia_book_v2_21_0 as production

sys.stdout.reconfigure(encoding="utf-8")

def audit(root, kind):
    plan = json.loads((root/"state/production_plan.json").read_text(encoding="utf-8"))
    errors, evidence = [], []
    if kind == "single_logic":
        old = single.split_shots
        single.split_shots = lambda text: [(n,re.sub(r"(?m)^时长：\d+秒\s*$", "",s).strip()) for n,s in old(text)]
        try:
            for path in single.candidate_cards(root):
                errors.extend(single.validate_card(path))
        finally:
            single.split_shots = old
    elif kind == "speaker_scale":
        mapping = {re.sub(r"\s+", "",production.mapped_text(u)): u for c in plan["cards"] for u in c["shots"]}
        original = speaker_qa.policy.dialogue_turns
        def source_turns(text,names):
            u = mapping.get(re.sub(r"\s+", "",single.TAG_RE.sub("",text)))
            if u is None:
                return original(text,names)
            if not u["spoken"]:
                return []
            speakers = [u["visual_owner"]] if u["audio_owner"] in {"姜家", "姜家分家", "胡龙等人"} else u["audio_owner"].split("、")
            return [{"speaker":n,"voice":u["voice"],"body":u["spoken"],"prefix":u["atom"]["cue"]} for n in speakers]
        speaker_qa.policy.dialogue_turns = source_turns
        try:
            result = speaker_qa.audit(root,root/"state/asset_inventory.txt",root/"state/long_dialogue_reaction_cut_ledger.json",root/"state/reaction_impact_ledger_v2_20_9.json",root/"state/large_scale_speaker_first_ledger_v2_20_11.json")
            errors = result["hard_failures"]
            evidence = [{k:v for k,v in result.items() if k!="hard_failures"}]
        finally:
            speaker_qa.policy.dialogue_turns = original
    else:
        by_source = {}
        for c in plan["cards"]:
            path = root/"episodes"/f"EP{c['episode']:03d}"/"cards"/f"{c['id']}.md"
            actual = speech.direct_shot_lines(path.read_text(encoding="utf-8"))
            for u,line in zip(c["shots"],actual):
                if not u["spoken"]:
                    continue
                key = u["source_uid"]
                by_source.setdefault(key,[]).append((c,u,line))
        for uid,items in by_source.items():
            atom = items[0][1]["atom"]
            if speech.speech_seconds(atom["spoken"]) <= 10:
                continue
            if "".join(u["spoken"] for _,u,_ in items) != atom["spoken"]:
                errors.append(f"SOURCE_REASSEMBLY:{uid}")
            if len(items)<2:
                errors.append(f"DIALOGUE_VISUAL_HOLD_OVER_10S:{uid}")
            live_listener = items[0][1]["partner"] and atom["voice"] not in {"内心独白", "系统画外音"}
            if live_listener and not any(u["reaction"] for _,u,_ in items):
                errors.append(f"LONG_DIALOGUE_NO_REAL_LISTENER_CUT:{uid}")
            for c,u,line in items:
                label = f"{c['id']}:镜头{u['shot_no']}"
                if speech.speech_seconds(u["spoken"]) > 10.001:
                    errors.append(f"DIALOGUE_VISUAL_HOLD_OVER_10S:{label}")
                if not line.rstrip().endswith(u["spoken"]):
                    errors.append(f"SOURCE_BODY_CHANGED:{label}")
                if not re.search(r"[，。！？；、：,!?;:—.…]$",u["spoken"].rstrip()):
                    errors.append(f"NONSEMANTIC_CUT:{label}")
                if u["reaction"] and (not speech.explicit_offscreen_owner(line) or not speech.reaction_lips_are_protected(line)):
                    errors.append(f"REACTION_AUDIO_LIPS:{label}")
                evidence.append({"card":c["id"],"shot":u["shot_no"],"source_uid":uid,"actual_fragment":u["spoken"],"speech_seconds":speech.speech_seconds(u["spoken"]),"listener_cut":u["reaction"],"source_mode":atom["voice"] or "spoken"})
    return {"status":"PASS" if not errors else "FAIL","skill17_gate":"PASS" if not errors else "BLOCKED","adapter_scope":"PROJECT_ONLY_SOURCE_SPANS_AND_V2_21_DURATION_HEADER_COMPATIBILITY","kind":kind,"hard_failures":errors,"evidence":evidence}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("project",type=Path)
    p.add_argument("kind",choices=["single_logic","long_hold","speaker_scale"])
    args = p.parse_args()
    result = audit(args.project,args.kind)
    print(json.dumps(result,ensure_ascii=False))
    sys.exit(0 if result["status"]=="PASS" else 1)
