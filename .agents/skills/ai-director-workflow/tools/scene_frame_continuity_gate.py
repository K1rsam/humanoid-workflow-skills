#!/usr/bin/env python3
"""Deterministic scene-frame, transition-state and prompt-anchor checks.

The original gate only compared two coordinate snapshots.  The helpers in this
module deliberately stay schema-light so project generators can call them
before they have adopted a single storage layout.
"""
import hashlib, json, math, re, sys
from pathlib import Path

P0 = []

RAW_PATTERNS = [r'\bworld_[xz]\b', r'\bscreen_[xy]\b', r'\bscene_frame_uid\b', r'\banchor_uid\b', r'\bx\s*=\s*0?\.\d+', r'\by\s*=\s*0?\.\d+', r'\bx\d{1,3}\s*/\s*y\d{1,3}']


def dist(a, b):
    return math.hypot(a[0]-b[0], a[1]-b[1])


def getpos(rec):
    try:
        return (float(rec['world_x']), float(rec['world_z']))
    except (KeyError, TypeError, ValueError):
        value = rec.get('world_position') or rec.get('position_world')
        if isinstance(value, dict):
            try:
                return (float(value['x']), float(value.get('z', value.get('y'))))
            except (KeyError, TypeError, ValueError):
                return None
        return None


CHARACTER_STATE_FIELDS = (
    'world_x', 'world_z', 'world_position', 'position_world', 'position',
    'seat_id', 'seat', 'zone_id', 'zone', 'landmark_anchor', 'pose',
    'facing', 'orientation', 'gaze', 'contact', 'contacts', 'prop_hand',
    'prop_hands', 'hand_prop', 'held_prop', 'action_phase',
    'physical_presence',
)

PROP_STATE_FIELDS = ('holder', 'owner', 'hand', 'status', 'placement', 'location')
STATE_META_KEYS = {
    'scene_id', 'scene_uid', 'production_scene_id', 'source_scene_id',
    'scene_frame_uid', 'frame_axes', 'fixed_anchors', 'characters', 'props',
    'allowed_position_changes', 'allowed_state_changes',
}


def _state_scene_id(state):
    return str(
        state.get('production_scene_id') or state.get('scene_uid')
        or state.get('scene_id') or state.get('source_scene_id') or ''
    )


def _fixed_anchor_map(state):
    raw = (state or {}).get('fixed_anchors', [])
    if isinstance(raw, dict):
        return {
            str(uid): ({'anchor_uid': uid, **value} if isinstance(value, dict) else {'anchor_uid': uid, 'value': value})
            for uid, value in raw.items()
        }
    if isinstance(raw, list):
        return {
            str(item.get('anchor_uid') or item.get('id')): item
            for item in raw if isinstance(item, dict) and (item.get('anchor_uid') or item.get('id'))
        }
    return {}


def _character_map(state):
    state = state or {}
    raw = state.get('characters')
    result = {}
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            uid = item.get('character_uid') or item.get('character_id') or item.get('name')
            if uid is not None:
                result[str(uid)] = item
    elif isinstance(raw, dict):
        for uid, value in raw.items():
            if isinstance(value, dict):
                result[str(uid)] = {'character_uid': uid, **value}
    # Common project snapshots store people directly by name beside __props__.
    for uid, value in state.items():
        if uid in STATE_META_KEYS or str(uid).startswith('__') or not isinstance(value, dict):
            continue
        if any(field in value for field in CHARACTER_STATE_FIELDS):
            result.setdefault(str(uid), {'character_uid': uid, **value})
    return result


def _prop_map(state):
    state = state or {}
    raw = state.get('props')
    if raw is None:
        raw = state.get('__props__', {})
    if isinstance(raw, dict) and 'items' in raw:
        raw = raw.get('items')
    result = {}
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            uid = item.get('prop_uid') or item.get('item_uid') or item.get('name')
            if uid is not None:
                result[str(uid)] = item
    elif isinstance(raw, dict):
        for uid, value in raw.items():
            if isinstance(value, dict):
                result[str(uid)] = {'prop_uid': uid, **value}
    return result


