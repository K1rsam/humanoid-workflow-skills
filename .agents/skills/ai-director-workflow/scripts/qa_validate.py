#!/usr/bin/env python3
"""Deterministic V2 structural QA. Semantic judgment remains Skills 15-17."""
from pathlib import Path
import json, re, sys, math

from shot_timing import MINIMUM_SEGMENT_SECONDS, project_segment_cap

REQUIRED_STATE = ['project_config.json','script_manifest.json','script_atoms.json','dramaturgy.json','visual_bible.json','asset_context.json','segment_map.json','reference_target_plan.json','treatment_plan.json','performance_plan.json','blocking_plan.json','continuity_ledger.json','shot_plan.json','cinematography_plan.json','action_vfx_plan.json','prompt_plan.json','coverage_ledger.json','integrity_report.json','score_state.json','calibration_state.json','dependency_graph.json','version_state.json']
REQUIRED_DOCS = ['01_剧本分析报告.md','02_全剧视觉圣经.md','03_片段分段表.md','04_人物连续性表.md','05_完整分镜表.md','06_评分报告.md','07_最终Seedance中文导演提示词_整本.md','08_整本Prompt索引.md']
FORBIDDEN_PROMPT_TOKENS = ['atom_uid','原子ID','SKILL','Skill ','评分：','qa_state','NEEDS_REVIEW','REVIEW_DEPENDENT','@人物','@场景','@道具','continuity_in','continuity_out','reference_target_id','reference_id','source_ref','director_shot_card_view','generation_result_id','target_match_assessment']
RELATIVE_ONLY = ['延续上一段','延续上一片段','保持上一镜','继续上一段','接上一段']
SHOT_SIZE_TOKENS = ['大全景','大远景','远景','全景','中远景','中景','中近景','近景','特写','极近特写','插入镜','细节镜','半身','全身']
MOVE_TOKENS = ['固定','静态','推','推进','拉','后拉','摇','移','横移','跟','跟拍','环绕','升','降','手持','稳定器','轨道','摇臂','起幅','落幅','守','到位','定位','首现']
PLACEMENT_TOKENS = ['机位','正面','侧面','同侧','轴','起幅','落幅','眼平','三分之四','过肩','OTS','肩','胳膊','后脑','clean','单人','双人','群像','前景','俯拍','仰拍','平视','背面','斜前方','关系']
WIDE_SIZE_TOKENS = ['大全景','大远景','远景','全景','EWS','WS','LS']
FOREGROUND_TOKENS = ['前景','框景','门框','门扇','柱','墙边','墙体边缘','桌角','椅背','花圈','白菊','花艺','肩','后脑','上臂','身体边缘','车身','车门框','后视镜','栏杆','树枝','叶片','雨棚','垃圾桶','岩石','foreground']
FOREGROUND_EXCEPTION_TOKENS = ['无遮挡','纯净全景','纯几何','监控式','极端空旷','空旷孤立']
PREFIX_SHORTHAND_TOKENS = ['保持上一段','保持上一镜','延续上一段','延续上一片段','同1-','同上','沿用上一段','风格不变','延续同一Look','保持同一Look']
SOURCE_ZONE_TOKENS = ['【剧本核对区｜不参与抽卡】','本片段对应原文：','分镜原文映射：','抽卡时长：']
BLOCKING_LOCK_TOKENS = ['站位锁定：','站位锁定:']
COMBAT_LOCK_TOKENS = ['战斗锚点锁定：','战斗锚点锁定:']  # V2.8.2 deprecated as standalone direct-prompt block
GENERIC_COMBAT_PHRASES = ['激烈交战','激烈战斗','连续厮杀','一番打斗','一番交锋','双方厮杀','双方交战','你来我往','大杀四方','挥枪击退多人','挥刀击退多人']
ACTION_DETAIL_TOKENS = ['刺','劈','砍','扫','挡','格','拨','架','闪','侧身','俯身','躲','踢','拳','肘','膝','抓','扭','摔','撞','压','推','拉','开枪','射击','格开','击中','擦过','错身','落马','倒地','失衡','回收','收枪','收刀']
OTS_TOKENS = ['过肩','OTS','肩后','dirty']
SLOWMO_TOKENS = ['升格','慢动作','slow motion','slow-motion','speed ramp','速度渐变']
RETURN_NORMAL_TOKENS = ['恢复正常速度','回到正常速度','恢复实时','正常速度落','正常速度']
PERFORMANCE_TOKENS = ['目光','视线','呼吸','下颌','嘴角','唇','嘴唇','肩颈','肩膀','手指','指尖','手部','身体','姿态','重心','前倾','后靠','停顿','不说话','不开口','看向','盯','锁住','收紧','松开','抬头','低头','直接说','平稳说','稍快说','语速','尾音','重音','皱眉','脸色','眼圈','一愣','一噎','长叹','惊恐','表情','不情不愿']
REFERENCE_TARGET_STATUSES = {'NO_EXTERNAL_REFERENCE','ACTIVE','HAS_REFERENCES','READY','CONFIRMED_FOR_STRUCTURE_ONLY','STRUCTURE_MATERIAL_ONLY'}

PHYSICAL_LEVEL_RANK = {'UNCONSCIOUS_IMMOBILE':0,'PASSIVE':1,'MINIMAL':2,'SEVERELY_LIMITED':3,'LIMITED':4,'NORMAL':5}
VULNERABLE_DEFAULT_FORBIDDEN = ['主动抬手','抬起手臂','伸手去接','主动伸手','坐起','自己起身','站起','站立起来']
BACKGROUND_MOTION_PROMPT_TOKENS = ['持续','疾驰','推进','移动','奔跑','交战','格挡','撤退','横穿','穿过','压进','前压','后退','拖离','冲过','挥动','飘动']
ACTION_PHASE_RANK = {'STAGING':1,'APPROACH':2,'WEAPON_RANGE':3,'ATTACK_INITIATION':4,'CONTACT_OR_EVASION':5,'PASS_THROUGH_OR_DISPLACEMENT':6,'RECOVERY_OR_SEPARATION':7,'NEXT_EXCHANGE_SETUP':8}
COMBAT_RANGE_RANK = {'LONG':1,'MID':2,'CLOSE':3,'CLINCH':4,'GROUND':5}
SPECTACLE_MOVE_TOKENS = ['高踢','飞踢','转身踢','旋风踢','360','空翻','飞身','腾空踢','旋转踢']
BAD_COMBAT_GAZE_TOKENS = ['眼神凌厉','杀气十足','帅气看向前方','直视镜头','看向镜头']
FAR_DISTANCE_TOKENS = {'far','distant','远','远距','远距离'}
CLOSE_DISTANCE_TOKENS = {'close','contact','weapon_range','近','近身','接触','武器距离'}

def load(p): return json.loads(p.read_text(encoding='utf-8'))
def arr(data,key):
    v=data.get(key,[]) if isinstance(data,dict) else []
    return v if isinstance(v,list) else []
def epnum(x):
    m=re.search(r'(\d+)',str(x or '')); return int(m.group(1)) if m else None

def _has_recognizable_movement(line):
    return any(tok in str(line or '') for tok in MOVE_TOKENS)

def _has_dialogue(line):
    body=re.sub(r'^\s*镜头\s*[一二三四五六七八九十0-9]+\s*[：:]\s*','',str(line or ''))
    if re.search(r'[“\"][^”\"]+[”\"]',body):
        return True
    return bool(re.search(r'(?:[\u4e00-\u9fffA-Za-z·]{1,16})(?:@\[[^\]]+\])?\s*[：:]\s*\S+',body))

def _needs_performance_warning(line):
    text=str(line or '')
    explicit_reaction='反应' in text
    dialogue=_has_dialogue(text)
    return (explicit_reaction or dialogue) and not any(tok in text for tok in PERFORMANCE_TOKENS)

