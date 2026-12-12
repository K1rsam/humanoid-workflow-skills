#!/usr/bin/env python3
from pathlib import Path
import argparse, json, math, os, re, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from model_container_capability_resolver import resolve as resolve_model_container
from shot_timing import MINIMUM_SEGMENT_SECONDS

VALID_MODELS = ('Seedance 2.0', 'Seedance 2.5')
VALID_SEGMENTS = (15, 30)
VALID_CONTAINER_SOURCES = ('USER_EXPLICIT', 'MODEL_DEFAULT', 'PROJECT_DEFAULT', 'LEGACY_INHERITED')
ASPECT_RE = re.compile(r'^\d+:\d+$')


def emit_error(code, message, *, missing=None, invalid=None):
    payload = {"status":"ERROR","code":code,"message":message}
    if missing: payload["missing"] = missing
    if invalid: payload["invalid"] = invalid
    print(json.dumps(payload, ensure_ascii=False))
    return 2


def load_platform_config(path):
    if not path:
        return {}
    p=Path(path)
    if not p.exists():
        raise FileNotFoundError(str(p))
    data=json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('platform config must be a JSON object')
    return data


def first(*values):
    for v in values:
        if v is not None and str(v).strip() != '':
            return v
    return None


def clean_number(value):
    if value is None:
        return None
    value=float(value)
    return int(value) if value.is_integer() else value


def prepare_source(src: Path, title: str, out: Path) -> int:
    """Open the director project for source-only stages before production settings are known."""
    config_path = out / 'state' / 'project_config.json'
    config_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = {'project_title': title, 'source_file': str(src.resolve()), 'locked': False}
    try:
        with config_path.open('x', encoding='utf-8') as handle:
            json.dump(cfg, handle, ensure_ascii=False, indent=2)
    except FileExistsError:
        try:
            cfg = load_platform_config(config_path)
        except (OSError, ValueError) as exc:
            return emit_error('INVALID_EXISTING_PROJECT_CONFIG', str(exc))
        existing_source = cfg.get('source_file')
        if (
            not isinstance(existing_source, str)
            or not existing_source
            or Path(existing_source).resolve() != src.resolve()
        ):
            return emit_error('PROJECT_SOURCE_CONFLICT', 'existing director project points to a different script')
    print(json.dumps({'status': 'SOURCE_READY', 'project_dir': str(out), 'resolved_config': cfg}, ensure_ascii=False))
    return 0