def _allowed_change(cur, character_uid, field):
    allowed = cur.get('allowed_state_changes', []) or []
    tokens = {str(x) for x in allowed if not isinstance(x, dict)}
    for item in allowed:
        if not isinstance(item, dict):
            continue
        uid = item.get('character_uid') or item.get('entity_uid')
        fld = item.get('field') or item.get('state_field')
        if str(uid) == str(character_uid) and str(fld) == str(field):
            return True
    return (
        str(character_uid) in tokens
        or f'{character_uid}.{field}' in tokens
        or f'{character_uid}:{field}' in tokens
    )


def compare_states(prev, cur, tol=0.03, boundary_strict=False):
    errors=[]
    prev_scene, cur_scene = _state_scene_id(prev), _state_scene_id(cur)
    same_scene = (prev_scene == cur_scene) if (prev_scene or cur_scene) else True
    if same_scene:
        if prev.get('scene_frame_uid') and cur.get('scene_frame_uid') and prev.get('scene_frame_uid') != cur.get('scene_frame_uid'):
            errors.append('SCENE_FRAME_REINITIALIZED')
        if prev.get('frame_axes') and cur.get('frame_axes') and prev.get('frame_axes') != cur.get('frame_axes'):
            errors.append('SCENE_FRAME_AXIS_FLIP')

    pa, ca = _fixed_anchor_map(prev), _fixed_anchor_map(cur)
    missing_fixed=[aid for aid,p in pa.items() if aid not in ca and not p.get('movable_by_script',False)]
    unexpected_fixed=[aid for aid in ca if aid not in pa]
    anchors_declared = 'fixed_anchors' in prev or 'fixed_anchors' in cur
    if same_scene and anchors_declared and (missing_fixed or unexpected_fixed or (not pa and not ca)):
        errors.append('FIXED_ANCHOR_MISSING')
    for aid,p in pa.items() if same_scene else []:
        if aid in ca and not p.get('movable_by_script',False):
            c=ca[aid]
            ppos, cpos = getpos(p), getpos(c)
            position_drift = ppos is not None and cpos is not None and dist(ppos, cpos) > tol
            if position_drift or p.get('orientation') != c.get('orientation'):
                errors.append('FIXED_ANCHOR_DRIFT')
                break

    pc, cc = _character_map(prev), _character_map(cur)
    if same_scene and boundary_strict and set(pc) != set(cc):
        errors.append('CHARACTER_PRESENCE_MISMATCH')
    common=[k for k in pc if k in cc]
    if common and same_scene:
        if any(
            pc[k].get('scene_frame_uid') and cc[k].get('scene_frame_uid')
            and pc[k].get('scene_frame_uid') != cc[k].get('scene_frame_uid')
            for k in common
        ):
            errors.append('CHARACTER_WORLD_FRAME_RESET')

        allowed_positions = set() if boundary_strict else set(cur.get('allowed_position_changes',[]))
        locked=[k for k in common if k not in allowed_positions]
        positioned_locked=[k for k in locked if getpos(pc[k]) is not None and getpos(cc[k]) is not None]
        if positioned_locked:
            vecs=[]
            for k in positioned_locked:
                p=getpos(pc[k]); c=getpos(cc[k]); vecs.append((c[0]-p[0],c[1]-p[1]))
            mean=(sum(v[0] for v in vecs)/len(vecs),sum(v[1] for v in vecs)/len(vecs))
            if math.hypot(*mean)>tol and all(math.hypot(v[0]-mean[0],v[1]-mean[1])<tol for v in vecs):
                errors.append('CROSS_CARD_GLOBAL_TRANSLATION')

            # detect coherent rotation around centroid for locked characters
            if len(positioned_locked)>=3:
                pp=[getpos(pc[k]) for k in positioned_locked]; cp=[getpos(cc[k]) for k in positioned_locked]
                pcen=(sum(x for x,z in pp)/len(pp),sum(z for x,z in pp)/len(pp))
                ccen=(sum(x for x,z in cp)/len(cp),sum(z for x,z in cp)/len(cp))
                angles=[]
                stable_r=True
                for p,c in zip(pp,cp):
                    vp=(p[0]-pcen[0],p[1]-pcen[1]); vc=(c[0]-ccen[0],c[1]-ccen[1])
                    rp=math.hypot(*vp); rc=math.hypot(*vc)
                    if rp<0.02 or abs(rp-rc)>0.05: stable_r=False; break
                    ap=math.atan2(vp[1],vp[0]); ac=math.atan2(vc[1],vc[0]);
                    d=(ac-ap+math.pi)%(2*math.pi)-math.pi; angles.append(d)
                if stable_r and angles:
                    m=sum(angles)/len(angles)
                    if abs(m)>math.radians(12) and all(abs(a-m)<math.radians(6) for a in angles):
                        errors.append('CROSS_CARD_GLOBAL_ROTATION')

        # A card terminal and the next card start must match every material
        # state field, not only X/Z.  Non-boundary calls may declare the local
        # changes that are intentionally performed inside the transition.
        for k in common:
            for field in CHARACTER_STATE_FIELDS:
                if field not in pc[k] and field not in cc[k]:
                    continue
                if pc[k].get(field) == cc[k].get(field):
                    continue
                if field in {'world_x', 'world_z'} and k in allowed_positions:
                    continue
                if boundary_strict or not _allowed_change(cur, k, field):
                    errors.append(f'CHARACTER_STATE_MISMATCH:{k}:{field}')

    if same_scene and boundary_strict:
        pp, cp = _prop_map(prev), _prop_map(cur)
        if set(pp) != set(cp):
            errors.append('PROP_CONSERVATION_BREAK')
        for uid in set(pp) & set(cp):
            if any(pp[uid].get(field) != cp[uid].get(field) for field in PROP_STATE_FIELDS):
                errors.append('PROP_CONSERVATION_BREAK')
                break

    return sorted(set(errors))


