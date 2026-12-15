#!/usr/bin/env python3
"""Read-only V2 record, identity-routing, file and pixel-evidence checks.

This checks recorded claims and files. It does not judge aesthetics or inspect
video continuity. Pending records can be valid without being image-approved.
Only file/pixel inspection requires Pillow. No API key or network is used.
"""
from pathlib import Path
from graphlib import TopologicalSorter
from itertools import combinations
import argparse
import hashlib
import json
import re
import sys

from check_base_image_prompts import SELECTED, age_bounds, bust_observations, classify_character_figure_tier
from visual_review import (PROTOCOL, check_face_windows, check_notes, normalized,
                           validate_visual_review)

VERSION = '2.0.0'
CHECKS = ('script_fidelity', 'project_aesthetics', 'cast_distinction',
          'identity_consistency', 'costume_design', 'costume_structure',
          'grooming', 'asset_layout', 'reference_isolation',
          'scene_spatial_consistency', 'pixel_identity_copy')
KINDS = {'character', 'extras', 'animal', 'scene', 'prop', 'opening_reference'}
STAGES = {'design', 'casting', 'costume', 'identity', 'five_view', 'seven_view', 'extras', 'animal', 'scene', 'prop', 'opening_reference'}
STATES = {'queued', 'designed', 'generated', 'reviewed', 'revision_needed', 'approved', 'exported'}
READY = {'generated', 'reviewed', 'approved', 'exported'}
FINAL = {'approved', 'exported'}
BINDING_KEYS = ('character_id', 'identity_id', 'age_stage', 'identity_version', 'hair_version', 'costume_id')

