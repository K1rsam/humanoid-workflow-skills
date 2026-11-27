#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

import finalize_seedance_prompt as finalizer


EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
AUDIT_MARKER = "【剧本核对区｜不参与抽卡】"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    zip_path = Path(sys.argv[2]).resolve()
    errors: list[str] = []

    inventory = read(root / "state" / "asset_inventory_v2_19_8.txt")
    registry = finalizer.parse_inventory(inventory)
    registry_payload = json.loads(read(root / "state" / "asset_registry_v2_19_8.json"))
    surfaces_by_handle = {
        item["handle"]: [item["canonical_name"], *item.get("aliases", [])]
        for item in registry_payload.get("asset_registry", [])
    }
    cards = sorted(root.glob("episodes/EP*/cards/*.md"))
    reports = sorted((root / "state" / "asset_binding_reports").glob("*.json"))
    raw_cards = sorted((root / "_tmp" / "raw_cards").glob("EP*/*.raw.md"))
    if len(cards) != 165:
        errors.append(f"CARD_COUNT:{len(cards)}")
    if len(reports) != 165:
        errors.append(f"REPORT_COUNT:{len(reports)}")
    if len(raw_cards) != 165:
        errors.append(f"RAW_COUNT:{len(raw_cards)}")

    expected_total = 0
    bound_total = 0
    audit_tags = 0
    dialogue_tags = 0
    rendered_tags = 0
    non_postfix_tags = 0
    text_changes = 0
    character_surfaces = sorted(
        {asset.surface for asset in registry if asset.typ == "CH"},
        key=lambda value: (-len(value), value),
    )
    character_union = "|".join(re.escape(name) for name in character_surfaces)
    tagged_speaker = re.compile(
        rf"(?:OV|VO|OS)?(?:{character_union})@\[[^\]]+CH\](?:OV|VO|OS)?(?:（[^）\n]*）)?[：:]"
    )

    report_by_sid = {path.name.split(".asset_binding_report", 1)[0]: path for path in reports}
    raw_by_sid = {path.name.removesuffix(".raw.md"): path for path in raw_cards}
    for card_path in cards:
        sid = card_path.stem
        card = read(card_path)
        raw = read(raw_by_sid[sid])
        if AUDIT_MARKER not in card or EXEC_MARKER not in card:
            errors.append(f"HYBRID_STRUCTURE:{sid}")
            continue
        if "图2后置标签复制正文" in card or "图2格式复制正文" in card:
            errors.append(f"COMPACT_VIEW:{sid}")
        audit, direct = card.split(EXEC_MARKER, 1)
        raw_audit, raw_direct = raw.split(EXEC_MARKER, 1)
        if audit != raw_audit:
            errors.append(f"AUDIT_CHANGED:{sid}")
        audit_tags += len(finalizer.TAG_RE.findall(audit))
        if "本片段对应原文：" not in audit or "分镜原文映射：" not in audit or not re.search(r"抽卡时长：\d+秒", audit):
            errors.append(f"AUDIT_SCHEMA:{sid}")
        if not re.search(rf"(?m)^{re.escape(sid)}$", direct):
            errors.append(f"SEGMENT_ID:{sid}")
        for required in ("前缀：", "固定场景锚点：", "站位锁定：", "镜头1："):
            if required not in direct:
                errors.append(f"DIRECT_SCHEMA_{required}:{sid}")

        rendered_tags += sum(
            len(finalizer.TAG_RE.findall(match.group(0)))
            for match in finalizer.RENDERED_BLOCK_RE.finditer(direct)
        )
        dialogue_tags += len(tagged_speaker.findall(direct))
        for line in direct.splitlines():
            plain = finalizer.TAG_RE.sub("", line)
            spans = finalizer.dialogue_spans(plain, registry)
            for start, end in spans:
                protected = line
                # A dialogue-safe final file must preserve the untagged protected
                # substring from its plain form. Direct speaker tags are checked
                # above; any remaining handle on a direct dialogue-only line is a
                # contamination signal.
                if finalizer.TAG_RE.search(protected) and start == 0 and end == len(plain):
                    dialogue_tags += 1

        for match in finalizer.TAG_RE.finditer(direct):
            handle = match.group(0)
            matching = [asset for asset in registry if handle == f"@[{asset.handle}]"]
            if not matching:
                errors.append(f"UNKNOWN_HANDLE:{sid}:{handle}")
                continue
            handle_name = handle[2:-1]
            valid_surfaces = surfaces_by_handle.get(handle_name, [asset.surface for asset in matching])
            if not any(direct[max(0, match.start()-len(surface)):match.start()] == surface for surface in valid_surfaces):
                non_postfix_tags += 1

        expected = finalizer.count_expected(direct, registry)
        bound = finalizer.count_bound(direct, registry)
        expected_total += expected
        bound_total += bound
        if expected != bound:
            errors.append(f"COVERAGE:{sid}:{bound}/{expected}")
        if finalizer.bind_text(direct, registry) != direct:
            errors.append(f"NONIDEMPOTENT:{sid}")
        if finalizer.TAG_RE.sub("", direct) != finalizer.TAG_RE.sub("", raw_direct):
            text_changes += 1

        report = json.loads(read(report_by_sid[sid]))
        if (
            report.get("status") != "PASS"
            or report.get("binding_coverage") != 1.0
            or not report.get("postfix_binding")
            or not report.get("dialogue_protection")
            or not report.get("audit_unchanged")
        ):
            errors.append(f"REPORT:{sid}")

    if audit_tags:
        errors.append(f"AUDIT_TAGS:{audit_tags}")
    if dialogue_tags:
        errors.append(f"DIALOGUE_TAGS:{dialogue_tags}")
    if rendered_tags:
        errors.append(f"RENDERED_TAGS:{rendered_tags}")
    if non_postfix_tags:
        errors.append(f"NON_POSTFIX_TAGS:{non_postfix_tags}")
    if text_changes:
        errors.append(f"TEXT_CHANGED_CARDS:{text_changes}")
    if expected_total != bound_total:
        errors.append(f"TOTAL_COVERAGE:{bound_total}/{expected_total}")

    episode_indexes = list(root.glob("episodes/EP*/02_本集最终Prompt.md"))
    if len(episode_indexes) != 50:
        errors.append(f"EPISODE_INDEX_COUNT:{len(episode_indexes)}")
    if sum(read(path).count(".md)") for path in episode_indexes) != 165:
        errors.append("EPISODE_INDEX_CARD_COUNT")

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad:
                errors.append(f"ZIP_CORRUPT:{bad}")
            names = zf.namelist()
            if any("/_tmp/" in name or name.endswith(".raw.md") or "__pycache__" in name for name in names):
                errors.append("ZIP_RAW_OR_CACHE")
    except zipfile.BadZipFile:
        errors.append("ZIP_BAD")

    result = {
        "status": "PASS" if not errors else "FAIL",
        "cards": len(cards),
        "reports": len(reports),
        "registry_assets": len(registry),
        "expected_occurrences": expected_total,
        "bound_occurrences": bound_total,
        "audit_tags": audit_tags,
        "dialogue_tags": dialogue_tags,
        "rendered_text_tags": rendered_tags,
        "non_postfix_tags": non_postfix_tags,
        "text_changed_cards": text_changes,
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