def _canonical_for_fingerprint(value):
    """Remove audit metadata while retaining all material scene state."""
    ignored = {
        'allowed_position_changes', 'allowed_state_changes', 'notes',
        'audit_note', 'source_ref', 'source_atom_uid', 'updated_at',
    }
    if isinstance(value, dict):
        return {
            k: _canonical_for_fingerprint(v)
            for k, v in sorted(value.items()) if k not in ignored
        }
    if isinstance(value, list):
        return [_canonical_for_fingerprint(v) for v in value]
    return value


def state_fingerprint(state):
    state = state or {}
    characters = _character_map(state)
    props = _prop_map(state)
    anchors = _fixed_anchor_map(state)
    character_top_keys = {
        key for key, value in state.items()
        if key not in STATE_META_KEYS and not str(key).startswith('__')
        and isinstance(value, dict) and any(field in value for field in CHARACTER_STATE_FIELDS)
    }
    normalized = {
        key: value for key, value in state.items()
        if key not in {'characters', 'props', '__props__', 'fixed_anchors'}
        and key not in character_top_keys
    }
    if anchors or 'fixed_anchors' in state:
        normalized['fixed_anchors'] = anchors
    if characters or 'characters' in state or character_top_keys:
        normalized['characters'] = {
            uid: {k: v for k, v in value.items() if k not in {'character_uid', 'character_id', 'name'}}
            for uid, value in sorted(characters.items())
        }
    if props or 'props' in state or '__props__' in state:
        normalized['props'] = {
            uid: {k: v for k, v in value.items() if k not in {'prop_uid', 'item_uid', 'name'}}
            for uid, value in sorted(props.items())
        }
    return json.dumps(
        _canonical_for_fingerprint(normalized), ensure_ascii=False,
        sort_keys=True, separators=(',', ':'),
    )