class RecordError(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise RecordError(message)

def text(value):
    return isinstance(value, str) and bool(value.strip())

def fields(record, names, label):
    require(isinstance(record, dict), label + ': object required')
    require(all(name in record for name in names), label + ': missing required fields')

def array(value, label):
    require(isinstance(value, list), label + ': array required')
    return value

def unique_rows(rows, key, label):
    result = {}
    for row in array(rows, label):
        fields(row, (key,), label)
        value = row[key]
        require(text(value), label + ': empty identifier')
        require(value not in result, label + ': duplicate identifier ' + value)
        result[value] = row
    return result

def load(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as exc:
        raise RecordError(str(path) + ': ' + str(exc)) from exc

def resolved(path, base):
    require(text(path), 'Evidence path is empty')
    result = Path(path)
    return result if result.is_absolute() else Path(base) / result

def file_digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def verify_visible_pixels(image):
    """Reject exact white placeholders and fully transparent output; actual QA still inspects the subject."""
    if image.mode not in {'RGB', 'RGBA', 'L', 'LA'} or 'transparency' in image.info:
        image = image.convert('RGBA')
    bands = image.split()
    if image.mode.endswith('A'):
        alpha = bands[-1].getextrema()
        require(alpha[1] > 0, 'Empty image: all pixels are transparent')
        if alpha != (255, 255):
            return
        bands = bands[:-1]
    require(any(band.getextrema() != (255, 255) for band in bands),
            'Empty image: white placeholder cannot be approved')


def verify_file(row, base, image=False):
    fields(row, ('path', 'sha256'), 'file evidence')
    require(isinstance(row['sha256'], str) and re.fullmatch('[a-f0-9]{64}', row['sha256']), 'Invalid SHA-256 evidence')
    path = resolved(row['path'], base)
    require(path.is_file(), 'Evidence file missing: ' + str(path))
    require(file_digest(path) == row['sha256'], 'Evidence hash mismatch: ' + str(path))
    if image:
        try:
            from PIL import Image
        except ImportError as exc:
            raise RecordError('Pillow is required for real image/pixel evidence; use a Python runtime containing Pillow') from exc
        try:
            with Image.open(path) as im:
                im.verify()
            with Image.open(path) as im:
                im.load()
                verify_visible_pixels(im)
        except RecordError as exc:
            raise RecordError(str(path) + ": " + str(exc)) from exc
        except (OSError, ValueError) as exc:
            raise RecordError('Image cannot be decoded: ' + str(path)) from exc
    return path

def region_boxes(regions, size, count=3, layout=None):
    require(isinstance(regions, list) and len(regions) == count, 'Expected %s confirmed face regions' % count)
    boxes = []
    for region in regions:
        require(isinstance(region, list) and len(region) == 4 and all(type(n) is int for n in region), 'Invalid face region')
        x, y, w, h = region
        require(x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= size[0] and y + h <= size[1], 'Face region outside image')
        box = (x, y, x + w, y + h)
        require(all(box[2] <= b[0] or b[2] <= box[0] or box[3] <= b[1] or b[3] <= box[1] for b in boxes), 'Face regions must not overlap')
        boxes.append(box)
    if layout == 'five_view':
        for index, box in enumerate(boxes):
            require(box[0] >= size[0] * 2 / 3 - 1, 'Five-view face region must be in right column')
            require((index == 0 and box[3] <= size[1] / 2 + 1) or
                    (index == 1 and box[1] >= size[1] / 2 - 1),
                    'Five-view face regions must be ordered upper front, lower 45-degree')
    return boxes


def board_dimensions(layout, size):
    require(layout in {'five_view', 'seven_view'}, 'Unknown character board layout')
    width, height = size
    if layout == 'five_view':
        require(width > height and abs(width / height - 16 / 9) <= 0.01,
                'Five-view character board must be landscape 16:9')
    else:
        require(width == height, 'Legacy seven_view character board must be square')


def member_index(label):
    # The adopted extras board records its bindings from the viewer's left to right.
    match = re.fullmatch(r'左起第([1-9]|[一二三四五六七八九])人', label)
    require(match, '合板席位请写成“左起第1人”并按实图从左到右登记 bindings：' + label)
    value = match[1]
    return int(value) - 1 if value.isascii() else '一二三四五六七八九'.index(value)


def include_cast_parents(batch, identities, uses):
    by_id = {r.get('asset_id', ref): ref for ref, r in batch.items()}
    parents = {}
    declared = {}
    for person, identity in identities.items():
        for ref in identity['refs']:
            declared.setdefault(ref, set()).add(person)
    for ref, row in batch.items():
        deps = set(row.get('depends_on', []))
        if row.get('parent_asset_id'):
            aid = row['parent_asset_id']
            require(aid in by_id, f'父资产 ID 未登记 {ref} / {aid}')
            deps.add(by_id[aid])
        require(deps <= batch.keys(), f'父依赖缺少队列项 {ref} / {sorted(deps - batch.keys())}')
        parents[ref] = deps
    needed_as_parent = {p for deps in parents.values() for p in deps}
    inferred = {}
    for ref in reversed(tuple(TopologicalSorter(parents).static_order())):
        if not ref.endswith('CH'):
            continue
        row = batch[ref]
        if ref not in uses and ref in needed_as_parent:
            named = row.get('story_character_id')
            owners = declared.get(ref, set())
            if named and not owners:
                require(named in identities, f'母版的故事身份未登记 {ref} / {named}')
                owners = {named}
            if not owners and row.get('asset_kind') not in {'animal', 'layout', 'opening_reference'}:
                children = inferred.get(ref, set())
                group_parent = row.get('asset_kind') in {'group', 'extras'}
                if children and group_parent and all(identities[i].get('group') or identities[i].get('member') for i in children):
                    owners = children
                elif len(children) == 1 and not group_parent:
                    owners = children
                else:
                    require(group_parent, f'母版归属不明确；补登记该父图的身份或群体用途 {ref}')
            if owners or row.get('asset_kind') in {'group', 'extras'}:
                uses[ref] = owners
        for parent in parents[ref]:
            if parent.endswith('CH'):
                inferred.setdefault(parent, set()).update(uses.get(ref, ()))


# These are routing bands for checking an explicit numeric age. Precise ages always take precedence.
AGE_BANDS = {
    "infant": (0, 2), "婴儿": (0, 2), "toddler": (1, 5), "幼儿": (1, 6),
    "minor": (0, 17), "child": (0, 17), "未成年": (0, 17), "儿童": (0, 17), "童年": (0, 17),
    "teen": (10, 17), "teenager": (10, 17), "adolescent": (10, 17), "少年": (10, 17),
    "adult": (18, 120), "成年": (18, 120), "young_adult": (18, 39), "青年": (18, 39),
    "elder": (60, 120), "elderly": (60, 120), "senior": (60, 120), "老年": (60, 120),
}


def stage_bounds(stage):
    numeric = age_bounds(stage)
    return numeric or AGE_BANDS.get(str(stage).strip().lower())


def verify_cast_age(row, binding, ref):
    actual = stage_bounds(binding['age_stage'])
    declared = row.get('age_stage')
    expected = stage_bounds(declared)
    # A numeric interval permits an age inside it; disjoint ages never match.
    def overlaps(bounds):
        return actual is not None and max(bounds[0], actual[0]) <= min(bounds[1], actual[1])

    if declared:
        numeric_stage = age_bounds(declared) or age_bounds(binding['age_stage'])
        match = expected and (overlaps(expected) if numeric_stage else expected == actual)
        require(declared == binding['age_stage'] or match, f'采用图与签收的 age_stage 不一致 {ref}')
    if age := age_bounds(row.get('age')):
        require(overlaps(age), f'采用图年龄与导演当前年龄不一致 {ref} / {row["age"]} / {binding["age_stage"]}')


THICK_COSTUME = re.compile(r'厚(?:重的?)?(?:棉衣|毛衣|外套|大衣|斗篷|披风)|厚呢(?:大衣|外套)|羽绒(?:服|衣|袄)|棉(?:服|袄|大衣)|防寒服|裹毯|护甲|铠甲')
OBSCURED_BUST = re.compile(
    r'(?:遮挡|遮住|挡住|掩住|遮蔽|盖住)[^，,。；;]{0,9}(?:前胸|胸型|胸峰|上围|胸部|胸线)'
    r'|(?:前胸|胸型|胸峰|上围|胸部|胸线)[^，,。；;]{0,12}(?:被遮|难以辨认|无法分辨|不可见)'
)
REVIEW_SOURCE = re.compile(r'母版|参考图|上一?版|旧[图版]|初[稿版]|修前|送模|提示词|理想|设计[稿目]|应当|应该|应呈现|要求画出')
BODY_FAILURE = re.compile(
    r'(?:胸型|胸部|前胸|胸峰|上围|胸线|胸围|腿身|腿长|双腿)[^，,。；;]{0,12}'
    r'(?:扁平|偏平|偏小|偏短|太短|不足|不够|压扁|压平|失败|不达标|不合格|需返修)'
    r'|侧面(?:看起来|依然|仍然|显得|仍|较|略|更)*(?:扁平|偏平|偏薄)'
    r'|(?:没有|未见|缺少|看不到)(?:自然|明显|足够)?(?:丰满胸型|饱满胸型|胸部体量|修长腿身)'
)


def costume_observation(asset, base):
    """Read the costume check from the quality record already verified by validate_manifest."""
    quality_path = resolved(asset['quality_record'], base)
    quality = load(quality_path)
    check = quality['checks']['costume_structure']
    require(quality['passed'] is True and quality['inspection_level'] in {'image', 'video'} and
            check['status'] == 'pass', f'缺少通过的服装结构实图检查 {asset["asset_id"]}')
    images = [i for i in quality['images'] if i['image_id'] in check['image_ids']]
    final = asset['final_image']
    require(any(i['sha256'] == final['sha256'] and
                resolved(i['path'], quality_path.parent).resolve() == resolved(final['path'], base).resolve()
                for i in images), f'服装结构检查须直接引用本次采用板的实图 ID {asset["asset_id"]}')
    return check['note'], {i['sha256'] for i in images}


LEG_PROPORTION = re.compile(r"(?:腿身|双腿|腿线|腿部|下肢|腿长|腿形|腿型|下半身)[^，。；;]{0,9}(?:长|舒展)|(?:高挑|修长|长挑)[^，。；;]{0,9}(?:腿|下肢|下半身)|胯线[^，。；;]{0,8}鞋(?:面|口|底)")
def directly_observed(note, row, current_casting=True):
    # Shared anatomical terms are expected. Both actual views still need their own observations.
    observed = [s.strip() for s in re.split(r'[。；;\n]', note) if s.strip() and not REVIEW_SOURCE.search(s)]
    prompt = row.get('prompt', '')
    independent = [s for s in observed if s not in prompt]
    return (bust_observations('。'.join(observed)) == {'fullness', 'front', 'side'}
            and {'front', 'side'} <= bust_observations('。'.join(independent))
            and (not current_casting or any(LEG_PROPORTION.search(s) for s in independent)))


def unresolved_figure_failure(note):
    for clause in re.split(r'[，,。；;\n]', note):
        # A comparison can describe a defect in the previous/master image.
        current = re.split(r'本板|本图|成图|当前板', clause)[-1]
        current = re.sub(r'(?:没有|并未|并不|未被)(?:被)?(?:压平|压扁|偏平|偏小|偏短|扁平)', '', current)
        if not REVIEW_SOURCE.search(current) and BODY_FAILURE.search(current):
            return True
    return False


def observed_thick_layers(note):
    for sentence in re.split(r'[。；;\n]', note):
        if (OBSCURED_BUST.search(sentence)
                and (THICK_COSTUME.search(sentence) or re.search(r'棉层|填充层|厚夹层|保暖夹层|厚衣|绗缝层|甲片', sentence))
                and not re.search(r'(?:没有|未|不)(?:被)?(?:遮|挡|盖|掩)', sentence)):
            return True
    return False


def body_parents(row, batch):
    """Resolve same-age same-person boards in the signed dependency chain (not an unrelated face)."""
    seen, result = set(), []
    pending = list(row.get('depends_on', []))
    while pending:
        ref = pending.pop()
        if ref in seen or ref not in batch:
            continue
        seen.add(ref)
        parent = batch[ref]
        if (parent.get('figure_profile') == SELECTED and
                age_bounds(parent.get('age')) == age_bounds(row.get('age')) and
                (parent.get('story_character_id') or parent.get('identity_id')) ==
                (row.get('story_character_id') or row.get('identity_id')) and
                (not parent.get('identity_id') or not row.get('identity_id') or
                 parent['identity_id'] == row['identity_id'])):
            result.append(parent)
            pending.extend(parent.get('depends_on', []))
    return result


def observed_parent_boards(parents, assets, characters, base):
    for parent in parents:
        ref = parent['reference']
        asset = assets.get(parent.get('asset_id', ref))
        if (not asset or asset['status'] not in FINAL or asset['canonical_name'] + 'CH' != ref or
                asset['asset_kind'] != 'character' or asset['stage'] not in {'five_view', 'seven_view'}):
            continue
        if len(asset["bindings"]) != 1:
            continue
        binding = asset["bindings"][0]
        char = characters.get(binding["character_id"])
        if not char or ((parent.get("story_character_id") and parent["story_character_id"] != char["story_character_id"])
                        or (parent.get("identity_id") and parent["identity_id"] != binding["identity_id"])):
            continue
        verify_cast_age(parent, binding, ref)
        note, _ = costume_observation(asset, base)
        if not unresolved_figure_failure(note) and directly_observed(note, parent):
            yield asset


def check_costumed_bust(row, asset, char, assets, characters, batch, base, *, current_casting=True):
    ref = row['reference']
    require(base is not None, f'采用导演选定体型需要清单目录与实图质检记录 {ref}')
    tier = classify_character_figure_tier(ref, row.get('prompt', ''), figure_profile=row.get('figure_profile'),
                                          age=row.get('age'), age_stage=row.get('age_stage'),
                                          figure_profile_reason=row.get('figure_profile_reason'))
    require(tier == SELECTED and (text(row.get('story_character_id')) or text(row.get('identity_id'))),
            f'采用造型与导演选定的本人年龄、身份或阶段冲突 {ref}')
    if row.get('casting_design'):
        from check_base_image_prompts import state_overrides_figure
        if state_overrides_figure(row):
            # Story-specific medical states are reviewed against their signed
            # profile. Imposing the normal waistline here would erase them.
            return
    note, hashes = costume_observation(asset, base)
    require(not unresolved_figure_failure(note), f'服装结构实审仍有胸型或腿身不达标观察 {ref}')
    parents = body_parents(row, batch) if current_casting else []
    if parents:
        require(any(parent['final_image']['sha256'] in hashes and
                    parent['final_image']['sha256'] != asset['final_image']['sha256']
                    for parent in observed_parent_boards(parents, assets, characters, base)),
                f'衍生板的服装结构实审须实际并看本板与同龄本人已验正侧身的母版整图 {ref}')
    if directly_observed(note, row, current_casting):
        return
    require(THICK_COSTUME.search(row.get('wardrobe_signature') or '') and observed_thick_layers(note),
            f'成图须独立记录腿身比例、丰满胸型、正面衣片容量与侧面胸峰轮廓 {ref}；不符合应返修')
    if current_casting:
        require(LEG_PROPORTION.search(note) and not unresolved_figure_failure(note),
                f'厚衣板仍需检查实际腿身比例 {ref}')
    if parents:
        return  # the direct source and current covered garment were checked above
    master_hash = char['identity_master']['sha256']
    require(master_hash in hashes and master_hash != asset['final_image']['sha256'],
            f'厚衣遮挡需同时引用本板与已审同龄身形母版实图 {ref}')
    binding = asset['bindings'][0]
    for master in assets.values():
        if (master['status'] not in FINAL or master['asset_kind'] != 'character' or
                master['final_image']['sha256'] != master_hash or len(master['bindings']) != 1):
            continue
        source = master['bindings'][0]
        source_char = characters[source['character_id']]
        source_row = batch.get(master['canonical_name'] + 'CH', {})
        current_age = age_bounds(row.get('age'))
        master_age = age_bounds(source_row.get('age')) or age_bounds(source['age_stage'])
        if (source_char['story_character_id'] != char['story_character_id'] or
                any(source[k] != binding[k] for k in ('identity_id', 'identity_version', 'age_stage')) or
                not current_age or master_age != current_age):
            continue
        master_note, _ = costume_observation(master, base)
        if not unresolved_figure_failure(master_note) and directly_observed(master_note, source_row, current_casting):
            return
    raise RecordError(f'厚衣遮挡缺少同一身份同龄版本、已直接观察正侧形体的采用母版 {ref}')


def _checked(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except ValueError as exc:
        raise RecordError(str(exc)) from exc


def _review_images(quality, check):
    ids = quality['checks'][check]['image_ids']
    return {item['sha256'] for item in quality['images'] if item['image_id'] in ids}


def _formal_review(quality, asset, row=None):
    """Bind all observations to this final image, not only to a comparison board."""
    digest = asset['final_image']['sha256']
    for name in applicable_checks(quality):
        require(digest in _review_images(quality, name), f"{asset['asset_id']} {name} 未引用当前采用图")
    notes = _checked(check_notes, quality)
    if asset['asset_kind'] == 'character':
        require(asset['stage'] == 'five_view', 'V12 正式单人须为五视图')
        _checked(validate_visual_review, quality.get('visual_review'), digest, row=row)
    return notes


def validate_reviewed_parent(manifest, base, row):
    """Check only a requested parent before routing. Unrelated work may still be pending."""
    require(manifest.get('review_protocol') == PROTOCOL, 'V12 母图缺少实审协议')
    ref = row['reference']
    aid = row.get('asset_id', ref)
    asset = unique_rows(manifest['assets'], 'asset_id', '母图清单').get(aid)
    require(asset and asset['status'] in FINAL and text(asset.get('approval_basis')),
            f'母版尚未通过，停止相关衍生 {ref}')
    final = verify_file(asset['final_image'], base, image=True)
    path = resolved(asset['quality_record'], base)
    quality = load(path)
    validate_quality(quality, path.parent)
    require(quality['passed'] and quality['project_id'] == manifest['project_id'] and all(
        quality[name] == asset[name] for name in ('asset_id', 'asset_kind', 'stage', 'bindings',
                                                  'reference_ids', 'pixel_copy_required')),
        f'母版验收未通过或身份不符 {ref}')
    require(any(resolved(i['path'], path.parent).resolve() == final.resolve()
                and i['sha256'] == asset['final_image']['sha256'] for i in quality['images']),
            f'母版实审未覆盖采用文件 {ref}')
    if row.get('casting_design'):
        require(asset['asset_kind'] == 'character' and len(asset['bindings']) == 1,
                f'母版必须为单人 {ref}')
        binding = asset['bindings'][0]
        char = unique_rows(manifest['characters'], 'character_id', '角色')[binding['character_id']]
        require(char['identity_status'] == 'approved' and char['story_character_id'] == row['story_character_id']
                and binding['identity_id'] == row['identity_id'] == char['identity_id']
                and binding['hair_version'] == row['hair_version'] and char['role_tier'] == row['role_tier'],
                f'母版身份或发型与采用队列不符 {ref}')
        master = char['identity_master']
        from PIL import Image
        with Image.open(verify_file(master, base, image=True)) as source:
            _checked(check_face_windows, master, source.size, region_boxes)
        require(master['hair_version'] == binding['hair_version'], f'发型母版不符 {ref}')
        if master['sha256'] != asset['final_image']['sha256']:
            _verify_lock(quality, master, asset, path, final)
    _formal_review(quality, asset, row)


def _verify_lock(quality, master, asset, qpath, final_path):
    require(quality['pixel_copy_required'], 'A different board under an existing identity master requires actual face-region verification')
    source_id = quality['pixel_copy']['source_image_id']
    source = next(i for i in quality['images'] if i['image_id'] == source_id)
    require(source['sha256'] == master['sha256'], 'Pixel-copy source is not the bound identity master')
    require(quality['pixel_copy']['regions'] == master['face_regions'], 'Pixel-copy regions differ from confirmed master face regions')
    target = next(i for i in quality['images'] if i['image_id'] == quality['pixel_copy']['target_image_id'])
    require(target['sha256'] == asset['final_image']['sha256'] and resolved(target['path'], qpath.parent).resolve() == final_path.resolve(), 'Pixel-copy target is not the reviewed final image')


def _v12_batch(manifest, batch, base, approved, *, strict=False):
    if not (strict or manifest.get('review_protocol') == PROTOCOL
            or any('casting_design' in row for row in batch.values())):
        return
    require(manifest.get('review_protocol') == PROTOCOL, 'V12 生图清单必须启用五项实审')
    assets = unique_rows(manifest['assets'], 'asset_id', '采用清单')
    chars = unique_rows(manifest['characters'], 'character_id', '生图角色')
    locks = {}
    comparators = {}
    for ref, row in batch.items():
        if not ref.endswith('CH'):
            continue
        asset = assets.get(row.get('asset_id', ref))
        require(asset is not None, f'未登记人物或动物 {ref}')
        if approved:
            require(asset['status'] in FINAL, f'未采用 {ref}')
        if 'animal' in (row.get('asset_kind'), row.get('board_layout')):
            require(asset['asset_kind'] == asset['stage'] == 'animal' and not asset['bindings']
                    and asset['canonical_name'] + 'CH' == ref, f'动物不得套用单人五视 {ref}')
            continue
        if not row.get('casting_design'):
            require(asset['asset_kind'] != 'character', f'V12 缺少单人造型设计 {ref}')
            continue
        require(asset['asset_kind'] == 'character' and len(asset['bindings']) == 1,
                f'V12 单人板缺唯一绑定 {ref}')
        binding = asset['bindings'][0]
        char = chars[binding['character_id']]
        verify_cast_age(row, binding, ref)
        require(row['role_tier'] == char['role_tier'] and row['hair_version'] == binding['hair_version']
                and row['story_character_id'] == char['story_character_id']
                and row['identity_id'] == binding['identity_id'] and asset['canonical_name'] + 'CH' == ref,
                f'本人发型、身份或角色权重与定稿不符 {ref}')
        if asset['status'] not in FINAL:
            continue
        require(base is not None, 'V12 需提供实际验收文件目录')
        family = (row['story_character_id'], row['identity_id'],
                  age_bounds(row.get('age')) or row.get('age_stage'), row['hair_version'])
        lock = (binding['identity_version'], char['identity_master']['sha256'])
        require(locks.setdefault(family, lock) == lock, f'{ref} 同龄同发型的身份母版不唯一')
        quality = load(resolved(asset['quality_record'], base))
        _formal_review(quality, asset, row)
        comparators[ref] = _review_images(quality, 'cast_distinction')
        for dep in row.get('depends_on', []):
            parent = batch[dep]
            if not parent.get('casting_design') or parent['story_character_id'] != row['story_character_id']:
                continue
            root = assets[parent.get('asset_id', dep)]
            require(root['status'] in FINAL and
                    root['final_image']['sha256'] in _review_images(quality, 'identity_consistency'),
                    f'换装须并排核对本人已审母图 {ref}')
            if parent['identity_id'] == row['identity_id'] and parent['hair_version'] != row['hair_version']:
                require(text(row.get('hair_change_reason')) and
                        normalized(parent['casting_design']['hair']) != normalized(row['casting_design']['hair']),
                        f'发型版次变化缺少可见依据 {ref}')
    return comparators


def check_standalone_batch(manifest, queue, base):
    """A standalone image job uses its actual director-selected batch as the state authority."""
    batch = unique_rows(queue, 'reference', '实际制图队列')
    _v12_batch(manifest, batch, base, True)
    characters = unique_rows(manifest['characters'], 'character_id', '生图角色')
    assets = unique_rows(manifest['assets'], 'asset_id', '生图资产')
    reviewed = 0
    for ref, row in batch.items():
        if row.get('figure_profile') != SELECTED:
            continue
        asset = assets.get(row.get('asset_id', ref))
        require(asset and asset['asset_kind'] == 'character' and asset['status'] in FINAL and
                asset['canonical_name'] + 'CH' == ref and len(asset['bindings']) == 1,
                f'所选状态与正式采用的单人板不符 {ref}')
        binding = asset['bindings'][0]
        char = characters[binding['character_id']]
        require((not row.get('story_character_id') or row['story_character_id'] == char['story_character_id'])
                and (not row.get('identity_id') or row['identity_id'] == binding['identity_id']),
                f'所选状态与所采用人物身份不符 {ref}')
        verify_cast_age(row, binding, ref)
        check_costumed_bust(row, asset, char, assets, characters, batch, base)
        reviewed += 1
    return {'selected_boards_checked': reviewed}


def _cast_comparisons(cards, batch, assets, comparators):
    """One verified comparison in either direction covers a pair across costume changes."""
    owners = {}
    for ref in comparators:
        row = batch[ref]
        digest = assets[row.get('asset_id', ref)]['final_image']['sha256']
        owners.setdefault(digest, set()).add(row['story_character_id'])
    seen = set()
    for ref, hashes in comparators.items():
        row = batch[ref]
        current = assets[row.get('asset_id', ref)]['final_image']['sha256']
        for digest in hashes - {current}:
            for other in owners.get(digest, ()):
                seen.add(tuple(sorted((row['story_character_id'], other))))
    pairs = set()
    missing = []
    for card in cards:
        roles = {use['id']: batch[use['ref']]['role_tier']
                 for use in card['cast'] if use['ref'] in comparators}
        for a, b in combinations(sorted(roles), 2):
            if not ({roles[a], roles[b]} & {'lead', 'main', 'antagonist'}) or 'minor' in {roles[a], roles[b]}:
                continue
            if (a, b) not in pairs and (a, b) not in seen:
                missing.append((card.get('scene'), card.get('segment'), a, b))
            pairs.add((a, b))
    require(not missing, f'缺少同片重点人物并看证据，任选一方在 cast_distinction 引用双方采用图 {missing[:8]}')
    return len(pairs)


def validate_cast_images(manifest, cast_coverage, queue, *, require_approved=True, manifest_base=None,
                         current_casting=True, strict_review=False):
    """Join verified shot identities to the V2 manifest (itself checked by validate_manifest)."""
    identities = unique_rows(cast_coverage['identities'], 'id', '导演故事角色')
    characters = unique_rows(manifest['characters'], 'character_id', '生图角色')
    assets = unique_rows(manifest['assets'], 'asset_id', '生图资产')
    batch = unique_rows(queue, 'reference', '签收队列')
    comparators = _v12_batch(manifest, batch, manifest_base, require_approved, strict=strict_review)
    uses = {}
    for card in cast_coverage['cards']:
        for use in card['cast']:
            person, ref = use['id'], use['ref']
            require(person in identities and ref in identities[person]['refs'],
                    f'出镜身份与状态未登记 {person} / {ref}')
            uses.setdefault(ref, set()).add(person)
    include_cast_parents(batch, identities, uses)

    same_age = {}
    masters = {}
    for ref, people in uses.items():
        require(ref in batch, f'出镜人物缺少生图队列项 {ref}')
        row = batch[ref]
        aid = row.get('asset_id', ref)
        asset = assets.get(aid)
        require(asset is not None, f'未在采用清单登记 {ref} / {aid}，请按文字包的 ID 对应')
        require(asset['export_name'] == row.get('filename', '角色-' + ref[:-2] + '.png') and
                ref == asset['canonical_name'] + 'CH', f'正文引用与采用图名不符 {ref}')
        if require_approved:
            require(asset['status'] in FINAL, f'出镜角色仍缺通过实审的图片 {ref}')
        bindings = asset['bindings']
        if asset['asset_kind'] == 'animal':
            require('animal' in (row.get('asset_kind'), row.get('board_layout')),
                    f'动物资产与剧情类型不符 {ref}')
            continue
        members = {i: identities[i].get('member') for i in people}
        whole_group = any(identities[i].get('group') is True for i in people)
        if not members or whole_group or any(members.values()):
            require(asset['asset_kind'] == 'extras' and (not require_approved or asset['stage'] == 'extras'),
                    f'固定群体或组合需实审的群演板 {ref}')
            if whole_group:
                require(len(people) == 1 and not any(members.values()), f'整组与独立人物混用 {ref}')
                continue
            for person, seat in members.items():
                require(text(seat), f'组合内缺固定席位 {person} / {ref}')
                pos = member_index(seat)
                require(pos < len(bindings) and
                        characters[bindings[pos]['character_id']]['story_character_id'] == person,
                        f'合板实图席位与出镜人物不符 {ref} / {seat} / {person}')
            continue
        require(len(people) == 1 and asset['asset_kind'] == 'character' and len(bindings) == 1 and
                (not require_approved or asset['stage'] in {'five_view', 'seven_view'}),
                f'独立出镜人物需要自己的单人角色图 {ref}')
        person = next(iter(people))
        binding = bindings[0]
        char = characters[binding['character_id']]
        require(char['story_character_id'] == person and
                (not row.get('story_character_id') or row['story_character_id'] == person),
                f'角色图登记到了其他故事人物 {ref} / {person}')
        require(not row.get('identity_id') or row['identity_id'] == binding['identity_id'],
                f'采用图与签收的 identity_id 不一致 {ref}')
        verify_cast_age(row, binding, ref)
        if require_approved and row.get('figure_profile') == SELECTED:
            check_costumed_bust(row, asset, char, assets, characters, batch, manifest_base, current_casting=current_casting)
        age_key = (age_bounds(row.get('age')) if comparators is not None else None) or binding['age_stage']
        key = (person, age_key)
        prior = same_age.setdefault(key, char)
        if prior['identity_id'] != char['identity_id']:
            require(text(prior.get('identity_link_reason')) and text(char.get('identity_link_reason')),
                    f'同一人物同年龄状态换脸且缺少原文依据 {person} / {ref}')
        master = char.get('identity_master')
        if master:
            version = (person, binding['identity_id'], binding['age_stage'],
                       binding['identity_version'], binding['hair_version'])
            require(masters.setdefault(version, master['sha256']) == master['sha256'],
                    f'同一身份与妆发版本关联到两套不同的锁脸母版 {person} / {ref}')
    result = {'character_refs_checked': len(uses),
              'cast_image_status': 'APPROVED' if require_approved else 'REGISTERED'}
    if require_approved and comparators is not None:
        result['cast_pairs_checked'] = _cast_comparisons(cast_coverage['cards'], batch, assets, comparators)
    return result

def applicable_checks(record):
    names = {'script_fidelity', 'project_aesthetics', 'asset_layout', 'reference_isolation'}
    if record['has_people']:
        names.update(('cast_distinction', 'identity_consistency'))
        if record['stage'] not in {'design', 'casting', 'identity'}:
            names.update(('costume_design', 'costume_structure', 'grooming'))
    if record['asset_kind'] in {'scene', 'opening_reference'}:
        names.add('scene_spatial_consistency')
    if record['pixel_copy_required']:
        names.add('pixel_identity_copy')
    return names

def validate_quality(record, base):
    required = ('schema_version', 'project_id', 'asset_id', 'asset_kind', 'stage', 'bindings', 'reference_ids',
                'has_people', 'inspection_level', 'text_status', 'images', 'videos', 'checks',
                'pixel_copy_required', 'pixel_copy', 'media_status', 'inspection_note', 'passed')
    fields(record, required, 'quality record')
    require(record['schema_version'] == VERSION, 'Legacy quality record: migrate with actual evidence before V2 validation')
    require(set(record) <= set(required) | {'visual_review'}, 'Unknown quality fields; V1 scores do not establish V2 approval')
    require(all(text(record[k]) for k in ('project_id', 'asset_id', 'inspection_note')), 'Quality identifiers/inspection note must be nonempty')
    require(record['asset_kind'] in KINDS and record['stage'] in STAGES, 'Unknown asset kind or production stage')
    require(record['inspection_level'] in {'text', 'image', 'video'}, 'Unknown inspection level')
    require(record['text_status'] in {'pending', 'pass', 'fail'}, 'Unknown text status')
    require(type(record['has_people']) is bool and type(record['passed']) is bool and type(record['pixel_copy_required']) is bool, 'Boolean quality flags required')
    if record['asset_kind'] in {'character', 'extras'}:
        require(record['has_people'], 'Character/extras cannot bypass checks using has_people=false')
    if record['asset_kind'] in {'scene', 'prop', 'animal'}:
        require(not record['has_people'], 'Scene/prop/animal assets cannot contain people')
    if record['asset_kind'] == 'character':
        require(record['stage'] in {'design', 'casting', 'costume', 'identity', 'five_view', 'seven_view'}, 'Character stage mismatch')
    for kind in ('extras', 'scene', 'prop', 'animal', 'opening_reference'):
        if record['asset_kind'] == kind:
            require(record['stage'] in {'design', kind}, 'Asset stage mismatch: ' + kind)
    bindings = array(record['bindings'], 'quality bindings')
    for binding in bindings:
        fields(binding, BINDING_KEYS, 'quality binding')
    if record['has_people']:
        require(bool(bindings), 'People require explicit identity bindings')
    else:
        require(not bindings, 'No-person asset has identity bindings')
    refs = array(record['reference_ids'], 'quality reference_ids')
    require(all(text(r) for r in refs) and len(refs) == len(set(refs)), 'Invalid/duplicate quality reference IDs')
    images = unique_rows(record['images'], 'image_id', 'image evidence')
    videos = unique_rows(record['videos'], 'video_id', 'video evidence')
    image_paths = {key: verify_file(value, base, image=True) for key, value in images.items()}
    for row in videos.values():
        verify_file(row, base)
    require(isinstance(record['checks'], dict) and set(record['checks']) == set(CHECKS), 'Quality check set is incomplete or unknown')
    applicable = applicable_checks(record)
    for name, check in record['checks'].items():
        fields(check, ('status', 'note', 'image_ids'), 'check ' + name)
        require(check['status'] in {'pending', 'pass', 'fail', 'na'} and text(check['note']), 'Check status and observation/reason required: ' + name)
        ids = array(check['image_ids'], name + ' image_ids')
        require(all(i in images for i in ids), 'Unknown image evidence in ' + name)
        require(len(ids) == len(set(ids)), 'Duplicate image evidence in ' + name)
        if name not in applicable:
            require(check['status'] == 'na', 'Inapplicable check must be na with reason: ' + name)
        else:
            require(check['status'] != 'na', 'Applicable check cannot be bypassed: ' + name)
        if check['status'] == 'pass':
            require(bool(ids) and record['inspection_level'] != 'text', 'Image check cannot pass without image inspection: ' + name)
    if record['pixel_copy_required']:
        require(record['asset_kind'] == 'character' and record['stage'] in {'five_view', 'seven_view'}, 'Pixel-copy gate only applies to character wardrobe boards')
        pixel = record['pixel_copy']
        fields(pixel, ('source_image_id', 'target_image_id', 'regions'), 'pixel evidence')
        require(pixel['source_image_id'] in images and pixel['target_image_id'] in images, 'Pixel source/target evidence missing')
        require(pixel['source_image_id'] != pixel['target_image_id'], 'Pixel source and target must be separate evidence entries')
        regions = array(pixel['regions'], 'pixel regions')
        require(len(regions) == (2 if record['stage'] == 'five_view' else 3), 'Face-region count does not match board layout')
        if record['checks']['pixel_identity_copy']['status'] == 'pass':
            from PIL import Image
            with Image.open(image_paths[pixel['source_image_id']]) as src, Image.open(image_paths[pixel['target_image_id']]) as dst:
                src.load(); dst.load()
                require(src.mode == dst.mode and src.size == dst.size, 'Pixel-copy images have different mode/size')
                board_dimensions(record['stage'], src.size)
                for box in region_boxes(regions, src.size, 2 if record['stage'] == 'five_view' else 3, record['stage']):
                    require(src.crop(box).tobytes() == dst.crop(box).tobytes(), 'Face region pixels differ from identity master')
    else:
        require(record['pixel_copy'] is None, 'Unexpected pixel-copy evidence on a non-copy task')
    if record['inspection_level'] == 'text':
        require(not record['passed'], 'Text-only record cannot claim an image pass')
    if record['passed']:
        require(record['inspection_level'] in {'image', 'video'} and bool(images), 'Image evidence required for passed record')
        require(record['text_status'] == 'pass', 'Text checks must pass before image pass')
        require(all(record['checks'][name]['status'] == 'pass' for name in applicable), 'Unresolved applicable quality checks')
        if 'visual_review' in record:
            require(record['asset_kind'] == 'character' and record['stage'] == 'five_view',
                    '五格逐项实审仅用于单人五视图')
            digest = record['visual_review']['sha256']
            require(digest in {img['sha256'] for img in images.values()}, '实审哈希未指向实际图像')
            _formal_review(record, dict(record, final_image={'sha256': digest}))
    require(record['media_status'] in {'MEDIA_CONTINUITY_UNVERIFIED', 'MEDIA_CONTINUITY_VERIFIED'}, 'Unknown media status')
    if record['media_status'] == 'MEDIA_CONTINUITY_VERIFIED':
        require(record['inspection_level'] == 'video' and bool(videos) and record['passed'], 'Video continuity cannot be claimed from still images')
    return {'asset_id': record['asset_id'], 'record_status': 'RECORD_VALID', 'image_passed': record['passed'], 'media_status': record['media_status']}

def asset_background_mode(asset):
    mode = asset.get('background_mode', 'solid')
    require(mode in ('solid', 'rgba'), 'Unknown background_mode')
    if mode == 'rgba':
        require(text(asset.get('transparency_purpose')), 'Explicit transparency_purpose required for RGBA')
    return mode


def validate_manifest(record, base):
    required = ('schema_version', 'project_id', 'project', 'visual_bible_version', 'style', 'characters', 'costumes', 'references', 'cast_review', 'assets', 'extras', 'scenes', 'opening_references', 'pending_confirmations')
    fields(record, required, 'manifest')
    strict = record.get('review_protocol') == PROTOCOL
    require('review_protocol' not in record or strict, '未知实审协议')
    require(record['schema_version'] == VERSION, 'Legacy manifest: preserve original and migrate explicitly')
    require(all(text(record[k]) for k in ('project_id', 'project', 'visual_bible_version')), 'Manifest identifiers required')
    style = record['style']
    fields(style, ('medium', 'confirmed', 'confirmation_basis', 'aesthetic_statement'), 'project style')
    require(style['medium'] in {'live_action', '3d', '2d'} and type(style['confirmed']) is bool and text(style['aesthetic_statement']), 'Invalid project style')
    if style['confirmed']:
        require(text(style['confirmation_basis']), 'Style confirmation needs an existing user instruction/confirmation basis')
    chars = unique_rows(record['characters'], 'character_id', 'characters')
    costumes = unique_rows(record['costumes'], 'costume_id', 'costumes')
    refs = unique_rows(record['references'], 'reference_id', 'references')
    assets = unique_rows(record['assets'], 'asset_id', 'assets')
    for name in ('extras', 'scenes', 'opening_references', 'pending_confirmations'):
        array(record[name], name)
    review = record['cast_review']
    fields(review, ('status', 'note', 'intentional_similarity'), 'cast review')
    require(review['status'] in {'pending', 'pass', 'fail'} and text(review['note']), 'Invalid cast review')
    exceptions = array(review['intentional_similarity'], 'similarity exceptions')
    for ex in exceptions:
        fields(ex, ('character_ids', 'reason', 'source_evidence'), 'similarity exception')
        require(len(ex['character_ids']) >= 2 and all(i in chars for i in ex['character_ids']) and text(ex['reason']) and bool(ex['source_evidence']), 'Similarity exception lacks known people/explicit basis')
    locks = {}
    for cid, char in chars.items():
        fields(char, ('story_character_id', 'canonical_name', 'identity_id', 'age_stage', 'identity_version', 'hair_versions', 'role_tier', 'source_evidence', 'face_design', 'body_design', 'wardrobe_signature', 'distinguishing_from', 'identity_link_reason', 'identity_status', 'identity_master', 'approval_basis'), 'character ' + cid)
        require(all(text(char[k]) for k in ('story_character_id', 'canonical_name', 'identity_id', 'age_stage', 'identity_version', 'body_design', 'wardrobe_signature')), 'Incomplete character identity/design: ' + cid)
        require(bool(char['source_evidence']) and bool(char['hair_versions']), 'Character source/hair version required: ' + cid)
        fields(char['face_design'], ('shape', 'bone_structure', 'eyes_brows', 'nose_mouth', 'age_texture', 'stable_features'), 'face design')
        require(all(text(char['face_design'][k]) for k in ('shape', 'bone_structure', 'eyes_brows', 'nose_mouth', 'age_texture')) and bool(char['face_design']['stable_features']), 'Face design is incomplete')
        for diff in char['distinguishing_from']:
            require(diff.get('character_id') in chars and diff['character_id'] != cid and text(diff.get('differences')), 'Invalid cast comparison target')
        if char['identity_status'] == 'approved':
            require(text(char['approval_basis']) and char['identity_master'] is not None, 'Approved identity needs real master and selection basis')
            fields(char['identity_master'], ('hair_version', 'face_regions'), 'identity master')
            require(char['identity_master']['hair_version'] in char['hair_versions'], 'Identity master has an unknown hair version')
            master_layout = char['identity_master'].get('board_layout', 'seven_view')
            require(master_layout in {'five_view', 'seven_view'}, 'Unknown identity master board layout')
            master_path = verify_file(char['identity_master'], base, image=True)
            from PIL import Image
            with Image.open(master_path) as im:
                if master_layout == 'five_view':
                    board_dimensions(master_layout, im.size)
                region_boxes(char['identity_master']['face_regions'], im.size, 2 if master_layout == 'five_view' else 3, master_layout)
                if strict and master_layout == 'five_view':
                    master = char['identity_master']
                    _checked(check_face_windows, master, im.size, region_boxes)
                    key = (char['story_character_id'], char['identity_id'], char['age_stage'], master['hair_version'])
                    lock = (char['identity_version'], master['sha256'], master['face_regions'])
                    require(locks.setdefault(key, lock) == lock, f'{cid} 同人同龄同发型的锁脸母版发生漂移')
        else:
            require(char['identity_status'] == 'draft', 'Unknown identity status')
    values = list(chars.values())
    for i, a in enumerate(values):
        for b in values[i + 1:]:
            if a['identity_id'] == b['identity_id'] and a['story_character_id'] != b['story_character_id']:
                require(text(a['identity_link_reason']) and text(b['identity_link_reason']), 'Different story roles share one identity without an intentional mapping')
    for costume in costumes.values():
        fields(costume, ('canonical_name', 'identity_id', 'age_stage', 'identity_version', 'hair_version', 'design', 'source_evidence', 'status', 'approval_basis'), 'costume')
        require(any(c['identity_id'] == costume['identity_id'] and c['age_stage'] == costume['age_stage'] and c['identity_version'] == costume['identity_version'] and costume['hair_version'] in c['hair_versions'] for c in values), 'Costume identity/age/hair/version has no matching character')
        names = ('silhouette', 'proportion', 'layers', 'colors', 'materials', 'focal_point', 'shoes_accessories', 'wear', 'occasion', 'grooming')
        fields(costume['design'], names, 'costume design')
        require(all(text(costume['design'][k]) for k in names), 'Costume has unresolved empty design decisions')
        if strict and costume['status'] == 'approved':
            require(len({normalized(costume['design'][k]) for k in names}) >= len(names) // 2,
                    '造型设计的不同维度重复套用同一句话')
        require(costume['status'] in {'draft', 'approved'}, 'Unknown costume status')
        if costume['status'] == 'approved':
            require(text(costume['approval_basis']), 'Costume selection basis missing')
    names = set()
    final_count = 0
    pixel_warnings = []
    exported_dirs = {}
    prior_notes, prior_views = {}, {}
    for aid, asset in assets.items():
        background_mode = asset_background_mode(asset)
        fields(asset, ('canonical_name', 'asset_kind', 'stage', 'bindings', 'reference_ids', 'pixel_copy_required', 'status', 'export_name', 'quality_record', 'approval_basis', 'final_image'), 'asset ' + aid)
        require(asset['asset_kind'] in KINDS and asset['stage'] in STAGES and asset['status'] in STATES, 'Unknown asset type/stage/status')
        require(type(asset['pixel_copy_required']) is bool, 'Asset pixel-copy flag must be boolean')
        if asset['pixel_copy_required']:
            require(asset['asset_kind'] == 'character' and asset['stage'] in {'five_view', 'seven_view'}, 'Unexpected asset pixel-copy flag')
        prefix = '角色-' if asset['asset_kind'] in {'character', 'extras', 'animal'} else '道具-' if asset['asset_kind'] == 'prop' else '场景-'
        require(text(asset['canonical_name']) and not re.search(r'[A-Za-z][A-Za-z0-9_-]*$', asset['canonical_name'].strip()),
                'ASSET_ENGLISH_SUFFIX_FORBIDDEN: ' + aid)
        expected = prefix + asset['canonical_name'] + '.png'
        require(asset['export_name'] == expected and not re.search(r'[\\/:*?"<>|\x00-\x1f]', expected), 'Authoritative export name changed or unsafe: ' + aid)
        require(expected.casefold() not in names, 'Windows filename collision: ' + expected)
        names.add(expected.casefold())
        bindings = array(asset['bindings'], 'asset bindings')
        if asset['asset_kind'] in {'character', 'extras'}:
            require(bool(bindings), 'People asset lacks explicit identity bindings')
        if asset['asset_kind'] in {'scene', 'prop', 'animal'}:
            require(not bindings, 'Scene/prop/animal has unexpected people bindings')
        if asset['asset_kind'] == 'animal':
            require(asset['stage'] == 'animal', '动物资产单独实审，不能进入单人五视图')
        for binding in bindings:
            fields(binding, BINDING_KEYS, 'asset identity binding')
            require(binding['character_id'] in chars, 'Unknown bound character')
            char = chars[binding['character_id']]
            require(all(binding[k] == char[k] for k in ('identity_id', 'age_stage', 'identity_version')) and binding['hair_version'] in char['hair_versions'], 'Character identity/age/version/hair binding mismatch')
            if binding['costume_id'] is not None:
                require(binding['costume_id'] in costumes, 'Unknown costume')
                costume = costumes[binding['costume_id']]
                require(all(costume[k] == binding[k] for k in ('identity_id', 'age_stage', 'identity_version', 'hair_version')), 'Cross-person or wrong-version costume binding')
            if asset['status'] in READY and asset['stage'] in {'five_view', 'seven_view', 'opening_reference'}:
                require(char['identity_status'] == 'approved', 'Formal generation requires a selected identity master')
                require(char['identity_master']['hair_version'] == binding['hair_version'], 'Formal generation uses a different-hair identity master')
                if asset['stage'] in {'five_view', 'seven_view'}:
                    require(char['identity_master'].get('board_layout', 'seven_view') == asset['stage'], 'Identity master layout differs from asset; explicitly migrate and review first')
                require(binding['costume_id'] is not None and costumes[binding['costume_id']]['status'] == 'approved', 'Formal generation requires a decided costume')
        for rid in array(asset['reference_ids'], 'asset references'):
            require(rid in refs, 'Unknown reference: ' + str(rid))
            ref = refs[rid]
            fields(ref, ('role', 'path', 'identity_id', 'age_stage', 'identity_version', 'hair_version', 'contains_face', 'face_policy', 'scope_note'), 'reference')
            require(ref['role'] in {'identity', 'costume', 'style', 'layout', 'relation', 'scene', 'opening'} and text(ref['scope_note']), 'Invalid reference scope')
            if ref['role'] == 'identity':
                require(any(all(ref[k] == b[k] for k in ('identity_id', 'age_stage', 'identity_version', 'hair_version')) for b in bindings), 'Foreign/wrong-age/wrong-hair identity reference leaked into task')
                require(ref['face_policy'] == 'identity_only', 'Identity reference has invalid face policy')
            elif ref['role'] in {'costume', 'style', 'layout'} and ref['contains_face']:
                require(ref['face_policy'] == 'excluded', 'Unexcluded foreign face in clothing/style/layout reference')
            elif ref['role'] == 'relation':
                own = {b['identity_id'] for b in bindings}
                known_relation = ref['identity_id'] in own or any(any(chars[c]['identity_id'] == ref['identity_id'] for c in ex['character_ids']) and any(b['character_id'] in ex['character_ids'] for b in bindings) for ex in exceptions)
                require(known_relation, 'Relation reference lacks recorded identity/kinship basis')
            if asset['status'] in READY:
                require(resolved(ref['path'], base).is_file(), 'Actual reference file missing: ' + rid)
        if asset['status'] in READY:
            require(style['confirmed'], 'Generation claimed before medium/style confirmation')
        if asset['status'] in FINAL:
            require(text(asset['approval_basis']) and text(asset['quality_record']) and asset['final_image'] is not None, 'Approved/exported asset lacks selection or quality evidence')
            from image_pixel_review import inspect_png
            final_path = verify_file(asset['final_image'], base)
            pixels = inspect_png(final_path, allow_rgba_panels=background_mode == 'rgba')
            require(pixels['sha256'] == asset['final_image']['sha256'], f'Final image changed during review: {aid}')
            require(not pixels['errors'], f"{aid}: {', '.join(pixels['errors'])}")
            if pixels['warnings']:
                pixel_warnings.append(dict(asset_id=aid, warnings=pixels['warnings']))
            if asset['asset_kind'] == 'character':
                board_dimensions(asset['stage'], pixels['size'])
            require(final_path.name == expected, 'Final file name differs from canonical export name')
            qpath = resolved(asset['quality_record'], base)
            quality = load(qpath)
            validate_quality(quality, qpath.parent)
            require(quality['project_id'] == record['project_id'] and quality['asset_id'] == aid and quality['asset_kind'] == asset['asset_kind'] and quality['stage'] == asset['stage'], 'Quality record target mismatch')
            require(quality['bindings'] == bindings and quality['reference_ids'] == asset['reference_ids'], 'Quality record is for different identity/costume/reference inputs')
            require(quality['pixel_copy_required'] == asset['pixel_copy_required'], 'Quality record bypasses the asset pixel-copy requirement')
            require(quality['passed'], 'Pending/failed image review cannot be released')
            if strict:
                notes = _formal_review(quality, asset)
                require(prior_notes.setdefault(notes, aid) == aid, f'{aid} 与 {prior_notes[notes]} 整套验收评语重复')
                if asset['asset_kind'] == 'character':
                    views = _checked(validate_visual_review, quality['visual_review'], asset['final_image']['sha256'])
                    require(prior_views.setdefault(views, aid) == aid, f'{aid} 与 {prior_views[views]} 整套画面观察重复')
            require(any(resolved(i['path'], qpath.parent).resolve() == final_path.resolve() and i['sha256'] == asset['final_image']['sha256'] for i in quality['images']), 'Final image is absent from actual review evidence')
            if bindings:
                require(review['status'] == 'pass', 'People assets require a recorded project cast comparison')
            if asset['asset_kind'] == 'character':
                require(len(bindings) == 1, 'Single-character board must bind exactly one identity')
                master = chars[bindings[0]['character_id']]['identity_master']
                if quality['pixel_copy_required'] or asset['final_image']['sha256'] != master['sha256']:
                    _verify_lock(quality, master, asset, qpath, final_path)
            if asset['status'] == 'exported':
                exported_dirs.setdefault(final_path.parent.resolve(), set()).add(final_path.name.casefold())
            final_count += 1
    for directory, filenames in exported_dirs.items():
        entries = list(directory.iterdir())
        require(all(p.is_file() and p.suffix.lower() == '.png' for p in entries), 'Export directory must be flat and image-only')
        require({p.name.casefold() for p in entries} == filenames, 'Unregistered or missing files in export directory')
    return {'project_id': record['project_id'], 'record_status': 'RECORD_VALID', 'assets': len(assets),
            'released_assets_checked': final_count, 'pixel_warnings': pixel_warnings}

def check_package_cast(manifest, folder, *, require_approved, manifest_base=None,
                       manifest_path=None, receipts_path=None, work_dir=None):
    scripts = Path(__file__).resolve().parents[2] / 'humanoid-one-click' / 'scripts'
    require((scripts / 'text_handoff.py').is_file(), '文字包验签需要同版一键工作流')
    sys.path.insert(0, str(scripts))
    import text_handoff
    folder = folder.absolute()
    receipt = text_handoff.check_files(folder, for_production=True)
    coverage = folder / 'state' / 'cast_coverage.json'
    require(coverage.is_file(), '此文字包缺逐镜出镜身份；先回原剧本补录并重新冻结')
    strict = receipt['schema'] == 'humanoid-text-handoff/v12'
    queue = text_handoff.load(folder / text_handoff.QUEUE)
    if strict and require_approved:
        from release_audit import reviewed_queue, audit_production, production_root
        require(manifest_path is not None, 'V12 实审需指定清单路径')
        receipts_path = receipts_path or production_root(manifest_path, receipts_path, work_dir) / 'receipts'
        queue = reviewed_queue(folder, manifest_path, receipts_path, work_dir=work_dir)
    elif strict and manifest_path is not None:
        from release_audit import production_root
        from casting_pilot import verify_pilot
        root = production_root(manifest_path, receipts_path, work_dir)
        if (root / 'pilot/approval.json').is_file():
            queue = verify_pilot(queue, load(folder / text_handoff.CONFIG), root,
                                 manifest_path=manifest_path, final=False)
    result = validate_cast_images(manifest, text_handoff.load(coverage), queue,
                                  require_approved=require_approved, manifest_base=manifest_base,
                                  current_casting=receipt["schema"] in text_handoff.FEATURED_SCHEMAS,
                                  strict_review=strict)
    if strict and require_approved:
        result['execution_receipts'] = audit_production(queue, load(folder / text_handoff.CONFIG),
                                                       manifest_path, receipts_path)
    return result


def check_prompt_batch_release(args, manifest):
    """Use the actual selected casting direction for standalone V12 approval."""
    from casting_pilot import read_inputs, verify_pilot
    queue, config = read_inputs(argparse.Namespace(batch=args.prompt_batch, config=args.config,
                                                  work_dir=args.work_dir))
    strict = config.get('handoff_version') == 12
    require(strict or (manifest.get('review_protocol') != PROTOCOL and args.work_dir is None),
            'V12 独立生图须提供同版配置和试样工作目录')
    if strict:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'humanoid-one-click' / 'scripts'))
        from release_audit import production_root, audit_production
        from featured_casting import validate_casting_v12
        require(manifest.get('review_protocol') == PROTOCOL, 'V12 独立生图需启用五项实审')
        handoff = args.prompt_batch.parent.parent / 'handoff.json'
        require(args.prompt_batch.parent.name != 'state' or not handoff.is_file(),
                '冻结包使用 --text-package 验签，不能按独立制图采用')
        root = production_root(args.manifest, args.receipts, args.work_dir)
        queue = verify_pilot(queue, config, root, manifest_path=args.manifest)
        validate_casting_v12(config, queue)
    results = [check_standalone_batch(manifest, queue, args.manifest.parent)]
    if strict:
        results.append(audit_production(queue, config, args.manifest, args.receipts or root / 'receipts'))
    elif args.receipts:
        from submission_checks import verify_execution_receipts
        results.append(verify_execution_receipts(queue, args.receipts, require_all_derived=True,
                                                 manifest_path=args.manifest))
    return results

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--quality', type=Path, action='append', default=[])
    selected = parser.add_mutually_exclusive_group()
    selected.add_argument('--text-package', type=Path, help='签收逐镜故事身份并对到采用清单')
    selected.add_argument('--prompt-batch', type=Path, help='独立生图正式采用时，用导演实际送模队列核对所选状态的实图')
    parser.add_argument('--before-generation', action='store_true', help='核对入队清单，允许有待生成的角色')
    parser.add_argument('--work-dir', type=Path, help='V12 试样和生产状态目录')
    parser.add_argument('--config', type=Path, help='独立生图配置，默认使用队列旁的 project_config.json')
    parser.add_argument('--receipts', type=Path, help='核对实际 API/工具生图回执（run-result.json 或目录），拦截 depends_on 衍生图误走纯文生图 T2I')
    args = parser.parse_args(argv)
    if not args.manifest and not args.quality:
        parser.error('Provide --manifest and/or --quality')
    if ((args.text_package or args.prompt_batch) and not args.manifest) or (args.before_generation and not args.text_package):
        parser.error('--text-package / --prompt-batch 需要 --manifest；--before-generation 需要 --text-package')
    if args.receipts and not (args.text_package or args.prompt_batch):
        parser.error('--receipts 需配合 --text-package 或 --prompt-batch 提供导演依赖队列')
    if args.work_dir and not (args.text_package or args.prompt_batch):
        parser.error('--work-dir 需配合 --text-package 或 --prompt-batch')
    if args.config and not args.prompt_batch:
        parser.error('--config 仅配合 --prompt-batch 使用')
    try:
        results = []
        if args.manifest:
            manifest = load(args.manifest)
            results.append(validate_manifest(manifest, args.manifest.parent))
            if args.text_package:
                results.append(check_package_cast(manifest, args.text_package, require_approved=not args.before_generation,
                                                  manifest_base=args.manifest.parent, manifest_path=args.manifest,
                                                  receipts_path=args.receipts, work_dir=args.work_dir))
                schema = load(args.text_package / 'handoff.json')['schema']
                if args.receipts and schema != 'humanoid-text-handoff/v12':
                    from submission_checks import verify_execution_receipts
                    pkg_queue = load(args.text_package.absolute() / 'state' / 'base_image_prompt_batch.json')
                    results.append(verify_execution_receipts(pkg_queue, args.receipts,
                                                             manifest_path=args.manifest if schema == 'humanoid-text-handoff/v11' else None,
                                                             require_all_derived=not args.before_generation))
            if args.prompt_batch:
                results.extend(check_prompt_batch_release(args, manifest))
        for path in args.quality:
            results.append(validate_quality(load(path), path.parent))
        print(json.dumps({'status': 'RECORD_VALID', 'results': results, 'scope': 'Recorded invariants/files only; no automatic aesthetic or video-continuity judgment'}, ensure_ascii=False, indent=2))
        return 0
    except (RecordError, OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        print(json.dumps({'status': 'INVALID', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
