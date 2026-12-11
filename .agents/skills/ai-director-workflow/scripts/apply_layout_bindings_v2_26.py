"""Read-only layout view adapter; never chooses segment boundaries or timing.

Plan JSON (paths are relative to the plan file unless absolute):
{
  "version": "2.27.0", "dialogue_cps": 6.0,
  "source_md_sha256": "<exact source file sha256>",
  "segments": [{"segment_id": "stable-id", "episode": 1, "scene": "1-1",
    "fragment": 1, "need": "REQUIRED|OPTIONAL|NONE", "layout_id": "L1|null",
    "reason": "upstream semantic decision and reuse rationale"}],
  "layouts": [{"layout_id": "L1", "asset_name": "场景-堂屋对坐站位",
    "status": "PENDING|APPROVED", "path": "images/场景-堂屋对坐站位.png",
    "sha256": "<file hash>", "visual_review": {"status": "PASS",
    "evidence_path": "review.json", "evidence_sha256": "<review file hash>"}}]
}
Only approved layouts require file and visual-review fields. Visual review must
have been performed upstream: validating its record is not an image judgment.
The script validates the original MD with the existing SoulInk validator, then
adds category prefixes to scene catalogs, lists one suffix-free layout name in 人物,
and hides station text wherever a layout reference is selected. Pending status
is recorded only in the report. Legacy 2.26.0-2.26.2 CH names are mapped to
suffix-free asset names; body references retain CH. No file is renamed here.
Final binding requires a suffix-free filename and a landscape image.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PENDING_NOTE = "<!-- 生产状态：TEXT_READY_LAYOUT_PENDING；站位图为计划引用，补图验收前不可作为绑定完成版投产。 -->"
LAYOUT_BINDING_LINE = re.compile(r'(?m)^[ \t]*站位参考图[ \t]*是[ \t]*[@＠]*[ \t]*[\[［]')
CATEGORY_PREFIXES = ('角色-', '场景-', '道具-')
ENGLISH_SUFFIX = re.compile(r'[A-Za-z][A-Za-z0-9_-]*$')


def unprefixed(name: str) -> str:
    for prefix in CATEGORY_PREFIXES:
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def catalog_name(name: str, prefix: str) -> str:
    return prefix + unprefixed(name)


def render_catalog(line: str, layout_names: list[str]) -> str:
    """Change catalog display only; do not rename upstream assets or shot tags."""
    label, value = line.rstrip('\r\n').split('：', 1)
    prefix = {'场景': '场景-', '人物': '角色-', '道具': '道具-'}[label]
    names = [] if value == '无' else re.split(r'(?<!\\)、', value)
    names = [catalog_name(name, prefix) for name in names]
    if label == '人物':
        for name in layout_names:
            # CH belongs to the body reference, never to the people catalog.
            names.append(f'角色-{name[:-2]}')
        require(all(not name.endswith(('CH', 'SC', 'PR', 'SE')) for name in names),
                'PEOPLE_CATALOG_SUFFIX_FORBIDDEN')
    ending = '\r\n' if line.endswith('\r\n') else '\n'
    return label + '：' + ('、'.join(names) or '无') + ending


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_source(text: str, *, allow_repeated_scenes: bool = False) -> None:
    require(not LAYOUT_BINDING_LINE.search(text) and PENDING_NOTE not in text, 'USE_UNADAPTED_SOURCE')
    path = ROOT / '.agents/skills/18-soulink-v28-export/scripts/validate.py'
    spec = importlib.util.spec_from_file_location('soulink_layout_source_validator', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    errors = module.validate_text(text, allow_repeated_scenes=allow_repeated_scenes)
    require(not errors, 'SOURCE_FORMAT_INVALID: ' + '; '.join(map(str, errors[:5])))


def source_fragments(text: str) -> tuple[list[str], list[dict]]:
    lines = text.splitlines(keepends=True)
    episode = None
    scene = None
    scene_occurrence = 0
    seen_scenes: dict[str, int] = {}
    current = None
    fragments = []
    for index, raw in enumerate(lines):
        line = raw.rstrip('\r\n')
        ep = re.fullmatch(r'第(\d+)集', line)
        sc = re.fullmatch(r'\d+-\d+[A-Za-z]?', line)
        fr = re.fullmatch(r'片段(\d+)', line)
        if ep or sc or fr:
            if current is not None:
                current['end'] = index
                current = None
        if ep:
            episode = int(ep[1])
        elif sc:
            scene = line
            seen_scenes[scene] = seen_scenes.get(scene, 0) + 1
            scene_occurrence = seen_scenes[scene]
        elif fr:
            current = {'key': (episode, scene, int(fr[1])), 'occurrence': scene_occurrence or 1,
                       'begin': index, 'end': len(lines)}
            fragments.append(current)
    require(bool(fragments), 'NO_SEGMENTS')
    return lines, fragments


def resolved(base: Path, value: str) -> Path:
    require(isinstance(value, str) and bool(value.strip()), 'FILE_PATH_REQUIRED')
    path = Path(value)
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def verify_layout(asset: dict, base: Path) -> dict:
    path = resolved(base, asset.get('path', ''))
    require(path.is_file(), f'LAYOUT_FILE_MISSING: {path}')
    require(not ENGLISH_SUFFIX.search(path.stem), f'ASSET_ENGLISH_SUFFIX_FORBIDDEN: {path.name}')
    require(path.stem == asset['asset_name'], f'LAYOUT_FILENAME_MISMATCH: {path.name}')
    require(path.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}, 'UNSUPPORTED_IMAGE_FILE')
    actual = sha256(path.read_bytes())
    require(actual == asset.get('sha256'), f'LAYOUT_HASH_MISMATCH: {path.name}')
    from PIL import Image
    with Image.open(path) as picture:
        picture.verify()
    with Image.open(path) as picture:
        picture.load()
        dimensions = list(picture.size)
    require(dimensions[0] > dimensions[1], f'LAYOUT_MUST_BE_LANDSCAPE: {path.name}')
    review = asset.get('visual_review', {})
    require(review.get('status') == 'PASS', f'VISUAL_REVIEW_PENDING: {path.name}')
    evidence = resolved(base, review.get('evidence_path', ''))
    require(evidence.is_file(), f'VISUAL_REVIEW_EVIDENCE_MISSING: {path.name}')
    evidence_hash = sha256(evidence.read_bytes())
    require(evidence_hash == review.get('evidence_sha256'), 'VISUAL_REVIEW_EVIDENCE_HASH_MISMATCH')
    return {'layout_id': asset['layout_id'], 'path': str(path), 'sha256': actual,
            'dimensions': dimensions, 'review_evidence': str(evidence),
            'review_evidence_sha256': evidence_hash}


def render(source: bytes, plan: dict, base: Path, mode: str, *, allow_repeated_scenes: bool = False) -> tuple[str, dict]:
    require(mode in {'pending', 'final'}, 'INVALID_MODE')
    require(plan.get('version') in {'2.26.0', '2.26.1', '2.26.2', '2.26.3', '2.26.4', '2.26.5', '2.27.0'}, 'PLAN_VERSION_MISMATCH')
    if plan['version'] == '2.27.0':
        cps = plan.get('dialogue_cps')
        # V2.31.0: planned Chinese dialogue rate centres on 6.0 cps (per-turn 5.2-6.4).
        require(not isinstance(cps, bool) and isinstance(cps, (int, float))
                and 5.2 <= cps <= 6.4, 'DIALOGUE_CPS_OUTSIDE_5_2_TO_6_4')
    else:
        # Preserve the frozen contract of historical layout plans.
        require(plan.get('dialogue_cps') == 6, 'DIALOGUE_CPS_MUST_BE_6')
    require(plan.get('source_md_sha256') == sha256(source), 'SOURCE_HASH_MISMATCH_REVIEW_REQUIRED')
    text = source.decode('utf-8-sig')
    validate_source(text, allow_repeated_scenes=allow_repeated_scenes)
    lines, fragments = source_fragments(text)
    rows = plan.get('segments', [])
    require(isinstance(rows, list) and len(rows) == len(fragments), 'SEGMENT_COVERAGE_MISMATCH')
    by_key = {}
    ids = set()
    for row in rows:
        sid = row.get('segment_id')
        require(isinstance(sid, str) and bool(sid.strip()) and sid not in ids, 'SEGMENT_ID_MISSING_OR_DUPLICATE')
        ids.add(sid)
        occ = row.get('occurrence', 1)
        require(type(occ) is int and occ >= 1, 'INVALID_SCENE_OCCURRENCE')
        key = (row.get('episode'), row.get('scene'), row.get('fragment'), occ)
        require(key not in by_key, 'DUPLICATE_SEGMENT_ADDRESS')
        require(row.get('need') in {'REQUIRED', 'OPTIONAL', 'NONE'}, 'LAYOUT_NEED_REQUIRED')
        require(isinstance(row.get('reason'), str) and bool(row['reason'].strip()), 'SEMANTIC_REASON_REQUIRED')
        require('layout_id' in row, 'LAYOUT_SELECTION_REQUIRED')
        if row['need'] == 'NONE':
            require(row['layout_id'] is None, 'NONE_SEGMENT_CANNOT_BIND_LAYOUT')
        if row['need'] == 'REQUIRED':
            require(bool(row['layout_id']), 'REQUIRED_LAYOUT_MISSING')
        by_key[key] = row
    require(set(by_key) == {(*f['key'], f.get('occurrence', 1)) for f in fragments}, 'SEGMENT_ADDRESS_MISMATCH')
    assets = {}
    names = set()
    for asset in plan.get('layouts', []):
        lid = asset.get('layout_id')
        name = asset.get('asset_name', '')
        require(isinstance(lid, str) and bool(lid) and lid not in assets, 'LAYOUT_ID_MISSING_OR_DUPLICATE')
        require(isinstance(name, str) and bool(name.strip()), 'LAYOUT_ASSET_NAME_REQUIRED')
        input_name = name
        if plan['version'] in {'2.26.0', '2.26.1', '2.26.2'} and name.endswith('CH'):
            name = name[:-2]
        require(not ENGLISH_SUFFIX.search(name), 'ASSET_ENGLISH_SUFFIX_FORBIDDEN')
        require(not re.search(r'[\[\]@\r\n<>:"/\\|?*]', name), 'INVALID_LAYOUT_ASSET_NAME')
        reference = unprefixed(name) + 'CH'
        require(len(reference) > 2 and not reference.startswith(CATEGORY_PREFIXES), 'INVALID_LAYOUT_REFERENCE_NAME')
        require(reference.casefold() not in names, 'DUPLICATE_LAYOUT_ASSET_NAME')
        require(all(unprefixed(tag).casefold() != reference.casefold()
                    for tag in re.findall(r'@\[([^\[\]\r\n]+)\]', text)),
                'LAYOUT_COLLIDES_WITH_EXISTING_ASSET')
        require(asset.get('status') in {'PENDING', 'APPROVED'}, 'INVALID_LAYOUT_STATUS')
        names.add(reference.casefold())
        assets[lid] = {**asset, 'asset_name': name, 'input_asset_name': input_name}
    used = {row['layout_id'] for row in rows if row['layout_id'] is not None}
    require(used == set(assets), 'LAYOUT_QUEUE_MISSING_OR_UNUSED_ASSETS')
    verified = []
    for asset in assets.values():
        if mode == 'final':
            require(asset['status'] == 'APPROVED', 'FINAL_LAYOUT_STILL_PENDING')
        if asset['status'] == 'APPROVED':
            verified.append(verify_layout(asset, base))
    additions = {}
    removals = set()
    scene_layouts = {}
    binding_count = 0
    for fragment in fragments:
        row = by_key[(*fragment['key'], fragment.get('occurrence', 1))]
        if row['layout_id'] is None:
            continue
        indexes = range(fragment['begin'], fragment['end'])
        body = [i for i in indexes if lines[i].rstrip('\r\n') == '片段正文：']
        station = [i for i in indexes if lines[i].startswith('站位锁定：')]
        require(len(body) == 1 and len(station) == 1, 'FRAGMENT_ANCHOR_MISSING')
        name = unprefixed(assets[row['layout_id']]['asset_name']) + 'CH'
        additions[body[0]] = f'站位参考图是@[{name}]。\n'
        removals.add(station[0])
        scene_names = scene_layouts.setdefault(fragment['key'][:2], [])
        if name not in scene_names:
            scene_names.append(name)
        binding_count += 1
    out = []
    episode = scene = None
    for index, line in enumerate(lines):
        raw = line.rstrip('\r\n')
        ep = re.fullmatch(r'第(\d+)集', raw)
        if ep:
            episode = int(ep[1])
        elif re.fullmatch(r'\d+-\d+', raw):
            scene = raw
        if line.startswith(('场景：', '人物：', '道具：')):
            line = render_catalog(line, scene_layouts.get((episode, scene), []))
        if index not in removals:
            out.append(line)
        if index in additions:
            out.append(additions[index])
    output = ''.join(out)
    status = 'TEXT_READY_LAYOUT_PENDING' if mode == 'pending' and used else 'LAYOUT_BINDING_PASS'
    report_version = '2.27.0' if plan['version'] == '2.27.0' else '2.26.5'
    report = {'workflow_version': report_version, 'plan_version': plan['version'],
              'status': status, 'dialogue_cps': plan['dialogue_cps'],
              'source_sha256': sha256(source), 'output_sha256': sha256(output.encode('utf-8')),
              'segment_count': len(rows), 'bound_segment_count': binding_count,
              'no_layout_segment_count': len(rows) - binding_count,
              'unique_layout_count': len(assets), 'reused_bindings': binding_count - len(assets),
              'station_lines_hidden': len(removals), 'verified_files': verified,
              'layout_name_map': [
                  {'layout_id': asset['layout_id'], 'asset_name': asset['asset_name'],
                   'input_asset_name': asset['input_asset_name'],
                   'reference_name': unprefixed(asset['asset_name']) + 'CH',
                   'catalog_names': ['角色-' + unprefixed(asset['asset_name'])]}
                  for asset in assets.values()],
              'media_status': 'MEDIA_CONTINUITY_UNVERIFIED',
              'scope': '结构与站位文件绑定检查；语义、静态审图、基础资产、平台导入和视频分别验收'}
    return output, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--mode', required=True, choices=['pending', 'final'])
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    try:
        paths = [args.source.resolve(), args.plan.resolve(), args.output.resolve(), args.report.resolve()]
        require(len(set(paths)) == 4, 'INPUT_OUTPUT_PATHS_MUST_DIFFER')
        plan = json.loads(args.plan.read_text(encoding='utf-8-sig'))
        output, report = render(args.source.read_bytes(), plan, args.plan.resolve().parent, args.mode)
        if args.check_only:
            require(args.output.read_bytes() == output.encode('utf-8'), 'OUTPUT_DIFFERS_FROM_LOCKED_LAYOUT_VIEW')
        else:
            require(not args.output.exists(), 'OUTPUT_EXISTS_USE_NEW_VERSION_OR_CHECK_ONLY')
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(output.encode('utf-8'))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False))
        return 0
    except (ValueError, OSError, UnicodeError, ImportError, KeyError, TypeError) as exc:
        print(f'LAYOUT_BINDING_FAIL: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