def canonical_state_hash(state):
    return hashlib.sha256(state_fingerprint(state).encode('utf-8')).hexdigest()


def _find_character(state, uid):
    return _character_map(state).get(str(uid))


def _change_has_source(change):
    return any(
        change.get(key) not in (None, '', [], {})
        for key in ('source_delta', 'source_atom_uid', 'source_event_uid', 'source_shot_uid', 'reason')
    )


def validate_state_transition(start, terminal, state_changes=None):
    """Check that declared in-card changes are materialized in terminal state.

    A frequent generator bug was assigning ``terminal_state = start_state``
    after writing visible movement into the prompt.  A non-empty machine
    ``state_changes`` list makes that failure deterministic instead of visual
    guesswork.
    """
    errors = []
    changes = state_changes or []
    if changes and state_fingerprint(start) == state_fingerprint(terminal):
        errors.append('TERMINAL_STATE_COPIED_FROM_START')

    for index, change in enumerate(changes, 1):
        if not isinstance(change, dict):
            errors.append(f'INVALID_STATE_CHANGE:{index}')
            continue
        is_prop_change = (
            change.get('prop_uid') is not None
            or str(change.get('entity_type', '')).upper() in {'PROP', 'ITEM'}
        )
        if is_prop_change:
            # Validated as a conservation/source delta below.
            continue
        uid = change.get('character_uid') or change.get('entity_uid')
        field = change.get('field') or change.get('state_field')
        expected = change.get('to', change.get('after', change.get('terminal_value')))
        if uid is None or not field:
            errors.append(f'INVALID_STATE_CHANGE:{index}')
            continue
        char = _find_character(terminal, uid)
        if char is None:
            errors.append(f'TERMINAL_STATE_ENTITY_MISSING:{uid}')
            continue
        if 'to' in change or 'after' in change or 'terminal_value' in change:
            if char.get(field) != expected:
                errors.append(f'TERMINAL_STATE_CHANGE_NOT_APPLIED:{uid}:{field}')

    start_props, terminal_props = _prop_map(start), _prop_map(terminal)
    prop_changes = [
        change for change in changes if isinstance(change, dict)
        and (change.get('prop_uid') is not None or str(change.get('entity_type', '')).upper() in {'PROP', 'ITEM'})
    ]
    if set(start_props) != set(terminal_props):
        if not prop_changes or not all(_change_has_source(change) for change in prop_changes):
            errors.append('PROP_CONSERVATION_BREAK')
    for prop_uid in set(start_props) & set(terminal_props):
        changed_fields = {
            field for field in PROP_STATE_FIELDS
            if start_props[prop_uid].get(field) != terminal_props[prop_uid].get(field)
        }
        if not changed_fields:
            continue
        matching = [
            change for change in prop_changes
            if str(change.get('prop_uid') or change.get('entity_uid')) == str(prop_uid)
            and str(change.get('field') or change.get('state_field')) in changed_fields
        ]
        if not matching or not all(_change_has_source(change) for change in matching):
            errors.append('PROP_CONSERVATION_BREAK')
    return sorted(set(errors))


def _action_events(record):
    for key in ('action_events', 'visible_actions', 'formal_actions', 'shot_events'):
        value = record.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            return list(value.values())
    return []


def _event_requires_delta(event):
    if isinstance(event, dict):
        if event.get('state_delta_required') or event.get('visible_movement') or event.get('prop_transfer'):
            return True
        text = ' '.join(str(event.get(key, '')) for key in ('type', 'event_type', 'action', 'description'))
    else:
        text = str(event)
    return bool(re.search(
        r'(MOVE|ENTER|EXIT|SIT|STAND|KNEEL|TRANSFER|HANDOFF|PICK|DROP|GRAB|RELEASE|走|进入|离开|坐下|站起|跪下|递|交给|接过|拿起|放下|抓住|松开)',
        text, re.I,
    ))