def _reference_status_is_known(status):
    return str(status or '').upper() in REFERENCE_TARGET_STATUSES

def is_wide_size(value):
    s=str(value or '')
    if '中远景' in s:
        return False
    if any(tok in s for tok in ['大全景','大远景','远景','全景']):
        return True
    return bool(re.search(r'(?<![A-Z])(EWS|WS|LS)(?![A-Z])', s.upper()))

def flatten_shot_dicts(data):
    out=[]
    def walk(x):
        if isinstance(x,dict):
            if 'shot_uid' in x or ('shot_size' in x and ('camera_position' in x or 'shot_intent' in x)):
                out.append(x)
            for v in x.values(): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(data)
    # de-duplicate by object id surrogate / shot_uid+repr key
    seen=set(); uniq=[]
    for s in out:
        k=(str(s.get('shot_uid','')), str(s.get('shot_size','')), str(s.get('camera_position','')), str(s.get('shot_intent','')))
        if k in seen: continue
        seen.add(k); uniq.append(s)
    return uniq

def shot_sequences(data):
    seqs=[]
    def walk(x):
        if isinstance(x,list):
            if len(x)>=2 and all(isinstance(i,dict) for i in x) and sum(1 for i in x if 'shot_uid' in i or 'shot_size' in i)>=2:
                seq=[i for i in x if isinstance(i,dict) and ('shot_uid' in i or 'shot_size' in i)]
                if len(seq)>=2: seqs.append(seq)
            for i in x: walk(i)
        elif isinstance(x,dict):
            for v in x.values(): walk(v)
    walk(data)
    # de-dupe by shot uid sequence
    out=[]; seen=set()
    for seq in seqs:
        key=tuple(str(x.get('shot_uid','')) for x in seq)
        if key and key not in seen:
            seen.add(key); out.append(seq)
    return out

def near_size_rank(sh):
    r=sh.get('shot_size_rank')
    try: return float(r)
    except: pass
    z=str(sh.get('shot_size',''))
    # smaller number = wider; nearby values = similar scale
    table=[('大全景',1),('大远景',1.5),('远景',2),('全景',2.5),('中远景',3),('中景',4),('中近景',5),('近景',6),('特写',7),('极近',8)]
    for k,v in table:
        if k in z: return v
    return None

def world_anchor_map(sh):
    v=sh.get('character_world_anchors') or {}
    return v if isinstance(v,dict) else {}


def run_v221_contract_gates(root, state, cfg, strict_v221):
    """Run authoritative V2.21.1 gates without translating their result."""
    gate_errors=[]
    if strict_v221:
        from qa_direct_execution_semantics_v2_21_1 import evaluate_project as evaluate_direct_semantics
        direct_semantics=evaluate_direct_semantics(root)
        if direct_semantics.get('status')!='PASS':
            for issue in direct_semantics.get('hard_failures',[]):
                where=issue.get('file') or '?'
                if issue.get('shot') is not None:
                    where+=f" shot{issue['shot']}"
                gate_errors.append(f"{issue.get('code','DIRECT_EXECUTION_SEMANTIC_FAIL')}: {where}")

        # The current 4:1 gate is authoritative. Do not substitute the retired
        # equal-balance adapter or infer PASS from a ratio ledger alone.
        inventory=state/'asset_inventory.txt'
        if not inventory.is_file():
            gate_errors.append('SINGLE_RELATION_4_TO_1_INVENTORY_MISSING')
        else:
            from qa_single_relation_ratio_v2_20_11 import audit as audit_single_relation_ratio
            ratio_ledger=state/'single_relation_ratio_ledger_v2_20_11.json'
            ratio_result=audit_single_relation_ratio(root, inventory, ratio_ledger if ratio_ledger.exists() else None)
            if ratio_result.get('status')!='PASS':
                for issue in ratio_result.get('hard_failures',[]):
                    where=issue.get('card') or issue.get('episode') or '?'
                    if issue.get('shot') is not None:
                        where+=f" shot{issue['shot']}"
                    gate_errors.append(f"{issue.get('code','SINGLE_RELATION_4_TO_1_FAIL')}: {where}")

    from release_contract_gate import evaluate_project as evaluate_release_contract
    release_contract=evaluate_release_contract(root)
    if release_contract.get('status')=='FAIL':
        for issue in release_contract.get('issues',[]):
            where=issue.get('file') or issue.get('target') or '?'
            gate_errors.append(f"{issue.get('code','RELEASE_CONTRACT_FAIL')}: {where}")

    runtime_required=(cfg.get('runtime_feasibility_required') is True) or strict_v221
    if runtime_required or (state/'temporal_beat_graph.json').exists() or (state/'runtime_feasibility_report.json').exists():
        from runtime_critical_path_gate import evaluate_project as evaluate_runtime_project
        runtime=evaluate_runtime_project(root, require_stored_report=runtime_required)
        if runtime.get('status')!='PASS':
            gate_errors.append('NATURAL_RUNTIME_NOT_PASS: '+','.join(
                dict.fromkeys(i.get('code','INVALID_TEMPORAL_GRAPH') for i in runtime.get('issues',[]))
            ))

    if cfg.get('cinematic_decision_contract_required') is True or (state/'cinematic_decision_state.json').exists():
        from qa_cinematic_decision_contract_v2_21_1 import evaluate_project as evaluate_cinematic_decisions
        cinematic=evaluate_cinematic_decisions(root)
        if cinematic.get('status')!='PASS':
            for issue in cinematic.get('issues',[]):
                where=issue.get('beat') or issue.get('shot') or '?'
                gate_errors.append(f"{issue.get('code','CINEMATIC_DECISION_CONTRACT_FAIL')}: {where}")

    if cfg.get('character_performance_execution_required') is True or (state/'character_performance_execution_gate.json').exists():
        from character_performance_execution_gate import evaluate_project as evaluate_character_performance
        performance_execution=evaluate_character_performance(root)
        if performance_execution.get('status')!='PASS':
            for issue in performance_execution.get('errors',[]):
                where=issue.get('shot_uid') or issue.get('character') or issue.get('file') or '?'
                gate_errors.append(f"{issue.get('code','CHARACTER_PERFORMANCE_EXECUTION_FAIL')}: {where}")

    media_review=state/'generated_video_review.json'
    if cfg.get('generated_media_review_required') is True or media_review.exists():
        if not media_review.is_file():
            gate_errors.append('GENERATED_MEDIA_REVIEW_MISSING')
        else:
            from generated_video_review_gate_v2_21_1 import evaluate_file
            _, media_result=evaluate_file(media_review)
            if media_result.get('status')!='PASS':
                for issue in media_result.get('issues',[]):
                    gate_errors.append(f"{issue.get('code','GENERATED_MEDIA_REVIEW_FAIL')}: {issue.get('media_id','?')}")
            elif cfg.get('generated_media_review_required') is True and media_result.get('eligible_media_status')!='MEDIA_CONTINUITY_VALIDATED':
                gate_errors.append('GENERATED_MEDIA_REVIEW_NOT_READY: MEDIA_CONTINUITY_UNVERIFIED')

    timestamp_report=state/'timestamp_view_report.json'
    if cfg.get('timestamp_view_required') is True or timestamp_report.exists():
        from render_timestamp_shot_prompts_v2_21_1 import validate_report as validate_timestamp_report
        timestamp_result=validate_timestamp_report(root, timestamp_report)
        if timestamp_result.get('status')!='PASS':
            for issue in timestamp_result.get('issues',[]):
                gate_errors.append(f"{issue.get('code','TIMESTAMP_VIEW_FAIL')}: {issue.get('file','?')}")
    return gate_errors

