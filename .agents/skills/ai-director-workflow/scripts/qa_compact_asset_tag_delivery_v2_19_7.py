#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path


EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
COPY_MARKER = "【以下为图2格式复制正文】"
ASSET_RE = re.compile(r"@\[([^\]]+?)(SC|CH|PR|SE)\]")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    zip_path = Path(sys.argv[2]).resolve()
    manifest = json.loads(read(root / "manifest.json"))
    source = root.parent / manifest["source_project"]
    registry = json.loads(read(root / "qa" / "asset_registry_v2_19_7.json"))
    allowed = {f"@[{item['handle']}]" for item in registry.get("asset_registry", [])}

    errors: list[str] = []
    compact_cards = sorted(root.glob("episodes/EP*/[0-9]*.md"))
    if len(compact_cards) != 165:
        errors.append(f"CARD_COUNT:{len(compact_cards)}")
    if manifest.get("episode_count") != 50 or manifest.get("card_count") != 165:
        errors.append("MANIFEST_COUNTS")

    cards_with_scene_assets = 0
    cards_without_scene_assets = 0
    for meta in manifest.get("cards", []):
        segment_id = meta["segment_id"]
        episode = meta["episode"]
        compact_path = root / "episodes" / episode / f"{segment_id}.md"
        formal_path = source / meta["formal_card"]
        if not compact_path.exists() or not formal_path.exists():
            errors.append(f"MISSING:{segment_id}")
            continue

        compact = read(compact_path)
        formal = read(formal_path)
        if COPY_MARKER not in compact or EXEC_MARKER not in formal:
            errors.append(f"MARKER:{segment_id}")
            continue
        if "【剧本核对区" in compact or "分镜原文映射" in compact or "前缀：" in compact:
            errors.append(f"NONCOMPACT_SECTION:{segment_id}")
        if f"片段：{segment_id}" not in compact:
            errors.append(f"SEGMENT_LABEL:{segment_id}")
        if "画幅：9:16" not in compact:
            errors.append(f"ASPECT:{segment_id}")
        if f"抽卡时长：{meta['draw_duration_seconds']}秒" not in compact:
            errors.append(f"DURATION:{segment_id}")

        after_marker = compact.split(COPY_MARKER, 1)[1].strip()
        scene_assets = meta["assets"].get("SC", [])
        if scene_assets:
            cards_with_scene_assets += 1
            standalone = " ".join(scene_assets)
            if not after_marker.startswith(standalone):
                errors.append(f"SCENE_HANDLE_LINE:{segment_id}")
            compact_body = after_marker[len(standalone):].strip()
        else:
            cards_without_scene_assets += 1
            compact_body = after_marker

        direct = formal.split(EXEC_MARKER, 1)[1].strip()
        direct = re.sub(rf"(?m)^{re.escape(segment_id)}\s*\n", "", direct, count=1)
        expected_body, count = re.subn(r"(?m)^前缀：.*(?:\n|$)", "", direct, count=1)
        if count != 1 or compact_body != expected_body.strip():
            errors.append(f"BODY_MISMATCH:{segment_id}")

        actual_handles = unique([f"@[{name}{typ}]" for name, typ in ASSET_RE.findall(compact_body)])
        expected_handles = unique(sum((meta["assets"].get(t, []) for t in ("SC", "CH", "PR", "SE")), []))
        if actual_handles != expected_handles:
            errors.append(f"ASSET_LIST_MISMATCH:{segment_id}")
        if any(handle not in allowed for handle in actual_handles):
            errors.append(f"UNCONFIRMED_ASSET:{segment_id}")
        if re.search(r"【(?:字幕|屏幕文字|手机内容|屏幕内容|UI文字)[：:][^】]*@\[[^】]*】", compact_body):
            errors.append(f"RENDERED_TEXT_TAGGED:{segment_id}")
        if any(meta["assets"].get(t) for t in ("CH", "PR", "SE")):
            errors.append(f"UNEXPECTED_NONSC_ASSET:{segment_id}")

    if len(list((root / "qa" / "asset_binding_reports").glob("*.json"))) != 165:
        errors.append("REPORT_COUNT")

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad:
                errors.append(f"ZIP_CORRUPT:{bad}")
            names = zf.namelist()
            disk_files = [p for p in root.rglob("*") if p.is_file()]
            if len(names) != len(disk_files):
                errors.append(f"ZIP_ENTRY_COUNT:{len(names)}/{len(disk_files)}")
            if any("_tmp/" in name or name.endswith(".raw.md") or "__pycache__" in name for name in names):
                errors.append("ZIP_FORBIDDEN_ENTRY")
    except zipfile.BadZipFile:
        errors.append("ZIP_BAD")

    result = {
        "status": "PASS" if not errors else "FAIL",
        "episodes": manifest.get("episode_count"),
        "cards": manifest.get("card_count"),
        "cards_with_scene_assets": cards_with_scene_assets,
        "cards_without_scene_assets": cards_without_scene_assets,
        "confirmed_asset_types": ["SC"],
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