def _label_block(prefix, label):
    marker_re = re.compile(
        rf'{re.escape(label)}\s*[：:]\s*(.*?)(?=\n\s*(?:固定场景锚点|站位锁定|开镜状态锚点|时长|镜头\s*[一二三四五六七八九十0-9]+)\s*[：:]|\Z)',
        re.S,
    )
    match = marker_re.search(prefix)
    return match.group(1).strip() if match else ''


def fixed_anchor_purity_errors(block, character_names=None):
    """Fixed anchor text may own set geometry, never character state/action."""
    errors = []
    names = {str(x).strip() for x in (character_names or []) if str(x).strip()}
    names.update(
        match.group('name') for match in re.finditer(
            r'(?P<name>[\w\u4e00-\u9fff·-]{1,24})@\[(?P=name)CH\]', block
        )
    )
    if any(name in block for name in names):
        errors.append('FIXED_ANCHOR_CONTAINS_CHARACTER_STATE')
    if re.search(r'(人物|角色|男人|女人|男主|女主|众人|他|她)(?:已经|仍|正|在|位于|站|坐|跪|倚|抓|握|看|面向)', block):
        errors.append('FIXED_ANCHOR_CONTAINS_CHARACTER_STATE')
    # Keep this intentionally narrow: "车辆不移动、不旋转" is valid fixed
    # geometry, while a person walking/sitting/grabbing belongs to state.
    if re.search(r'(?<!不)(?:走向|走到|进入|离开|坐下|站起|跪下|转身|抬手|递出|抓住|握住|抱住|退到|移到|靠近)', block):
        errors.append('FIXED_ANCHOR_CONTAINS_DYNAMIC_ACTION')
    return sorted(set(errors))


def validate_prompt(text, require_fixed=True, require_start=False, character_names=None):
    errors=[]
    direct=text.split('【Seedance直接执行区',1)[-1] if '【Seedance直接执行区' in text else text
    idx1=direct.find('镜头1')
    prefix=direct[:idx1] if idx1>=0 else direct
    if '站位锁定：' not in prefix:
        errors.append('CHARACTER_ANCHOR_NOT_COMPILED')
    if require_fixed and '固定场景锚点：' not in prefix:
        errors.append('FIXED_SCENE_ANCHOR_NOT_COMPILED')
    if require_start and '开镜状态锚点：' not in prefix:
        errors.append('START_STATE_ANCHOR_MISSING')
    if require_fixed and re.search(r'固定场景锚点：\s*(同上|同上一卡|保持不变|延续)', prefix):
        errors += ['NONABSOLUTE_FIXED_ANCHOR','SCENE_FRAME_REFERENCE_ONLY']
    if require_fixed:
        fixed_block = _label_block(prefix, '固定场景锚点')
        if fixed_block:
            errors += fixed_anchor_purity_errors(fixed_block, character_names)
    if any(re.search(p,direct,re.I) for p in RAW_PATTERNS):
        errors.append('RAW_COORDINATE_LEAK')
    # relational-only heuristic: fixed block absent or position block has only person-person language and no common world nouns
    if '站位锁定：' in prefix:
        block=prefix.split('站位锁定：',1)[1]
        if '开镜状态锚点：' in block: block=block.split('开镜状态锚点：',1)[0]
        if '镜头1' in block: block=block.split('镜头1',1)[0]
        world_terms=('车','门','桌','床','仓库','入口','道路','街道','祭台','法阵','山门','悬崖','空地','房间','院','走廊','墙','窗','客厅','书房','餐厅','现场','会场','会议','包厢','讲台','屏幕','沙发','茶几','厨房','餐馆','广场','别墅')
        if require_fixed and not any(t in block for t in world_terms):
            errors.append('RELATIONAL_ONLY_ANCHOR')
    return sorted(set(errors))


def _records_from_ledger(data):
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if not isinstance(data, dict):
        return []
    for key in ('continuity_records', 'records', 'cards', 'segments'):
        value = data.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]
    return []