def main():
    if len(sys.argv)!=2: print('usage: qa_validate.py output/<project>'); return 2
    root=Path(sys.argv[1]); state=root/'state'; errors=[]; warnings=[]
    if not root.exists(): print('ERROR missing',root); return 2
    for f in REQUIRED_STATE:
        if not (state/f).exists(): errors.append('missing state/'+f)
    for f in REQUIRED_DOCS:
        if not (root/f).exists(): errors.append('missing deliverable '+f)
    if errors:
        [print('ERROR:',x) for x in errors]; return 1
    cfg=load(state/'project_config.json'); segs=load(state/'segment_map.json'); refs=load(state/'reference_target_plan.json'); perf=load(state/'performance_plan.json'); cont=load(state/'continuity_ledger.json'); shots=load(state/'shot_plan.json'); cine=load(state/'cinematography_plan.json'); action=load(state/'action_vfx_plan.json'); prompts=load(state/'prompt_plan.json'); cov=load(state/'coverage_ledger.json'); scores=load(state/'score_state.json'); cal=load(state/'calibration_state.json')
    strict_label=' '.join(str(cfg.get(k) or '') for k in ('strict_mode','workflow_strict_mode','workflow_version','base_workflow_version')).upper()
    strict_v221=bool(cfg.get('machine_continuity_gates_required')) or '2.21.1' in strict_label
    model=cfg.get('model')
    aspect=cfg.get('aspect_ratio'); default_prompt_mode=cfg.get('default_prompt_mode','storyboard_shotlist')
    if model not in ['Seedance 2.0','Seedance 2.5']: errors.append('invalid model')
    try:
        target=project_segment_cap(cfg)
    except (ValueError, TypeError) as exc:
        errors.append(f'CONTAINER_LIMIT_INVALID: {exc}')
        target=0
    if 'container_source' in cfg and cfg.get('container_source') not in ['USER_EXPLICIT','MODEL_DEFAULT','PROJECT_DEFAULT','LEGACY_INHERITED']:
        errors.append('invalid container_source')
    if not re.match(r'^\d+:\d+$',str(aspect)): errors.append('invalid aspect_ratio')
    if cfg.get('interaction_mode')!='platform_embedded_noninteractive': errors.append('invalid interaction_mode')
    if cfg.get('parameter_source') not in ['host_platform','platform_api','host_platform_json','host_platform_env']: errors.append('invalid parameter_source')
    if default_prompt_mode != 'storyboard_shotlist': errors.append('default_prompt_mode must be storyboard_shotlist')

    segment_items=arr(segs,'segments')
    seg_index={}
    for s in segment_items:
        sid=str(s.get('segment_uid') or s.get('segment_id') or '')
        if not sid: errors.append('segment missing stable id'); continue
        seg_index[sid]=s
        if s.get('cross_episode'): errors.append(f'{sid}: cross-episode segment')
        if s.get('cross_scene') and not s.get('cross_scene_exception_reason'): errors.append(f'{sid}: cross-scene without explicit exception')
        bud=s.get('estimated_duration_seconds'); cap=s.get('target_container_seconds',target)
        try:
            if bud is not None and cap is not None and float(bud)>float(cap)+0.25: errors.append(f'{sid}: real duration {bud}s exceeds container {cap}s')
        except Exception: errors.append(f'{sid}: invalid duration')
        draw=s.get('draw_duration_seconds')
        if draw is None:
            errors.append(f'{sid}: missing draw_duration_seconds')
        else:
            try:
                draw_f=float(draw)
                if not draw_f.is_integer(): errors.append(f'{sid}: draw_duration_seconds must be integer')
                if draw_f < MINIMUM_SEGMENT_SECONDS: errors.append(f'SEGMENT_DURATION_BELOW_MINIMUM: {sid}: {draw_f:g}s')
                if draw_f > target: errors.append(f'DRAW_DURATION_EXCEEDS_CAP: {sid}: {draw_f:g}s > {target}s')
                if bud is not None and draw_f + 1e-6 < float(bud): errors.append(f'{sid}: draw duration {draw_f}s shorter than real budget {bud}s')
            except Exception: errors.append(f'{sid}: invalid draw_duration_seconds')
        units=s.get('execution_units',[]) or []
        for u in units:
            d=u.get('duration_seconds',u.get('estimated_duration_seconds'))
            if d is None: continue
            try: d=float(d)
            except: errors.append(f'{sid}: invalid execution duration'); continue
            if not math.isfinite(d): errors.append(f'{sid}: invalid execution duration'); continue
            if 'duration_seconds' in u and d < MINIMUM_SEGMENT_SECONDS:
                errors.append(f'SEGMENT_DURATION_BELOW_MINIMUM: {sid} execution unit: {d:g}s')
            if d > target + 1e-6:
                errors.append(f'DRAW_DURATION_EXCEEDS_CAP: {sid} execution unit: {d:g}s > {target}s')

    # atom coverage
    for a in arr(cov,'atoms'):
        st=str(a.get('status',''))
        critical=bool(a.get('critical',True))
        if critical and st in ['MISSING','DUPLICATED'] and not a.get('intentional_repeat'):
            errors.append(f"atom {a.get('atom_uid')}: {st}")

    # storyboard backend structure: precise coverage + wide foreground depth + speaker/listener ownership
    for sh in flatten_shot_dicts(shots):
        suid=sh.get('shot_uid','?')
        if not sh.get('camera_position'):
            errors.append(f"shot {suid}: missing camera_position")
        if not sh.get('visual_owner') and not sh.get('camera_subject'):
            errors.append(f"shot {suid}: missing visual_owner/camera_subject")
        if not sh.get('shot_crop') and not is_wide_size(sh.get('shot_size')):
            warnings.append(f"shot {suid}: missing shot_crop; verify framing is sketchable")
        ao=sh.get('audio_owner'); vo=sh.get('visual_owner')
        if ao and vo and str(ao)!=str(vo):
            if not sh.get('lip_sync_guard'):
                errors.append(f"shot {suid}: audio_owner != visual_owner without lip_sync_guard")
            if not sh.get('reaction_trigger') and not sh.get('shot_intent'):
                warnings.append(f"shot {suid}: listener/offscreen coverage lacks reaction_trigger")
        if is_wide_size(sh.get('shot_size')):
            if not sh.get('foreground_exception_reason'):
                if not sh.get('foreground_depth_strategy') or not sh.get('foreground_anchor'):
                    errors.append(f"shot {suid}: wide shot missing foreground_depth_strategy/foreground_anchor")
                if sh.get('foreground_obstruction_check') in [False, 'fail', 'FAIL', 'blocked']:
                    errors.append(f"shot {suid}: foreground obstructs critical information")

    # V2.3 adjacent-shot transition and blocking pin checks
    for seq in shot_sequences(shots):
        for prev,cur in zip(seq,seq[1:]):
            pid=prev.get('shot_uid','?'); cid=cur.get('shot_uid','?')
            psub=str(prev.get('visual_owner') or prev.get('camera_subject') or '')
            csub=str(cur.get('visual_owner') or cur.get('camera_subject') or '')
            same=bool(psub and csub and psub==csub) or bool(cur.get('same_subject_as_previous'))
            pr,cr=near_size_rank(prev),near_size_rank(cur)
            near=(pr is not None and cr is not None and abs(pr-cr)<=1)
            try: angle=float(cur.get('estimated_angle_delta_degrees',0) or 0)
            except: angle=0
            bridge=str(cur.get('transition_family') or cur.get('cut_relationship') or '')
            exception=str(cur.get('same_scale_exception_reason') or '')
            if same and near and angle < 30 and not bridge and not exception:
                errors.append(f'shot {cid}: same-subject similar-scale cut after {pid} lacks >=30deg/scale bridge/exception')
            # world anchors may not jump without an explicit movement reason
            pa,ca=world_anchor_map(prev),world_anchor_map(cur)
            for ch in set(pa) & set(ca):
                if str(pa[ch]) != str(ca[ch]) and not cur.get('position_change_reason'):
                    errors.append(f'shot {cid}: {ch} world anchor changed {pa[ch]} -> {ca[ch]} without position_change_reason')
            # slow motion must return to normal speed
            prof=str(cur.get('time_motion_profile') or '')
            if prof in ['slow_motion_insert','speed_ramp'] and not cur.get('return_to_normal_trigger'):
                errors.append(f'shot {cid}: time modulation missing return_to_normal_trigger')
            # V2.4 eye trace: large deliberate attention jumps need a reason. Missing fields remain a warning because
            # semantic eye anchors may be inferred by Skill14 when a shot is purely environmental.
            etd=str(cur.get('eye_trace_distance') or '').lower()
            if etd=='far' and not cur.get('eye_trace_exception_reason'):
                warnings.append(f'shot {cid}: far eye-trace jump without eye_trace_exception_reason')
            if not cur.get('incoming_eye_anchor'):
                warnings.append(f'shot {cid}: missing incoming_eye_anchor for eye-trace audit')
            if not prev.get('outgoing_eye_anchor'):
                warnings.append(f'shot {pid}: missing outgoing_eye_anchor for eye-trace audit')
            # V2.4 coverage economy: a final generated shot with explicitly zero unique value is not allowed.
            suv=cur.get('shot_unique_value')
            impact=str(cur.get('deletion_impact') or '').strip().lower()
            if isinstance(suv,list) and len(suv)==0 and impact in ['', 'none', 'no_loss', 'no loss']:
                errors.append(f'shot {cid}: redundant final coverage (shot_unique_value empty, deletion_impact={impact or "none"})')


    # V2.6 cinematography execution structural QA
    cine_shots=flatten_shot_dicts(cine)
    if not cine_shots:
        warnings.append('cinematography_plan has no per-shot cinematography_execution records')
    for cs in cine_shots:
        suid=cs.get('shot_uid','?')
        if not cs.get('lens_intent') and not cs.get('focal_length_family'):
            warnings.append(f'cinematography shot {suid}: missing lens_intent/focal_length_family')
        if not cs.get('focus_strategy'):
            warnings.append(f'cinematography shot {suid}: missing focus_strategy')
        if not cs.get('motivated_key_source'):
            warnings.append(f'cinematography shot {suid}: missing motivated_key_source')
        # exact numeric parameters need an explicit gate
        numeric_fields=['numeric_focal_length_candidate_mm','exact_cct_kelvin','exact_exposure_ev','exact_fps']
        if any(cs.get(k) not in [None,''] for k in numeric_fields) and not cs.get('numeric_parameter_prompt_allowed'):
            # allowed to exist in backend, but compiler may not emit it
            pass
        if str(cs.get('focus_strategy','')).lower() in ['rack','rack_focus','focus_transfer']:
            if not cs.get('focus_start_subject') or not cs.get('focus_end_subject') or not cs.get('focus_transfer_trigger'):
                errors.append(f'cinematography shot {suid}: rack focus missing start/end/trigger')
        if cs.get('natural_crop_strategy') and not cs.get('crop_protected_features'):
            warnings.append(f'cinematography shot {suid}: natural crop without crop_protected_features')
        compat=str(cs.get('lens_movement_compatibility') or '').strip().lower()
        if compat in ['fail','invalid','incompatible','not feasible','not_feasible']:
            errors.append(f'cinematography shot {suid}: lens/movement combination marked incompatible')
        clearance=str(cs.get('camera_path_clearance') or '').strip().lower()
        if clearance in ['blocked','insufficient','fail','invalid']:
            errors.append(f'cinematography shot {suid}: camera path clearance insufficient')

    # V2.6 critical prop handoff continuity (optional ledger under continuity state)
    transfers=[]
    if isinstance(cont,dict):
        transfers=cont.get('prop_transfer_ledger') or []
    if isinstance(transfers,dict): transfers=list(transfers.values())
    seen_transferred=set()
    for tr in transfers if isinstance(transfers,list) else []:
        if not isinstance(tr,dict): continue
        pid=str(tr.get('prop_id') or '')
        phase=str(tr.get('transfer_phase') or '').lower()
        if phase=='transferred':
            key=(pid,str(tr.get('source_atom_uid') or ''))
            if key in seen_transferred:
                errors.append(f'prop {pid or "?"}: duplicate transferred handoff event')
            seen_transferred.add(key)
            if not tr.get('ownership_after'):
                warnings.append(f'prop {pid or "?"}: transferred handoff missing ownership_after')
        if phase in ['contact','transferred'] and (not tr.get('giver_character') or not tr.get('receiver_character')):
            warnings.append(f'prop {pid or "?"}: handoff missing giver/receiver')

    # segment physical state / geometry visibility can be stored under top-level arrays or maps
    if isinstance(cine,dict):
        phys=cine.get('scene_physical_state_locks') or cine.get('scene_physical_state_lock') or []
        if isinstance(phys,dict): phys=list(phys.values())
        for ps in phys if isinstance(phys,list) else []:
            if not isinstance(ps,dict): continue
            if ps.get('weather_state') and ('rain' in str(ps.get('weather_state')).lower() or '雨' in str(ps.get('weather_state'))):
                if not ps.get('rain_vector_text'):
                    warnings.append('rainy physical state missing rain_vector_text')
            wind=str(ps.get('wind_vector_text') or '').strip().lower()
            no_wind_tokens={'none','no wind','无风','静风','0','n/a','na'}
            if wind and wind not in no_wind_tokens and not ps.get('environment_motion_map'):
                warnings.append('wind physical state missing environment_motion_map')

    # V2.5 external reference / previs structural QA
    ref_status=str(refs.get('status','NO_EXTERNAL_REFERENCE')).upper() if isinstance(refs,dict) else 'INVALID'
    if not _reference_status_is_known(ref_status):
        warnings.append(f'reference_target_plan unusual status: {ref_status}')
    if isinstance(refs,dict) and ref_status!='NO_EXTERNAL_REFERENCE':
        sources=refs.get('reference_sources') or []
        if not isinstance(sources,list) or not sources:
            errors.append('reference_target_plan active but reference_sources missing')
        else:
            for r in sources:
                if not isinstance(r,dict):
                    errors.append('reference source is not object'); continue
                rid=str(r.get('reference_id') or '')
                for key in ['reference_kind','scope','role_tags','confidence']:
                    if key not in r or r.get(key) in [None,'',[]]:
                        errors.append(f'reference {rid or "<unknown>"}: missing {key}')
                conf=str(r.get('confidence') or '').upper()
                if conf not in ['HIGH','MEDIUM','LOW']:
                    warnings.append(f'reference {rid or "<unknown>"}: unusual confidence {conf}')
                if conf=='LOW':
                    # low confidence refs may not claim exact technical params without explicit user evidence
                    exact=r.get('exact_technical_parameters') or {}
                    if exact:
                        errors.append(f'reference {rid or "<unknown>"}: LOW confidence source claims exact technical parameters')
        # method template references must not be a source of plot facts
        for r in sources if isinstance(sources,list) else []:
            if isinstance(r,dict) and str(r.get('reference_kind','')).upper()=='METHOD_TEMPLATE':
                if r.get('transferred_story_facts') or r.get('transferred_character_identity'):
                    errors.append(f'reference {r.get("reference_id","")}: METHOD_TEMPLATE transferred story/identity content')

    # V2.8.2 physical capability / joint action ownership validation
    physical_states=[]
    for src in [perf,cont]:
        if isinstance(src,dict):
            v=src.get('physical_capability_states') or src.get('physical_capability_ledger') or []
            if isinstance(v,dict): v=list(v.values())
            if isinstance(v,list): physical_states.extend([x for x in v if isinstance(x,dict)])
    for st in physical_states:
        char=str(st.get('character_name') or st.get('character_id') or '<unknown>')
        level=str(st.get('physical_capability_level') or st.get('level') or '').upper()
        if level and level not in PHYSICAL_LEVEL_RANK:
            warnings.append(f'physical capability {char}: unknown level {level}')
        conflicts=st.get('capability_conflicts') or st.get('violating_actions') or []
        if conflicts and not st.get('source_override_reason'):
            errors.append(f'PHYSICAL_STATE_ACTION_CONFLICT {char}: {conflicts}')
        if level in ['MINIMAL','PASSIVE','UNCONSCIOUS_IMMOBILE']:
            if not st.get('allowed_motion_scope') and not st.get('allowed_motion_set'):
                warnings.append(f'physical capability {char}: vulnerable state lacks allowed_motion_scope')
    ownership=[]
    for src in [perf,cont]:
        if isinstance(src,dict):
            v=src.get('joint_action_ownership') or src.get('joint_action_ownership_ledger') or []
            if isinstance(v,dict): v=list(v.values())
            if isinstance(v,list): ownership.extend([x for x in v if isinstance(x,dict)])
    for jo in ownership:
        if not jo.get('action_owner') or not jo.get('passive_receiver'):
            errors.append(f'joint action {jo.get("action_uid","<unknown>")}: missing action_owner/passive_receiver')

    # V2.7 action choreography backend validation
    action_segments=set()
    if isinstance(action,dict):
        for key in ['segments','action_segments']:
            for a in arr(action,key):
                sid=str(a.get('segment_uid') or a.get('segment_id') or '')
                if sid: action_segments.add(sid)
        prepass=str(action.get('prepass_status') or '').upper()
        if action_segments and prepass in ['','NOT_REQUIRED']:
            errors.append('action_vfx_plan: action segments exist but choreography prepass_status is not completed')
        atoms=action.get('combat_action_atoms') or []
        if isinstance(atoms,list):
            required_atom=['combat_action_uid','attacker_id','defender_id','attack_line','defense_response','contact_result','completion_state']
            for a in atoms:
                if not isinstance(a,dict): continue
                uid=str(a.get('combat_action_uid') or '<unknown>')
                for k in required_atom:
                    if a.get(k) in [None,'',[]]: errors.append(f'combat action {uid}: missing {k}')
        maps=action.get('combatant_anchor_maps') or []
        if isinstance(maps,list):
            for m in maps:
                if not isinstance(m,dict): continue
                sid=str(m.get('segment_uid') or m.get('segment_id') or '')
                if sid: action_segments.add(sid)
                combatants=m.get('combatants') or m.get('active_combatants') or []
                if isinstance(combatants,list):
                    for c in combatants:
                        if not isinstance(c,dict): continue
                        cid=str(c.get('combatant_id') or '<unknown>')
                        for k in ['combatant_id','world_anchor_id','relative_sector_to_hero','approach_lane','engagement_status']:
                            if c.get(k) in [None,'',[]]: errors.append(f'combatant {cid}: missing {k}')

        # V2.10 technique identity / exchange causality / impact / gaze validation
        has_combat_atoms=isinstance(atoms,list) and any(isinstance(x,dict) for x in atoms)
        technique_ids=action.get('combat_technique_identities') or []
        if isinstance(technique_ids,dict): technique_ids=list(technique_ids.values())
        if has_combat_atoms and action.get('requires_technique_identity', True) and not technique_ids:
            errors.append('RANDOM_MOVE_SOUP: combat_action_atoms exist but combat_technique_identities missing')
        for ti in technique_ids if isinstance(technique_ids,list) else []:
            if not isinstance(ti,dict): continue
            cid=str(ti.get('character_id') or '<unknown>')
            for k in ['range_profile','primary_tools','signature_technique_motifs','technique_reason']:
                if ti.get(k) in [None,'',[]]: errors.append(f'combat technique identity {cid}: missing {k}')

        chains=action.get('technique_chain_grammars') or []
        if isinstance(chains,dict): chains=list(chains.values())
        if has_combat_atoms and not chains:
            errors.append('RANDOM_MOVE_SOUP: combat_action_atoms exist but technique_chain_grammars missing')
        for ch in chains if isinstance(chains,list) else []:
            if not isinstance(ch,dict): continue
            ex=str(ch.get('exchange_uid') or '<unknown>')
            for k in ['exchange_uid','exchange_goal','setup_action','opponent_response','opening_created','primary_attack','payoff_or_setback','recovery_state','next_opening']:
                if ch.get(k) in [None,'',[]]: errors.append(f'technique chain {ex}: missing {k}')

        oppmaps=action.get('opponent_intelligence_maps') or []
        if isinstance(oppmaps,dict): oppmaps=list(oppmaps.values())
        if has_combat_atoms and action.get('requires_opponent_resistance') and not oppmaps and not action.get('one_sided_combat_reason'):
            errors.append('TRAINING_DUMMY_OPPONENT: opponent resistance required but opponent_intelligence_maps missing')

        impacts=action.get('impact_beat_ledger') or []
        if isinstance(impacts,dict): impacts=list(impacts.values())
        heavy_atoms=[a for a in atoms if isinstance(a,dict) and str(a.get('impact_grade') or '').upper() in ['HEAVY','FINISHER']] if isinstance(atoms,list) else []
        if (action.get('requires_impact_guard') or heavy_atoms) and not impacts:
            errors.append('FLAT_IMPACT: heavy/guarded combat requires impact_beat_ledger')
        for im in impacts if isinstance(impacts,list) else []:
            if not isinstance(im,dict): continue
            iid=str(im.get('impact_uid') or '<unknown>'); grade=str(im.get('impact_grade') or '').upper()
            if grade in ['HEAVY','FINISHER']:
                if im.get('contact_visibility') is not True:
                    errors.append(f'AIR_HIT {iid}: HEAVY/FINISHER contact_visibility must be true')
                if im.get('defender_displacement') in [None,'',[]] or im.get('post_hit_body_state') in [None,'',[]]:
                    errors.append(f'FLAT_IMPACT {iid}: heavy impact missing displacement/post_hit_body_state')
                feedback=[im.get('attacker_recoil_or_recovery'),im.get('environment_response'),im.get('cloth_hair_prop_response'),im.get('audio_response_if_supported')]
                if not any(x not in [None,'',[]] for x in feedback):
                    errors.append(f'FLAT_IMPACT {iid}: heavy impact missing recoil/environment/secondary feedback')

        transitions=action.get('range_transition_states') or []
        if isinstance(transitions,dict): transitions=list(transitions.values())
        for rt in transitions if isinstance(transitions,list) else []:
            if not isinstance(rt,dict): continue
            a0=str(rt.get('range_start') or '').upper(); a1=str(rt.get('range_end') or '').upper()
            if a0 in COMBAT_RANGE_RANK and a1 in COMBAT_RANGE_RANK:
                if abs(COMBAT_RANGE_RANK[a1]-COMBAT_RANGE_RANK[a0])>1 and not rt.get('transition_cause'):
                    errors.append(f'RANGE_TELEPORT {rt.get("exchange_uid","<unknown>")}: {a0}->{a1} without transition_cause')

        gazes=action.get('combat_gaze_states') or []
        if isinstance(gazes,dict): gazes=list(gazes.values())
        if action.get('requires_combat_gaze_guard') and not gazes:
            errors.append('COMBAT_GAZE_STATE_CONFLICT: combat gaze guard required but combat_gaze_states missing')
        for gz in gazes if isinstance(gazes,list) else []:
            if not isinstance(gz,dict): continue
            gid=f'{gz.get("shot_uid","<shot>")}/{gz.get("character_id","<char>")}'
            for k in ['gaze_target_anchor','gaze_phase','gaze_behavior','head_eye_alignment','threat_awareness_state']:
                if gz.get(k) in [None,'',[]]: errors.append(f'combat gaze {gid}: missing {k}')
            if gz.get('gaze_conflict') and not gz.get('gaze_exception_reason'):
                errors.append(f'COMBAT_GAZE_STATE_CONFLICT {gid}: {gz.get("gaze_conflict")}')

        # V2.8.2 background action tracks: visible active battlefield may not be a static crowd wall
        bg_class=str(action.get('background_motion_class') or '').upper()
        bg_tracks=action.get('background_action_tracks') or []
        if isinstance(bg_tracks,dict): bg_tracks=list(bg_tracks.values())
        if bg_class=='ACTIVE_BATTLEFIELD' and not bg_tracks:
            errors.append('BACKGROUND_ACTION_FREEZE: ACTIVE_BATTLEFIELD missing background_action_tracks')
        for tr in bg_tracks if isinstance(bg_tracks,list) else []:
            if not isinstance(tr,dict): continue
            tid=str(tr.get('background_track_id') or '<unknown>')
            for k in ['zone_id','visible_action','world_motion_direction','continuity_phase']:
                if tr.get(k) in [None,'',[]]: errors.append(f'background track {tid}: missing {k}')
            if str(tr.get('motion_state') or '').lower() in ['frozen','static','standstill'] and bg_class=='ACTIVE_BATTLEFIELD' and not tr.get('hold_reason'):
                errors.append(f'BACKGROUND_ACTION_FREEZE track {tid}: static in ACTIVE_BATTLEFIELD')

        # V2.8.2 background track temporal continuity. List order follows shot order per track.
        bgstates=action.get('background_action_track_states') or []
        if isinstance(bgstates,dict): bgstates=list(bgstates.values())
        by_track={}
        for st in bgstates if isinstance(bgstates,list) else []:
            if not isinstance(st,dict): continue
            tid=str(st.get('background_track_id') or '')
            if tid: by_track.setdefault(tid,[]).append(st)
        for tid,items in by_track.items():
            prev=None
            for st in items:
                try: ph=int(st.get('phase_index')) if st.get('phase_index') is not None else None
                except: ph=None; errors.append(f'background track {tid}: invalid phase_index')
                direction=str(st.get('world_motion_direction') or '')
                if prev is not None:
                    try: pph=int(prev.get('phase_index')) if prev.get('phase_index') is not None else None
                    except: pph=None
                    if pph is not None and ph is not None and ph < pph and not st.get('reset_reason'):
                        errors.append(f'BACKGROUND_MOTION_RESET {tid}: phase {ph} < previous {pph}')
                    pd=str(prev.get('world_motion_direction') or '')
                    if pd and direction and pd!=direction and not st.get('direction_change_reason'):
                        errors.append(f'BACKGROUND_MOTION_RESET {tid}: direction {pd} -> {direction} without reason')
                prev=st

        # V2.8.2 no-rewind action handoff. List order must follow shot order within each exchange.
        handoffs=action.get('action_handoff_states') or []
        if isinstance(handoffs,dict): handoffs=list(handoffs.values())
        by_exchange={}
        for h in handoffs if isinstance(handoffs,list) else []:
            if not isinstance(h,dict): continue
            ex=str(h.get('exchange_uid') or '')
            if ex: by_exchange.setdefault(ex,[]).append(h)
        for ex,items in by_exchange.items():
            prev=None
            for h in items:
                try:
                    sp=int(h.get('start_phase_index')) if h.get('start_phase_index') is not None else None
                    ep=int(h.get('end_phase_index')) if h.get('end_phase_index') is not None else None
                except Exception:
                    errors.append(f'action handoff {ex}: invalid phase index'); prev=h; continue
                if sp is not None and ep is not None and ep < sp:
                    errors.append(f'ACTION_TEMPORAL_REWIND {ex}: shot ends before its start phase {sp}->{ep}')
                if prev is not None:
                    try: pep=int(prev.get('end_phase_index')) if prev.get('end_phase_index') is not None else None
                    except: pep=None
                    if pep is not None and sp is not None and sp < pep and not h.get('intentional_replay_reason'):
                        errors.append(f'ACTION_TEMPORAL_REWIND {ex}: next start phase {sp} < previous end {pep}')
                    pd=str(prev.get('end_distance_band') or '').lower(); nd=str(h.get('start_distance_band') or '').lower()
                    if any(t in pd for t in CLOSE_DISTANCE_TOKENS) and any(t in nd for t in FAR_DISTANCE_TOKENS) and not h.get('separation_shown_reason'):
                        errors.append(f'ACTION_DISTANCE_RESET {ex}: {pd} -> {nd} without shown separation')
                prev=h

    # prompt cleanliness, storyboard-first format and independent execution
    for p in arr(prompts,'segments'):
        sid=str(p.get('segment_uid') or p.get('segment_id') or '')
        display_id=str(p.get('display_segment_id') or p.get('segment_id') or '')
        mode=str(p.get('prompt_mode') or default_prompt_mode)
        if mode not in ['storyboard_shotlist','continuous_action_vfx']:
            errors.append(f'{sid}: invalid prompt_mode {mode}')
        if mode=='continuous_action_vfx' and not p.get('user_explicit_override'):
            errors.append(f'{sid}: continuous_action_vfx without explicit user override')
        is_action=bool(p.get('is_action_segment')) or sid in action_segments
        if mode=='storyboard_shotlist':
            if not str(p.get('source_verification_text') or '').strip(): errors.append(f'{sid}: missing source_verification_text')
            if is_action and not p.get('shot_local_combat_anchor_text_by_shot'):
                errors.append(f'{sid}: action segment missing shot_local_combat_anchor_text_by_shot')
            if not p.get('shot_source_map'): errors.append(f'{sid}: missing shot_source_map')
            if not str(p.get('blocking_lock_text') or '').strip(): errors.append(f'{sid}: missing blocking_lock_text')
            draw=p.get('draw_duration_seconds')
            if draw is None:
                errors.append(f'{sid}: prompt_plan missing draw_duration_seconds')
            else:
                try:
                    draw_f=float(draw)
                    if draw_f < MINIMUM_SEGMENT_SECONDS:
                        errors.append(f'SEGMENT_DURATION_BELOW_MINIMUM: {sid} prompt_plan: {draw_f:g}s')
                    if not draw_f.is_integer() or draw_f > target:
                        errors.append(f'{sid}: invalid prompt draw_duration_seconds {draw}')
                    dur_label=str(int(round(draw_f))) if abs(draw_f-round(draw_f))<1e-6 else str(draw_f).rstrip('0').rstrip('.')
                    src_text=str(p.get('source_verification_text') or '')
                    if f'抽卡时长：{dur_label}秒' not in src_text and f'抽卡时长: {dur_label}秒' not in src_text:
                        errors.append(f'{sid}: source_verification_text missing matching 抽卡时长')
                except Exception:
                    errors.append(f'{sid}: invalid prompt draw_duration_seconds')
            core_text=str(p.get('style_prefix_core_full') or p.get('style_prefix_full') or '').strip()
            if not core_text: errors.append(f'{sid}: missing full cinematic prefix core')
            # v21: semantic look quality is reviewed upstream, not by word quotas.
            dcount=p.get('dialogue_participant_count')
            try: dcount=int(dcount) if dcount is not None else None
            except: dcount=None
            if dcount in [2,3] and not p.get('ots_exception_reason'):
                coverage=str(p.get('dialogue_coverage_profile') or '')
                if 'ots' not in coverage.lower() and 'over' not in coverage.lower():
                    warnings.append(f'{sid}: {dcount}-person dialogue has no OTS coverage profile/exception')
        units=p.get('execution_units') or [{'direct_prompt':p.get('direct_prompt','')}]
        if not units: errors.append(f'{sid}: no prompt execution unit')
        for i,u in enumerate(units,1):
            text=str(u.get('direct_prompt','')).strip()
            if not text: errors.append(f'{sid} unit{i}: empty direct_prompt'); continue
            if '抽卡时长：' in text or '抽卡时长:' in text:
                errors.append(f'{sid} unit{i}: 抽卡时长 leaked into Seedance direct_prompt')
            for tok in FORBIDDEN_PROMPT_TOKENS:
                if tok.lower() in text.lower(): errors.append(f'{sid} unit{i}: forbidden internal token {tok}')
            for phrase in RELATIVE_ONLY:
                if phrase in text: warnings.append(f'{sid} unit{i}: relative continuity phrase found; verify absolute state is also present')
            if any(tok in text for tok in ['UE5','MetaHuman','3A游戏过场']) and not cfg.get('allow_external_render_medium_terms'):
                errors.append(f'{sid} unit{i}: external-template render-medium term leaked into direct_prompt')
            # V2.21.1 allows only the exact standalone `时长：N秒` shot
            # header. Ranged timecodes and duration embedded in a shot line
            # remain forbidden.
            if re.search(r'\[?\s*\d+(?:\.\d+)?\s*[-–—~至到]\s*\d+(?:\.\d+)?\s*(?:s|秒)\s*\]?', text, re.I):
                errors.append(f'{sid} unit{i}: per-shot timecode leaked into direct_prompt')
            for line in text.splitlines():
                if re.match(r'^\s*镜头\s*[一二三四五六七八九十0-9]+', line):
                    if re.search(r'\d+(?:\.\d+)?\s*秒', line):
                        errors.append(f'{sid} unit{i}: shot duration leaked into shot line')
            if mode=='storyboard_shotlist':
                if '前缀：' not in text and '前缀:' not in text:
                    errors.append(f'{sid} unit{i}: storyboard prompt missing 前缀')
                prefix_lines=[ln.strip() for ln in text.splitlines() if re.match(r'^\s*前缀[：:]',ln)]
                if prefix_lines:
                    prefix_line=prefix_lines[0]
                    if any(tok in prefix_line for tok in PREFIX_SHORTHAND_TOKENS):
                        errors.append(f'{sid} unit{i}: shorthand/relative style prefix is forbidden')
                expected_core=str(p.get('style_prefix_core_full') or '').strip()
                expected_prefix=str(p.get('style_prefix_full') or p.get('style_prefix') or '').strip()
                if expected_core and expected_core not in text:
                    errors.append(f'{sid} unit{i}: direct_prompt does not contain full style_prefix_core_full')
                if expected_prefix and len(expected_prefix)>=20 and expected_prefix not in text:
                    errors.append(f'{sid} unit{i}: direct_prompt does not contain full stored style prefix')
                if not any(tok in text for tok in BLOCKING_LOCK_TOKENS):
                    errors.append(f'{sid} unit{i}: storyboard prompt missing absolute 站位锁定')
                if is_action and any(re.match(r'^\s*战斗锚点锁定[：:]',ln) for ln in text.splitlines()):
                    errors.append(f'{sid} unit{i}: deprecated global 战斗锚点锁定 block; dynamic anchors must be shot-local')
                # V2.8.2 vulnerable-character prompt guard (structured constraints supplied by Skill14)
                constraints=p.get('physical_capability_constraints') or []
                if isinstance(constraints,dict): constraints=list(constraints.values())
                for pc in constraints if isinstance(constraints,list) else []:
                    if not isinstance(pc,dict): continue
                    nm=str(pc.get('character_name') or '')
                    lv=str(pc.get('level') or pc.get('physical_capability_level') or '').upper()
                    forbidden=pc.get('forbidden_prompt_actions') or (VULNERABLE_DEFAULT_FORBIDDEN if lv in ['MINIMAL','PASSIVE','UNCONSCIOUS_IMMOBILE'] else [])
                    if nm and forbidden:
                        for ln in text.splitlines():
                            if nm in ln and any(tok in ln for tok in forbidden) and not pc.get('source_override_reason'):
                                errors.append(f'PHYSICAL_STATE_ACTION_CONFLICT {sid}: {nm} forbidden action in prompt: {ln.strip()}')
                if is_action:
                    bgmap=p.get('background_action_text_by_shot') or {}
                    if str(p.get('background_motion_class') or '').upper()=='ACTIVE_BATTLEFIELD' and not bgmap:
                        errors.append(f'{sid}: ACTIVE_BATTLEFIELD prompt missing background_action_text_by_shot')
                    if str(p.get('background_motion_class') or '').upper()=='ACTIVE_BATTLEFIELD':
                        has_bg_word=any(tok in text for tok in ['后景','背景','远处战线','旗阵','骑兵','步兵'])
                        has_bg_motion=any(tok in text for tok in BACKGROUND_MOTION_PROMPT_TOKENS)
                        if not (has_bg_word and has_bg_motion):
                            errors.append(f'BACKGROUND_ACTION_FREEZE {sid}: direct_prompt lacks visible continuing background motion')
                    hmap=p.get('action_handoff_text_by_shot') or {}
                    if p.get('requires_action_handoff') and not hmap:
                        errors.append(f'{sid}: action continuity requires action_handoff_text_by_shot')
                    tmap=p.get('combat_technique_text_by_shot') or {}
                    if p.get('requires_technique_identity') and not tmap:
                        errors.append(f'RANDOM_MOVE_SOUP {sid}: prompt missing combat_technique_text_by_shot')
                    imap=p.get('impact_text_by_shot') or {}
                    if p.get('requires_impact_guard') and not imap:
                        errors.append(f'FLAT_IMPACT {sid}: prompt missing impact_text_by_shot')
                    gmap=p.get('combat_gaze_text_by_shot') or {}
                    if p.get('requires_combat_gaze_guard') and not gmap:
                        errors.append(f'COMBAT_GAZE_STATE_CONFLICT {sid}: prompt missing combat_gaze_text_by_shot')
                    if p.get('requires_combat_gaze_guard') and any(tok in text for tok in BAD_COMBAT_GAZE_TOKENS) and not gmap:
                        errors.append(f'COMBAT_GAZE_STATE_CONFLICT {sid}: generic/wrong gaze phrase without anchored gaze text')
                shot_lines=[ln.strip() for ln in text.splitlines() if re.match(r'^\s*镜头\s*[一二三四五六七八九十0-9]+',ln)]
                if not shot_lines:
                    errors.append(f'{sid} unit{i}: storyboard prompt missing numbered shots')
                dcount=p.get('dialogue_participant_count')
                try: dcount=int(dcount) if dcount is not None else None
                except: dcount=None
                if dcount in [2,3] and not p.get('ots_exception_reason'):
                    if not any(tok.lower() in text.lower() for tok in OTS_TOKENS):
                        warnings.append(f'{sid} unit{i}: {dcount}-person dialogue lacks visible OTS/dirty relationship coverage')
                for n,line in enumerate(shot_lines,1):
                    if not any(tok in line for tok in SHOT_SIZE_TOKENS): warnings.append(f'{sid} unit{i} shot{n}: no recognizable shot size token')
                    if not _has_recognizable_movement(line): warnings.append(f'{sid} unit{i} shot{n}: no recognizable static/movement token')
                    if not any(tok in line for tok in PLACEMENT_TOKENS): errors.append(f'{sid} unit{i} shot{n}: vague shot missing camera/framing relationship')
                    # V2.21.1 favors one visual target, one performance intent
                    # and one camera path.  An arbitrary 48-character minimum
                    # forced filler back into otherwise complete compact shots.
                    if len(line) < 24:
                        warnings.append(f'{sid} unit{i} shot{n}: very short shot line; verify event and camera path are still explicit')
                    if is_action and any(ph in line for ph in GENERIC_COMBAT_PHRASES):
                        detail_hits=sum(1 for tok in ACTION_DETAIL_TOKENS if tok in line)
                        if detail_hits < 3:
                            errors.append(f'{sid} unit{i} shot{n}: generic combat phrase replaces move-by-move choreography')
                    if _needs_performance_warning(line):
                        warnings.append(f'{sid} unit{i} shot{n}: character close/reaction shot has no visible performance micro-beat')
                    if is_wide_size(line):
                        has_fg=any(tok.lower() in line.lower() for tok in FOREGROUND_TOKENS)
                        has_exception=any(tok in line for tok in FOREGROUND_EXCEPTION_TOKENS)
                        if not has_fg and not has_exception:
                            errors.append(f'{sid} unit{i} shot{n}: flat wide shot without foreground depth/explicit exception')
                if any(tok.lower() in text.lower() for tok in SLOWMO_TOKENS) and not any(tok in text for tok in RETURN_NORMAL_TOKENS):
                    warnings.append(f'{sid} unit{i}: slow-motion language found without explicit return-to-normal wording')
                if display_id and display_id not in text:
                    warnings.append(f'{sid} unit{i}: display segment id not found in direct_prompt')

    # V2.19.2 may use a root index plus one independently executable file per card.
    final_prompt_file=root/'07_最终Seedance中文导演提示词_整本.md'
    try:
        rendered=final_prompt_file.read_text(encoding='utf-8')
        if '【剧本核对区｜不参与抽卡】' in rendered:
            if '分镜原文映射：' not in rendered:
                errors.append('final prompt deliverable missing 分镜原文映射')
            if '抽卡时长：' not in rendered:
                errors.append('final prompt deliverable missing 抽卡时长')
        else:
            card_files=sorted((root/'episodes').glob('EP*/cards/*.md'))
            if not card_files:
                errors.append('final prompt deliverable missing 剧本核对区 and no per-card prompt files found')
            for card_file in card_files:
                card_text=card_file.read_text(encoding='utf-8')
                if '【剧本核对区｜不参与抽卡】' not in card_text:
                    errors.append(f'{card_file}: missing 剧本核对区')
                if '分镜原文映射：' not in card_text:
                    errors.append(f'{card_file}: missing 分镜原文映射')
                if '抽卡时长：' not in card_text:
                    errors.append(f'{card_file}: missing 抽卡时长')
                if '【Seedance直接执行区' not in card_text:
                    errors.append(f'{card_file}: missing Seedance直接执行区')
    except Exception:
        pass

    # segment-level and episode-level scores
    rubric_by_ep=lambda n: 95 if n is not None and n<=20 else 80
    for s in arr(scores,'segments'):
        n=epnum(s.get('episode_id')); th=rubric_by_ep(n); sc=s.get('score')
        try:
            if float(sc)<th: errors.append(f"segment {s.get('segment_id')}: score {sc} < {th}")
        except: errors.append(f"segment {s.get('segment_id')}: invalid score")
        if s.get('hard_failures'): errors.append(f"segment {s.get('segment_id')}: hard failures present")
    for e in arr(scores,'episodes'):
        n=epnum(e.get('episode_id')); th=rubric_by_ep(n); sc=e.get('score')
        try:
            if float(sc)<th and str(e.get('status','')).upper()=='PASS': errors.append(f'episode {n}: PASS score {sc} < {th}')
        except: errors.append(f'episode {n}: invalid score')
        if e.get('hard_failures') and str(e.get('status','')).upper()=='PASS': errors.append(f'episode {n}: PASS with hard failures')

    if str(cal.get('stage','')).upper() not in ['FINAL_CALIBRATION','SKILL_17_FINAL_CALIBRATION']:
        errors.append('calibration_state does not identify final calibration stage')
    if cal.get('final_skill_number') not in [17,'17']:
        errors.append('final calibration is not Skill 17')

    # V2.19.9 final Skill17 split-dialogue ownership gate. The dedicated
    # deterministic QA must already have audited every later fragment of a
    # source dialogue turn split across shots/cards.
    if cfg.get('split_dialogue_final_audit_required'):
        split_ledger_path=state/'split_dialogue_owner_ledger.json'
        split_qa_path=state/'split_dialogue_owner_qa.json'
        if not split_ledger_path.exists():
            errors.append('SPLIT_DIALOGUE_LEDGER_MISSING')
        if not split_qa_path.exists():
            errors.append('SPLIT_DIALOGUE_FINAL_QA_MISSING')
        else:
            split_qa=load(split_qa_path)
            if split_qa.get('status')!='PASS' or split_qa.get('skill17_gate')!='PASS':
                errors.append('SPLIT_DIALOGUE_FINAL_QA_NOT_PASS')
            if split_qa.get('hard_failures'):
                errors.append('SPLIT_DIALOGUE_FINAL_QA_HAS_HARD_FAILURES')
        if cal.get('split_dialogue_owner_audit')!='PASS':
            errors.append('SPLIT_DIALOGUE_SKILL17_AUDIT_NOT_PASS')

    if cfg.get('long_dialogue_final_audit_required'):
        long_ledger_path=state/'long_dialogue_reaction_cut_ledger.json'
        long_qa_path=state/'long_dialogue_reaction_cut_qa.json'
        if not long_ledger_path.exists():
            errors.append('LONG_DIALOGUE_LEDGER_MISSING')
        if not long_qa_path.exists():
            errors.append('LONG_DIALOGUE_FINAL_QA_MISSING')
        else:
            long_qa=load(long_qa_path)
            if long_qa.get('status')!='PASS' or long_qa.get('skill17_gate')!='PASS':
                errors.append('LONG_DIALOGUE_FINAL_QA_NOT_PASS')
            if long_qa.get('hard_failures'):
                errors.append('LONG_DIALOGUE_FINAL_QA_HAS_HARD_FAILURES')
        if cal.get('long_dialogue_reaction_cut_audit')!='PASS':
            errors.append('LONG_DIALOGUE_SKILL17_AUDIT_NOT_PASS')

    # Control density is independent from runtime and shot-format arithmetic.
    # It is enabled by default for the compact live-action dialogue profile;
    # action/VFX cards may relax it only through a validated explicit exception.
    from prompt_control_budget_gate import evaluate_project as evaluate_prompt_control_budget
    budget_result=evaluate_prompt_control_budget(root)
    if budget_result.get('status')=='FAIL':
        for issue in budget_result.get('issues',[]):
            detail=f"{issue.get('segment_id','?')} unit{issue.get('unit_index','?')}"
            metric=issue.get('metric')
            if metric:
                detail+=f" {metric}={issue.get('actual')}>{issue.get('limit')}"
            errors.append(f"{issue.get('code','PROMPT_CONTROL_BUDGET_FAIL')}: {detail}")

    # Machine-readable canonical state and edit seams are one gate.  Legacy
    # projects without the contract are skipped; projects initialized with the
    # current defaults must provide both ledgers and absolute prompt anchors.
    from continuity_edit_gate import evaluate_project as evaluate_continuity_edit
    continuity_edit=evaluate_continuity_edit(root)
    if continuity_edit.get('status')=='FAIL':
        for issue in continuity_edit.get('issues',[]):
            where=(
                issue.get('record_id') or issue.get('boundary_id')
                or issue.get('segment_id') or '?'
            )
            errors.append(f"{issue.get('code','CONTINUITY_EDIT_GATE_FAIL')}: {where}")

    # Do not translate, adapt, or suppress failures from the current direct
    # semantics, 4:1, release, and natural-runtime contracts.
    errors.extend(run_v221_contract_gates(root, state, cfg, strict_v221))

    for w in warnings: print('WARNING:',w)
    for e in errors: print('ERROR:',e)
    if errors: print(f'FAIL: {len(errors)} error(s), {len(warnings)} warning(s)'); return 1
    print(f'PASS: V2 structural QA ({len(warnings)} warning(s))'); return 0
if __name__=='__main__': raise SystemExit(main())
