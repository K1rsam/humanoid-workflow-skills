#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import build_postfix_entity_tag_delivery_v2_19_7 as builder


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    zip_path = Path(sys.argv[2]).resolve()
    manifest = json.loads(read(root / "manifest.json"))
    dictionary = json.loads(read(root / "entity_dictionary.json"))
    source = root.parent / manifest["source_project"]
    characters = dictionary["characters"]
    scenes = dictionary["scenes"]
    errors: list[str] = []

    if manifest.get("episode_count") != 50 or manifest.get("card_count") != 165:
        errors.append("MANIFEST_COUNTS")
    compact_cards = list(root.glob("episodes/EP*/[0-9]*.md"))
    if len(compact_cards) != 165:
        errors.append(f"CARD_COUNT:{len(compact_cards)}")

    dialogue_ch_tags = 0
    rendered_text_tags = 0
    postfix_ch_tags = 0
    postfix_sc_tags = 0
    untagged_non_dialogue_characters = 0
    untagged_non_dialogue_scenes = 0

    character_union = "|".join(re.escape(name) for name in characters)
    character_tokenizer = re.compile(character_union)
    scene_tokenizer = re.compile("|".join(re.escape(name) for name in scenes))
    direct_speaker_tag = re.compile(
        rf"(?:OV|VO|OS)?(?:{character_union})@\[[^\]]+CH\](?:OV|VO|OS)?(?:（[^）\n]*）)?[：:]"
    )

    for meta in manifest["cards"]:
        sid = meta["segment_id"]
        compact_path = root / "episodes" / meta["episode"] / f"{sid}.md"
        formal_path = source / meta["formal_card"]
        if not compact_path.exists() or not formal_path.exists():
            errors.append(f"MISSING:{sid}")
            continue

        compact = read(compact_path)
        formal = read(formal_path)
        if builder.COPY_MARKER not in compact or builder.EXEC_MARKER not in formal:
            errors.append(f"MARKER:{sid}")
            continue
        tagged_after = compact.split(builder.COPY_MARKER, 1)[1].strip()
        standalone = " ".join(f"{name}@[{name}SC]" for name in meta["scenes"])
        tagged_body = tagged_after[len(standalone):].strip() if standalone else tagged_after

        audit, direct = formal.split(builder.EXEC_MARKER, 1)
        direct = direct.strip()
        original_body = re.sub(rf"(?m)^{re.escape(sid)}\s*\n", "", direct, count=1)
        original_body, prefix_count = builder.PREFIX_RE.subn("", original_body, count=1)
        original_body = original_body.strip()
        if prefix_count != 1:
            errors.append(f"PREFIX:{sid}")
            continue

        expected = builder.tag_body(original_body, characters, scenes)
        if tagged_body != expected:
            errors.append(f"TRANSFORM_MISMATCH:{sid}")
        if builder.ASSET_TAG_RE.sub("", tagged_body) != builder.ASSET_TAG_RE.sub("", original_body):
            errors.append(f"TEXT_CHANGED:{sid}")
        if builder.tag_body(tagged_body, characters, scenes) != tagged_body:
            errors.append(f"NONIDEMPOTENT:{sid}")

        dialogue_ch_tags += len(direct_speaker_tag.findall(tagged_body))
        rendered_text_tags += sum(
            len(builder.ASSET_TAG_RE.findall(match.group(0)))
            for match in re.finditer(r"【[^】]*】", tagged_body)
        )
        postfix_ch_tags += len(re.findall(r"([^@\[\]\s，。；：、]+)@\[\1CH\]", tagged_body))
        postfix_sc_tags += len(re.findall(r"([^@\[\]\s，。；：、]+)@\[\1SC\]", tagged_body))

        # Independently verify every unprotected entity occurrence in the
        # original line receives a postfix tag in the expected transformed line.
        for original_line, tagged_line in zip(original_body.splitlines(), tagged_body.splitlines(), strict=True):
            spans = builder.dialogue_spans(original_line, characters)
            cursor = 0
            plain_parts: list[str] = []
            for start, end in spans:
                plain_parts.append(original_line[cursor:start])
                cursor = end
            plain_parts.append(original_line[cursor:])
            character_counts: Counter[str] = Counter()
            scene_counts: Counter[str] = Counter()
            for part in plain_parts:
                plain = builder.ASSET_TAG_RE.sub("", part)
                character_counts.update(match.group(0) for match in character_tokenizer.finditer(plain))
                scene_counts.update(match.group(0) for match in scene_tokenizer.finditer(plain))
            for name, count in character_counts.items():
                tagged_count = len(re.findall(re.escape(name) + re.escape(f"@[{name}CH]"), tagged_line))
                if tagged_count < count:
                    untagged_non_dialogue_characters += count - tagged_count
            for name, count in scene_counts.items():
                tagged_count = len(re.findall(re.escape(name) + re.escape(f"@[{name}SC]"), tagged_line))
                if tagged_count < count:
                    untagged_non_dialogue_scenes += count - tagged_count

        if "无已确认CH资产" in compact:
            errors.append(f"OLD_CH_PLACEHOLDER:{sid}")
        expected_header = "人物：" + ("、".join(f"{name}@[{name}CH]" for name in meta["characters"]) or "无")
        if expected_header not in compact:
            errors.append(f"CHARACTER_HEADER:{sid}")
        expected_scene_header = "场景：" + ("、".join(f"{name}@[{name}SC]" for name in meta["scenes"]) or "无")
        if expected_scene_header not in compact:
            errors.append(f"SCENE_HEADER:{sid}")

    if dialogue_ch_tags:
        errors.append(f"DIALOGUE_SPEAKER_TAGGED:{dialogue_ch_tags}")
    if rendered_text_tags:
        errors.append(f"RENDERED_TEXT_TAGGED:{rendered_text_tags}")
    if untagged_non_dialogue_characters:
        errors.append(f"UNTAGGED_NON_DIALOGUE_CHARACTER:{untagged_non_dialogue_characters}")
    if untagged_non_dialogue_scenes:
        errors.append(f"UNTAGGED_NON_DIALOGUE_SCENE:{untagged_non_dialogue_scenes}")
    if postfix_ch_tags == 0 or postfix_sc_tags == 0:
        errors.append("POSTFIX_TAGS_MISSING")

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad:
                errors.append(f"ZIP_CORRUPT:{bad}")
            disk_files = [path for path in root.rglob("*") if path.is_file()]
            if len(zf.namelist()) != len(disk_files):
                errors.append(f"ZIP_ENTRY_COUNT:{len(zf.namelist())}/{len(disk_files)}")
    except zipfile.BadZipFile:
        errors.append("ZIP_BAD")

    result = {
        "status": "PASS" if not errors else "FAIL",
        "episodes": manifest.get("episode_count"),
        "cards": manifest.get("card_count"),
        "character_dictionary_size": len(characters),
        "scene_dictionary_size": len(scenes),
        "postfix_ch_tags": postfix_ch_tags,
        "postfix_sc_tags": postfix_sc_tags,
        "dialogue_speaker_tags": dialogue_ch_tags,
        "rendered_text_tags": rendered_text_tags,
        "untagged_non_dialogue_characters": untagged_non_dialogue_characters,
        "untagged_non_dialogue_scenes": untagged_non_dialogue_scenes,
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