def main():
    ap=argparse.ArgumentParser(description='Non-interactive platform project initializer')
    ap.add_argument('script')
    ap.add_argument('--segment-seconds', type=int, choices=VALID_SEGMENTS,
                    help='legacy alias for an explicitly requested container ceiling')
    ap.add_argument('--requested-container-seconds', type=float)
    ap.add_argument('--container-source', choices=VALID_CONTAINER_SOURCES)
    ap.add_argument('--previous-model', choices=VALID_MODELS)
    ap.add_argument('--aspect-ratio')
    ap.add_argument('--model', choices=VALID_MODELS)
    ap.add_argument('--project-title')
    ap.add_argument('--layout-images', action='store_true', help='Explicitly enable layout images for this project')
    ap.add_argument('--platform-config', help='JSON object containing model/container/aspect/project fields')
    ap.add_argument('--prepare-source', action='store_true', help='Prepare source-only stages without locking model or aspect ratio')
    args=ap.parse_args()

    src=Path(args.script)
    if not src.exists() or (args.prepare_source and not src.is_file()):
        return emit_error('SCRIPT_NOT_FOUND', f'script not found: {src}')

    try:
        pcfg=load_platform_config(args.platform_config)
    except Exception as e:
        return emit_error('INVALID_PLATFORM_CONFIG', str(e))

    title_raw=first(args.project_title, pcfg.get('project_title'))
    title = title_raw or re.sub(r'[^\w\-\u4e00-\u9fff]+','_',src.stem).strip('_') or 'project'
    out=Path('output')/title
    if args.prepare_source:
        return prepare_source(src, title, out)

    requested_raw=first(
        args.requested_container_seconds,
        args.segment_seconds,
        pcfg.get('requested_container_seconds'),
        pcfg.get('segment_seconds'),
        os.getenv('AI_DIRECTOR_REQUESTED_CONTAINER_SECONDS'),
        os.getenv('AI_DIRECTOR_SEGMENT_SECONDS'),
    )
    aspect=first(args.aspect_ratio, pcfg.get('aspect_ratio'), os.getenv('AI_DIRECTOR_ASPECT_RATIO'))
    model=first(args.model, pcfg.get('model'), os.getenv('AI_DIRECTOR_MODEL'), 'Seedance 2.0')
    previous_model=first(args.previous_model, pcfg.get('previous_model'), os.getenv('AI_DIRECTOR_PREVIOUS_MODEL'))
    source=first(args.container_source, pcfg.get('container_source'), os.getenv('AI_DIRECTOR_CONTAINER_SOURCE'))
    if source is None:
        explicit_cli_container = args.requested_container_seconds is not None or args.segment_seconds is not None
        source = 'USER_EXPLICIT' if explicit_cli_container else 'MODEL_DEFAULT'
    if aspect is None:
        return emit_error(
            'MISSING_PLATFORM_PARAMETER',
            'host platform must inject aspect ratio before workflow execution',
            missing=['aspect_ratio'],
        )

    invalid={}
    requested=None
    if requested_raw is not None:
        try:
            requested=float(requested_raw)
            if not math.isfinite(requested):
                raise ValueError('nonfinite container')
        except (ValueError, TypeError):
            invalid['requested_container_seconds']=str(requested_raw)
    if model not in VALID_MODELS: invalid['model']=model
    if source not in VALID_CONTAINER_SOURCES: invalid['container_source']=source
    if previous_model is not None and previous_model not in VALID_MODELS: invalid['previous_model']=previous_model
    if not ASPECT_RE.match(str(aspect)): invalid['aspect_ratio']=aspect
    if invalid:
        return emit_error('INVALID_PLATFORM_PARAMETER', 'one or more host parameters are invalid', invalid=invalid)

    resolved=resolve_model_container(model, requested, source, previous_model)
    if resolved.get('status') != 'PASS':
        return emit_error(
            resolved.get('error', 'MODEL_CONTAINER_CAPABILITY_CONFLICT'),
            'model/container capability resolution failed',
            invalid={k:v for k,v in resolved.items() if k != 'status'},
        )

    effective=clean_number(resolved['director_container_ceiling_seconds'])
    model_cap=clean_number(resolved['model_max_card_seconds'])
    if effective < MINIMUM_SEGMENT_SECONDS:
        return emit_error(
            'CONTAINER_BELOW_MINIMUM_SEGMENT_DURATION',
            f'有效上限 {effective} 秒无法容纳至少 {MINIMUM_SEGMENT_SECONDS} 秒的整数片段',
        )

    (out/'state'/'checkpoints').mkdir(parents=True,exist_ok=True)
    (out/'episodes').mkdir(exist_ok=True)

    cfg={
        # Keep the original layout engine contract distinct from the suite release.
        "workflow_version":"2.27.0",
        "humanoid_release":"2.6.0",
        "director_version":"2.39.0",
        "handoff_version":12,
        "strict_mode":"V2.27.0",
        "dialogue_cps":6.0,
        "dialogue_cps_range":[5.2,6.4],
        "dialogue_cps_measured_max":7.0,
        "dialogue_cps_measured_floor_avg":4.6,
        "dialogue_cps_locked":False,
        "dialogue_cps_policy":"RANGE_WITH_PER_TURN_EVIDENCE",
        "segmentation_policy":"SOURCE_SCENE_AND_NARRATIVE_UNIT",
        "preserve_source_scene_boundaries":True,
        "cross_scene_merge_required":False,
        "source_body_budget":{"characters":[450,550],"seconds":[52,68],"target_seconds":60},
        "layout_workflow":"MD_FIRST_DEMAND_BASED" if args.layout_images else "TEXT_ANCHOR",
        "layout_reference_suffix":"CH",
        "layout_image_required_per_segment":False,
        "layout_change_forces_segment":False,
        "project_title":title,
        "source_file":str(src.resolve()),
        "model":model,
        "requested_container_seconds":clean_number(requested),
        "container_source":resolved['container_source'],
        "previous_model":previous_model,
        "model_max_card_seconds":model_cap,
        "minimum_segment_seconds":MINIMUM_SEGMENT_SECONDS,
        "director_container_ceiling_seconds":effective,
        "effective_card_cap":effective,
        "segment_seconds":effective,
        "aspect_ratio":str(aspect),
        "interaction_mode":"platform_embedded_noninteractive",
        "parameter_source":"host_platform",
        "platform_profile_version":"2026-08-28-v2.17.0",
        "knowledge_version":"2026-10-15-v2.23.0-character-state-emotion-execution",
        "default_prompt_mode":"storyboard_shotlist",
        "prompt_control_profile":"COMPACT_LIVE_ACTION_DIALOGUE",
        "prompt_control_budget":{"enabled":True,"profile":"COMPACT_LIVE_ACTION_DIALOGUE"},
        "prompt_budget_required":True,
        "machine_continuity_gates_required":True,
        "humanoid_shot_binding_required":True,
        "runtime_feasibility_required":True,
        "cinematic_decision_contract_required":True,
        "character_performance_execution_required":True,
        "scene_image_anchor_evidence_required":False,
        "timestamp_view_required":False,
        "generated_media_review_required":False,
        "reference_frame_mode":"DISABLED",
        "asset_binding_profile":"INLINE_COMPILED_HANDLE",
        "model_native_execution_cap_seconds":model_cap,
        "auto_split_execution_units":False,
        "locked":True,
    }
    (out/'state'/'project_config.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'00_run_config.md').write_text('# Run Config\n\n'+''.join(f'- {k}: `{v}`\n' for k,v in cfg.items()),encoding='utf-8')
    print(json.dumps({"status":"OK","project_dir":str(out),"resolved_config":cfg},ensure_ascii=False))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