def _first_dict(record, names):
    for name in names:
        value = record.get(name)
        if isinstance(value, dict):
            return value
    return None


def evaluate_ledger(data, require_records=False):
    records = _records_from_ledger(data)
    issues = []
    if require_records and not records:
        issues.append({'code': 'CONTINUITY_MACHINE_STATE_MISSING'})
    normalized = []
    for index, record in enumerate(records):
        rid = str(record.get('segment_uid') or record.get('segment_id') or record.get('card_id') or index + 1)
        start = _first_dict(record, ('start_state', 'canonical_start_state', 'continuity_in'))
        terminal = _first_dict(record, ('terminal_state', 'end_state', 'canonical_terminal_state', 'continuity_out'))
        changes = (
            record.get('state_changes') or record.get('performed_state_changes')
            or record.get('expected_state_changes') or record.get('visible_state_changes') or []
        )
        if require_records and (start is None or terminal is None):
            issues.append({'code': 'CONTINUITY_CARD_STATE_MISSING', 'record_id': rid})
            continue
        if start is None or terminal is None:
            continue
        events = _action_events(record)
        if any(_event_requires_delta(event) for event in events) and not changes:
            issues.append({'code': 'ACTION_DELTA_MISSING', 'record_id': rid})
        if require_records:
            source = str(record.get('terminal_state_source') or '').upper()
            if source != 'FORMAL_SHOT_REPLAY':
                issues.append({'code': 'TERMINAL_STATE_SOURCE_INVALID', 'record_id': rid})
            formal_hash = str(record.get('formal_terminal_hash') or '').lower().removeprefix('sha256:')
            if not formal_hash:
                issues.append({'code': 'TERMINAL_REDUCER_EVIDENCE_MISSING', 'record_id': rid})
            elif formal_hash != canonical_state_hash(terminal):
                issues.append({'code': 'FORMAL_TERMINAL_HASH_MISMATCH', 'record_id': rid})
        if str(record.get('terminal_state_source', '')).upper() in {'COPIED_START', 'START_COPY', 'UNCHANGED_TEMPLATE'} and changes:
            issues.append({'code': 'TERMINAL_STATE_COPIED_FROM_START', 'record_id': rid})
        for code in validate_state_transition(start, terminal, changes):
            issues.append({'code': code, 'record_id': rid})
        normalized.append((rid, start, terminal))

    for (prev_id, _prev_start, prev_terminal), (cur_id, cur_start, _cur_terminal) in zip(normalized, normalized[1:]):
        if prev_terminal.get('scene_id') != cur_start.get('scene_id'):
            continue
        for code in compare_states(prev_terminal, cur_start, boundary_strict=True):
            issues.append({
                'code': code, 'from_record_id': prev_id, 'to_record_id': cur_id,
            })
    return {
        'status': 'PASS' if not issues else 'FAIL',
        'record_count': len(records),
        'issues': issues,
    }


def main():
    if len(sys.argv)<2:
        print('usage: scene_frame_continuity_gate.py state prev.json cur.json | prompt file.txt [--start] | ledger ledger.json [--required]')
        return 2
    mode=sys.argv[1]
    if mode=='state':
        prev=json.load(open(sys.argv[2],encoding='utf-8')); cur=json.load(open(sys.argv[3],encoding='utf-8'))
        errs=compare_states(prev,cur)
    elif mode=='prompt':
        text=Path(sys.argv[2]).read_text(encoding='utf-8')
        errs=validate_prompt(text,require_fixed=True,require_start='--start' in sys.argv)
    elif mode=='ledger':
        data=json.load(open(sys.argv[2],encoding='utf-8'))
        result=evaluate_ledger(data,require_records='--required' in sys.argv)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 1 if result['status']!='PASS' else 0
    else:
        return 2
    print(json.dumps({'pass':not errs,'errors':errs},ensure_ascii=False,indent=2))
    return 1 if errs else 0

if __name__=='__main__': sys.exit(main())
