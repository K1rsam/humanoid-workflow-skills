#!/usr/bin/env python3
"""Build 12-up visual review sheets, cast anti-lookalike portrait wall, audit PNG/red/text-prop risks, and crop portraits for face-locked repairs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from io import BytesIO
from tempfile import NamedTemporaryFile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TEXT_PROP_HINT = re.compile(
    r"证|单|书|票|契|报|账|牌|信|盒|表|谱|图|册|章|历|合同|协议|支票|通知|报价|名片|匾|招牌|手机|呼机|"
    r"存折|欠条|凭条|凭据|寄存|额度|水单|发票|名册|草图|画册|素描"
)
from check_base_image_prompts import is_single_character
from image_pixel_review import alpha_stats, assess_alpha, decode_png
from validate_records import asset_background_mode


def review_files(source: Path, *, characters_only: bool = False, background_modes=None) -> list[Path]:
    """A manifest lets review read existing PNGs across volumes without staging a flat copy."""
    if source.is_dir():
        return sorted(p for p in source.iterdir() if p.is_file() and
                      (not characters_only or (p.suffix.lower() == ".png" and p.name.startswith("角色-")
                                               and is_single_character(p.stem))))
    manifest = json.loads(source.read_text(encoding="utf-8-sig"))
    if not isinstance(manifest.get("assets"), list):
        raise ValueError("Expected an image V2 asset manifest or directory")
    result = []
    seen = set()
    for row in manifest["assets"]:
        if row.get("status") not in {"approved", "exported"}:
            continue
        if characters_only and (row.get("asset_kind") != "character" or row.get("stage") != "five_view"):
            continue
        name = row["export_name"]
        path = (source.parent / row["final_image"]["path"]).resolve()
        if path.name != name or name.casefold() in seen or path.suffix.lower() != ".png":
            raise ValueError(f"Missing canonical name or duplicate review target: {name}")
        seen.add(name.casefold())
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["final_image"]["sha256"]:
            raise ValueError(f"Image changed after adoption: {name}")
        if background_modes is not None:
            background_modes[path] = asset_background_mode(row)
        result.append(path)
    return sorted(result, key=lambda p: p.name)


def page_identity(paths, hashes, layout, leads=()):
    items = [(p.name, hashes[p], p.name in leads) for p in paths]
    return hashlib.sha256(json.dumps([layout, items], ensure_ascii=False).encode("utf-8")).hexdigest()


def prior_report(out_dir, report_name):
    path = out_dir / report_name
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def reusable_page(path, key, previous):
    row = previous.get(path.name, {})
    return (row.get("input") == key and path.is_file() and
            hashlib.sha256(path.read_bytes()).hexdigest() == row.get("sha256"))


def save_page(canvas, path, quality, key):
    data = BytesIO()
    canvas.save(data, format="JPEG", quality=quality)
    blob = data.getvalue()
    atomic_write(path, blob)
    return {"input": key, "sha256": hashlib.sha256(blob).hexdigest()}


def atomic_write(path, data):
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def finish_report(out_dir, report_name, report, pages, previous, prefix):
    report["pages"] = pages
    # Retire only previously indexed pages whose bytes still match the report.
    for name, entry in previous.items():
        if name in pages or not re.fullmatch(prefix + r"[0-9]+\.(?:jpg|png)", name):
            continue
        f = out_dir / name
        if f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest() == entry.get("sha256"):
            f.unlink()
    atomic_write(out_dir / report_name, json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))


def red_pixel_stats(im: Image.Image) -> tuple[float, float]:
    small = im.convert("RGB").resize((320, 180))
    data = list(small.get_flattened_data()) if hasattr(small, "get_flattened_data") else list(small.getdata())
    total = len(data)
    strong = 0
    vivid = 0
    for r, g, b in data:
        mx = g if g > b else b
        if r >= 130 and (r - g) >= 55 and (r - b) >= 55 and g < r * 0.62 and b < r * 0.62:
            strong += 1
            if r >= 155 and (r - mx) >= 85:
                vivid += 1
    return round(100 * strong / total, 2), round(100 * vivid / total, 2)


def load_font(size: int = 20):
    for candidate in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_sheets(image_dir: Path, out_dir: Path, cols: int = 3, rows: int = 4) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    background_modes = {}
    files = review_files(image_dir, background_modes=background_modes)
    if image_dir.resolve() == out_dir.resolve():
        raise ValueError("Review output must be separate from input images")
    report_before = prior_report(out_dir, "review_sheets_report.json")
    previous = report_before.get("pages", {})
    previous_images = report_before.get("verified_pixels_v2", {})
    previous_alpha = report_before.get("alpha_stats_v1", {})
    verified_pixels = {}
    alpha_by_hash = {}
    pixel_issues = {}
    pages = {}
    file_hashes = {}
    reused = 0
    corrupt = []
    non_16_9 = []
    hashes: dict[str, str] = {}
    duplicates = []
    dims_summary: dict[str, int] = {}
    red_suspects = []
    text_props_need_zoom = []

    for f in files:
        raw = f.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        file_hashes[f] = digest
        if raw[:8] != b"\x89PNG\r\n\x1a\n":
            corrupt.append({"file": f.name, "reason": "not-png-signature"})
            continue
        if digest in hashes:
            duplicates.append([hashes[digest], f.name])
        else:
            hashes[digest] = f.name
        try:
            if digest in previous_images and digest in previous_alpha:
                w, h, sr, vr = previous_images[digest]
                stats = previous_alpha[digest]
            else:
                with decode_png(raw) as im:
                    w, h = im.size
                    sr, vr = red_pixel_stats(im)
                    stats = alpha_stats(im)
            alpha_by_hash[digest] = stats
            review = assess_alpha(stats, background_modes.get(f, "solid"))
            if review["errors"] or review["warnings"]:
                pixel_issues[f.name] = review
            verified_pixels[digest] = [w, h, sr, vr]
            dims_summary[f"{w}x{h}"] = dims_summary.get(f"{w}x{h}", 0) + 1
            if w <= h or abs(9 * w - 16 * h) > 8:
                non_16_9.append({"file": f.name, "size": f"{w}x{h}"})
            if sr >= 0.8 or vr >= 0.2:
                red_suspects.append({"file": f.name, "strong_red_pct": sr, "vivid_red_pct": vr})
        except Exception as exc:
            corrupt.append({"file": f.name, "reason": str(exc)})
            continue

        if f.name.startswith("道具-") and TEXT_PROP_HINT.search(f.stem):
            text_props_need_zoom.append(f.name)

    red_suspects.sort(key=lambda x: (-x["vivid_red_pct"], -x["strong_red_pct"]))

    per_sheet = cols * rows
    tw, th, label_h = 640, 360, 34
    font = load_font(20)
    sheets = []
    for start in range(0, len(files), per_sheet):
        chunk = files[start:start + per_sheet]
        sp = out_dir / f"sheet_{start // per_sheet + 1:02d}.jpg"
        key = page_identity(chunk, file_hashes, ["sheets-v3", cols, rows,
                                                [background_modes.get(p, "solid") for p in chunk]])
        sheets.append(str(sp))
        if reusable_page(sp, key, previous):
            pages[sp.name] = previous[sp.name]
            reused += 1
            continue
        canvas = Image.new("RGB", (cols * tw, rows * (th + label_h)), (240, 240, 240))
        draw = ImageDraw.Draw(canvas)
        for idx, f in enumerate(chunk):
            r, c = divmod(idx, cols)
            x0, y0 = c * tw, r * (th + label_h)
            try:
                with Image.open(f) as im:
                    if alpha_by_hash.get(file_hashes[f], {}).get("hasTransparency"):
                        rgba = im.convert("RGBA")
                        rgb = Image.new("RGB", im.size, (192, 192, 192))
                        rgb.paste(rgba, mask=rgba.getchannel("A"))
                    else:
                        rgb = im.convert("RGB")
                    rgb.thumbnail((tw - 4, th - 4))
                    canvas.paste(rgb, (x0 + 2, y0 + label_h + 2))
                    dim = f"{im.width}x{im.height}"
            except Exception:
                dim = "ERR"
            issue = pixel_issues.get(f.name, {})
            errors = issue.get("errors", [])
            badge = (errors or issue.get("warnings") or [""])[0]
            label = f"[{start + idx + 1:03d}] {badge} {f.stem} ({dim})"
            color = (150, 30, 30) if errors else (120, 77, 0) if badge else (28, 28, 28)
            draw.rectangle([x0, y0, x0 + tw - 1, y0 + label_h - 1], fill=color)
            draw.text((x0 + 6, y0 + 5), label[:48], fill=(255, 255, 255), font=font)
        pages[sp.name] = save_page(canvas, sp, 88, key)

    report = {
        "status": "FAIL" if (not files or corrupt or non_16_9 or duplicates
                             or any(row["errors"] for row in pixel_issues.values())) else "PASS",
        "image_dir": str(image_dir),
        "total_files": len(files),
        "sheets_created": len(sheets) - reused,
        "sheets_reused": reused,
        "sheet_paths": sheets,
        "dims_summary": dims_summary,
        "verified_pixels_v2": verified_pixels,
        "alpha_stats_v1": alpha_by_hash,
        "pixel_issues": pixel_issues,
        "corrupt": corrupt,
        "non_16_9": non_16_9,
        "duplicates": duplicates,
        "red_suspects_top20": red_suspects[:20],
        "red_suspects": red_suspects,
        "text_props_require_zoom_check": text_props_need_zoom,
    }
    finish_report(out_dir, "review_sheets_report.json", report, pages, previous, "sheet_")
    return report


def _selected_boards(image_dir, only):
    paths = review_files(image_dir, characters_only=True)
    if not only:
        return paths
    unknown = set(only) - {label for p in paths for label in (p.name, p.stem)}
    if unknown:
        raise ValueError("Missing single-character PNGs: " + ", ".join(sorted(unknown)))
    return [p for p in paths if p.name in only or p.stem in only]


def _review_board(f: Path, expected_sha: str):
    raw = f.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("Character image changed while building the review sheet")
    return decode_png(raw)


def build_cast_faces(image_dir: Path, out_dir: Path, leads: list[str] | None = None,
                     cols: int = 6, rows: int = 4, *, blind=False, only=None) -> dict:
    """Blind walls suppress the role label, lead highlight, shoulders and file ordering cues."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if image_dir.resolve() == out_dir.resolve():
        raise ValueError("Review output must be separate from input images")
    file_prefix = "blind_faces_" if blind else "cast_faces_"
    report_name = file_prefix + "report.json"
    previous = prior_report(out_dir, report_name).get("pages", {})
    pages = {}
    reused = 0
    errors = []
    lead_tokens = [] if blind else [t.strip() for t in (leads or []) if t.strip()]
    chars = _selected_boards(image_dir, only)
    file_hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in chars}

    def is_lead(path: Path) -> bool:
        return any(tok in path.stem for tok in lead_tokens)

    # Pin leads first on every sheet's first entries (or front of overall list)
    lead_files = [f for f in chars if is_lead(f)]
    other_files = [f for f in chars if not is_lead(f)]
    ordered = sorted(chars, key=file_hashes.get) if blind else lead_files + other_files

    per_sheet = cols * rows
    tw, th, label_h = (480, 210, 30) if blind else (320, 270, 30)
    font = load_font(17)
    sheets = []
    for start in range(0, len(ordered), per_sheet):
        chunk = ordered[start:start + per_sheet]
        sp = out_dir / f"{file_prefix}{start // per_sheet + 1:02d}.jpg"
        key = page_identity(chunk, file_hashes, ["cast-v3", cols, rows, blind, start], {p.name for p in lead_files})
        sheets.append(str(sp))
        if reusable_page(sp, key, previous):
            pages[sp.name] = previous[sp.name]
            reused += 1
            continue
        page_error_count = len(errors)
        canvas = Image.new("RGB", (cols * tw, rows * (th + label_h)), (245, 245, 245))
        draw = ImageDraw.Draw(canvas)
        for idx, f in enumerate(chunk):
            r, c = divmod(idx, cols)
            x0, y0 = c * tw, r * (th + label_h)
            lead_flag = is_lead(f)
            try:
                with _review_board(f, file_hashes[f]) as im:
                    w, h = im.size
                    boxes = [(int(w * 0.67), 0, w, h // 2)]
                    if blind:
                        boxes = [(round(w * .69), y, round(w * .98), y + round(h * .405))
                                 for y in (0, h // 2)]
                    span = tw // len(boxes)
                    for i, box in enumerate(boxes):
                        portrait = im.crop(box).convert("RGB")
                        portrait.thumbnail((span - 6, th - 6))
                        px = x0 + i * span + (span - portrait.width) // 2
                        py = y0 + label_h + (th - portrait.height) // 2
                        canvas.paste(portrait, (px, py))
            except (OSError, ValueError) as exc:
                errors.append({"file": f.name, "reason": str(exc)})
            bar_color = (160, 40, 40) if lead_flag else (34, 34, 34)
            draw.rectangle([x0, y0, x0 + tw - 1, y0 + label_h - 1], fill=bar_color)
            prefix = "★" if lead_flag else ""
            label = f"#{start + idx + 1:03d}" if blind else f"{prefix}{f.stem.removeprefix('角色-')}"[:17]
            draw.text((x0 + 6, y0 + 5), label, fill=(255, 255, 255), font=font)
            if lead_flag:
                draw.rectangle([x0 + 1, y0 + 1, x0 + tw - 2, y0 + th + label_h - 2], outline=(185, 35, 35), width=3)
        entry = save_page(canvas, sp, 90, key)
        if len(errors) == page_error_count:
            pages[sp.name] = entry

    report = {
        "status": "FAIL" if errors or not ordered else "PASS",
        "errors": errors,
        "image_dir": str(image_dir),
        "single_characters_found": len(ordered),
        "leads_pinned": [f.name for f in lead_files],
        "sheets_created": len(sheets) - reused,
        "sheets_reused": reused,
        "sheet_paths": sheets,
    }
    if blind:
        report["key"] = {f"#{n:03d}": {"file": f.name, "sha256": file_hashes[f]}
                         for n, f in enumerate(ordered, 1)}
    finish_report(out_dir, report_name, report, pages, previous, file_prefix)
    return report


def _native_panels(im: Image.Image):
    """Rearrange the five intended panels at native scale. No face detection or pass claim."""
    w, h = im.size
    if abs(w / h - 16 / 9) > .01 or h < 2:
        raise ValueError("Expected a 16:9 five-view board")
    a, b, c = round(2 * w / 9), round(4 * w / 9), round(2 * w / 3)
    rows = [
        [("正脸 · 发际与妆容", (c, 0, w, h // 2)),
         ("45° · 颌线与发束", (c, h // 2, w, h))],
        [("正面 · 领肩与手部", (0, 0, a, h)),
         ("侧面 · 体态与鞋履", (a, 0, b, h)),
         ("背面 · 后发与衣长", (b, 0, c, h))],
    ]
    gap, header = 6, 32
    width = max(c + 2 * gap, 2 * (w - c) + gap)
    sheet = Image.new("RGB", (width, 2 * header + h + h - h // 2 + gap), (26, 35, 48))
    draw, font = ImageDraw.Draw(sheet), load_font(17)
    panels = []
    y = 0
    for row in rows:
        x = 0
        for label, box in row:
            part = im.crop(box)
            tile = Image.new("RGB", (part.width, header), (26, 35, 48))
            ImageDraw.Draw(tile).text((5, 4), label, fill="white", font=font)
            sheet.paste(tile, (x, y))
            if "A" in part.getbands() or "transparency" in part.info:
                rgba = part.convert("RGBA")
                draw.rectangle((x, y + header, x + part.width - 1, y + header + part.height - 1), fill=(192, 192, 192))
                sheet.paste(rgba, (x, y + header), rgba.getchannel("A"))
            else:
                sheet.paste(part.convert("RGB"), (x, y + header))
            panels.append({"label": label, "box": list(box), "origin": [x, y + header]})
            x += part.width + gap
        y += header + max(box[3] - box[1] for _, box in row) + gap
    return sheet, panels


def build_details(image_dir: Path, out_dir: Path, only=None) -> dict:
    """Build one full-resolution PNG per selected character with both portrait angles adjacent."""
    if image_dir.resolve() == out_dir.resolve():
        raise ValueError("Review output must be separate from input images")
    files = _selected_boards(image_dir, only)
    if any(p.parent.resolve() == out_dir.resolve() for p in files):
        raise ValueError("Review output must be separate from input images")
    out_dir.mkdir(parents=True, exist_ok=True)
    previous = prior_report(out_dir, "details_report.json").get("pages", {})
    pages, errors, paths = {}, [], []
    reused = 0
    for n, f in enumerate(files, 1):
        page = out_dir / f"details_{n:04d}.png"
        try:
            raw = f.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            key = page_identity([f], {f: digest}, "native-panels-v1")
            if reusable_page(page, key, previous):
                pages[page.name] = previous[page.name]
                reused += 1
            else:
                with decode_png(raw) as im:
                    canvas, panels = _native_panels(im)
                data = BytesIO()
                canvas.save(data, format="PNG", compress_level=3)
                blob = data.getvalue()
                atomic_write(page, blob)
                pages[page.name] = {"input": key, "source": f.name, "source_sha256": digest,
                                    "sha256": hashlib.sha256(blob).hexdigest(), "panels": panels}
            paths.append(str(page))
        except (OSError, ValueError) as exc:
            errors.append({"file": f.name, "reason": str(exc)})
    report = {"status": "FAIL" if errors or not files else "PASS", "errors": errors,
              "sheets_created": len(pages) - reused, "sheets_reused": reused, "sheet_paths": paths}
    finish_report(out_dir, "details_report.json", report, pages, previous, "details_")
    return report


def crop_face(source: Path, destination: Path, x_start_ratio: float = 0.67, y_end_ratio: float = 0.50) -> dict:
    """Crop ONLY the top-right front-face portrait of a five-view character sheet for face-locked repair."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as im:
        w, h = im.size
        box = (int(w * x_start_ratio), 0, w, int(h * y_end_ratio))
        cropped = im.crop(box)
        cropped.save(destination, format="PNG")
        return {
            "status": "OK",
            "source": str(source),
            "destination": str(destination),
            "source_size": [w, h],
            "crop_box": list(box),
            "output_size": list(cropped.size),
        }


STATE_SUFFIX_HINT = re.compile(
    r"(?:默认|日常|母版|常装|工装|工作服|职业装|居家|睡衣|夜班|外出|赴宴|家宴|晚宴|婚礼|成人礼|学生装|"
    r"冬装|夏装|春装|秋装|雨衣|大衣|围裙|病号|受伤|湿身|失态|光鲜|狼狈|便装|西装|礼服|制服).*$"
)


def _infer_character_stem(stem: str) -> str:
    clean = stem.removeprefix("角色-").removesuffix("状态")
    shortened = STATE_SUFFIX_HINT.sub("", clean).strip("-_ ")
    return shortened if len(shortened) >= 2 else clean


def build_identity_rows(image_dir: Path, out_dir: Path, batch_path: Path | None = None,
                        include_singletons: bool = False, max_cols: int = 5, rows_per_page: int = 4) -> dict:
    """Build per-character horizontal comparison strips ([★ Master] -> [Outfit 1] -> [Outfit 2]) showing face + 5-view body."""
    if max_cols < 1 or rows_per_page < 1:
        raise ValueError("Rows and columns must be positive")
    out_dir.mkdir(parents=True, exist_ok=True)
    if image_dir.resolve() == out_dir.resolve():
        raise ValueError("Review output must be separate from input images")
    chars = review_files(image_dir, characters_only=True)
    by_name = {p.name: p for p in chars}
    groups: dict[str, list[tuple[Path, bool]]] = {}

    episode_by_file = {}
    if batch_path is not None:
        queue = json.loads(batch_path.read_text(encoding="utf-8-sig"))
        ch_queue = {
            r["reference"]: r for r in queue
            if isinstance(r, dict) and isinstance(r.get("reference"), str) and r["reference"].endswith("CH")
            and is_single_character(r["reference"], kind=r.get("asset_kind"), board_layout=r.get("board_layout"))
        }
        grouped_rows: dict[str, list[dict]] = {}
        refs_by_person = {}
        for ref, r in ch_queue.items():
            fname = r.get("filename") or f"角色-{ref[:-2]}.png"
            person = str(r.get("story_character_id") or r.get("identity_id") or _infer_character_stem(Path(fname).stem)).strip()
            refs_by_person.setdefault(person, set()).add(ref)
            if fname not in by_name:
                continue
            grouped_rows.setdefault(person, []).append(r)

        def first_appearance(row):
            eps = row.get("episodes") or row.get("required_for_episodes") or []
            return min((int(ep) for ep in eps if str(ep).isdecimal()), default=float("inf"))

        for person, rlist in grouped_rows.items():
            group_refs = refs_by_person[person]
            ordered_items: list[tuple[Path, bool]] = []
            # Keep the root visible, retain queue order for equal first-appearance episodes.
            for r in sorted(rlist, key=first_appearance):
                fname = r.get("filename") or f"角色-{r['reference'][:-2]}.png"
                is_master = group_refs.isdisjoint(r.get("depends_on") or [])
                if first_appearance(r) != float("inf"):
                    episode_by_file[fname] = first_appearance(r)
                ordered_items.append((by_name[fname], is_master))
            # Pin one root. Subsequent age anchors remain in story order.
            master_index = next((i for i, (_, m) in enumerate(ordered_items) if m), 0)
            ordered_items.insert(0, ordered_items.pop(master_index))
            groups[person] = ordered_items
    else:
        raw_groups: dict[str, list[Path]] = {}
        for p in chars:
            raw_groups.setdefault(_infer_character_stem(p.stem), []).append(p)
        for person, plist in raw_groups.items():
            plist_sorted = sorted(plist, key=lambda p: (0 if re.search(r"默认|母版|日常|常装", p.stem) else 1, p.name))
            groups[person] = [(p, idx == 0) for idx, p in enumerate(plist_sorted)]

    selected_groups = [
        (person, items) for person, items in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        if include_singletons or len(items) >= 2
    ]

    # Expand characters with > max_cols outfits into continuation rows
    visual_rows: list[tuple[str, list[tuple[Path, bool]]]] = []
    for person, items in selected_groups:
        pin = items[0]
        visual_rows.append((person, items[:max_cols]))
        # A pinned root occupies one cell on each subsequent row. Advance by
        # the remaining capacity so no state drops off at row/page boundaries.
        capacity = max(1, max_cols - 1)
        for start in range(max_cols, len(items), capacity):
            chunk = items[start:start + capacity]
            if max_cols > 1:
                chunk = [pin, *chunk]
            visual_rows.append((f"{person} (续)", chunk))

    cell_w, face_h, body_h, label_h, row_header_w = 380, 190, 214, 30, 150
    row_h = label_h + face_h + body_h + 8
    font = load_font(17)
    font_bold = load_font(19)
    sheets = []
    errors = []
    previous = prior_report(out_dir, "identity_rows_report.json").get("pages", {})
    pages, hashes = {}, {}
    for page_idx, start in enumerate(range(0, len(visual_rows), rows_per_page), 1):
        page_rows = visual_rows[start:start + rows_per_page]
        page_files = [f for _, chunks in page_rows for f, _ in chunks]
        for f in page_files:
            if f not in hashes:
                hashes[f] = hashlib.sha256(f.read_bytes()).hexdigest()
        canvas = Image.new("RGB", (row_header_w + max_cols * cell_w, len(page_rows) * row_h), (242, 242, 242))
        draw = ImageDraw.Draw(canvas)
        for r_idx, (person_label, row_items) in enumerate(page_rows):
            y0 = r_idx * row_h
            draw.rectangle([0, y0, row_header_w - 2, y0 + row_h - 3], fill=(32, 38, 48))
            draw.text((8, y0 + 14), person_label[:8], fill=(255, 255, 255), font=font_bold)
            draw.text((8, y0 + 44), f"共{len(row_items)}态同排核脸", fill=(195, 210, 230), font=font)
            for c_idx, (f, is_master) in enumerate(row_items):
                x0 = row_header_w + c_idx * cell_w
                bar_color = (175, 32, 32) if is_master else (45, 45, 45)
                draw.rectangle([x0, y0, x0 + cell_w - 3, y0 + label_h - 1], fill=bar_color)
                tag = "★母版 " if is_master else ""
                if f.name in episode_by_file:
                    tag += f"E{episode_by_file[f.name]} "
                draw.text((x0 + 6, y0 + 5), f"{tag}{f.stem.removeprefix('角色-')}"[:20], fill=(255, 255, 255), font=font)
                try:
                    with _review_board(f, hashes[f]) as im:
                        w, h = im.size
                        for i, (top, bottom) in enumerate(((0, h // 2), (h // 2, h))):
                            face = im.crop((round(2 * w / 3), top, w, bottom)).convert("RGB")
                            face.thumbnail((cell_w // 2 - 6, face_h - 6))
                            fx = x0 + i * cell_w // 2 + (cell_w // 2 - face.width) // 2
                            fy = y0 + label_h + (face_h - face.height) // 2
                            canvas.paste(face, (fx, fy))
                        full = im.convert("RGB")
                        full.thumbnail((cell_w - 10, body_h - 6))
                        bx = x0 + (cell_w - full.width) // 2
                        by = y0 + label_h + face_h + (body_h - full.height) // 2
                        canvas.paste(full, (bx, by))
                except (OSError, ValueError) as exc:
                    errors.append({"file": f.name, "reason": str(exc)})
                border = (195, 35, 35) if is_master else (195, 195, 195)
                draw.rectangle([x0, y0, x0 + cell_w - 3, y0 + row_h - 4], outline=border, width=3 if is_master else 1)
        sp = out_dir / f"identity_rows_{page_idx:02d}.jpg"
        key = page_identity(page_files, hashes, ["identity-v2", max_cols, rows_per_page,
                            [(label, [(f.name, master, episode_by_file.get(f.name)) for f, master in chunk])
                             for label, chunk in page_rows]])
        pages[sp.name] = save_page(canvas, sp, 90, key)
        sheets.append(str(sp))

    report = {
        "status": "FAIL" if errors else "PASS",
        "errors": errors,
        "image_dir": str(image_dir),
        "multi_state_characters": len(selected_groups),
        "rows_rendered": len(visual_rows),
        "sheets_created": len(sheets),
        "sheet_paths": sheets,
        "rendered_rows": [[f.name for f, _ in items] for _, items in visual_rows],
        "first_episodes": episode_by_file,
        "source_sha256": {f.name: digest for f, digest in hashes.items()},
        "characters": [{"person": p, "states": [f.name for f, _ in items],
                        "masters": [f.name for f, m in items if m]} for p, items in selected_groups],
    }
    finish_report(out_dir, "identity_rows_report.json", report, pages, previous, "identity_rows_")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_sheets = sub.add_parser("sheets", help="Generate 12-up contact sheets and PNG/red/text-prop audit report")
    p_sheets.add_argument("image_dir", type=Path, help="Flat image directory or V2 adopted asset manifest JSON")
    p_sheets.add_argument("out_dir", type=Path)
    p_sheets.add_argument("--cols", type=int, default=3)
    p_sheets.add_argument("--rows", type=int, default=4)

    p_faces = sub.add_parser("cast-faces", help="Generate 24-up cast portrait comparison wall to catch lookalikes")
    p_faces.add_argument("image_dir", type=Path, help="Flat image directory or V2 adopted asset manifest JSON")
    p_faces.add_argument("out_dir", type=Path)
    p_faces.add_argument("--leads", type=str, default="", help="Comma-separated protagonist names to pin & highlight")
    p_faces.add_argument("--cols", type=int, default=6)
    p_faces.add_argument("--rows", type=int, default=4)
    p_faces.add_argument("--blind", action="store_true", help="Numbered front/45-degree pairs. Key in blind_faces_report.json")
    p_faces.add_argument("--only", action="append", help="Exact PNG filename or stem. Repeat for same-scene comparisons")

    p_details = sub.add_parser("details", help="Native 1:1 facial, hair, collar, side, hand and shoe inspection PNGs")
    p_details.add_argument("image_dir", type=Path, help="Flat image directory or adopted asset manifest JSON")
    p_details.add_argument("out_dir", type=Path)
    p_details.add_argument("--only", action="append", help="Exact PNG filename or stem. Repeat for multiple boards")

    p_crop = sub.add_parser("crop-face", help="Crop right-top portrait of a five-view character sheet for lock-face repair")
    p_crop.add_argument("source", type=Path)
    p_crop.add_argument("destination", type=Path)

    p_id = sub.add_parser("identity-rows", help="Generate per-character horizontal [Master -> Outfits] face+body comparison strips")
    p_id.add_argument("image_dir", type=Path, help="Flat image directory or V2 adopted asset manifest JSON")
    p_id.add_argument("out_dir", type=Path)
    p_id.add_argument("--batch", type=Path, help="Optional base_image_prompt_batch.json for exact identity & depends_on grouping")
    p_id.add_argument("--all-characters", action="store_true", help="Include single-state characters as well")
    p_id.add_argument("--cols", type=int, default=5)
    p_id.add_argument("--rows", type=int, default=4)

    args = parser.parse_args()
    if args.command not in {"crop-face", "details"} and (args.rows < 1 or args.cols < 1):
        parser.error("--rows and --cols must be positive")
    if args.command == "sheets":
        res = build_sheets(args.image_dir, args.out_dir, args.cols, args.rows)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] == "PASS" else 1
    if args.command == "cast-faces":
        leads = [s.strip() for s in args.leads.split(",") if s.strip()]
        res = build_cast_faces(args.image_dir, args.out_dir, leads, args.cols, args.rows,
                               blind=args.blind, only=args.only)
        if args.blind:
            res.pop("key")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] == "PASS" else 1
    if args.command == "details":
        res = build_details(args.image_dir, args.out_dir, args.only)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] == "PASS" else 1
    if args.command == "identity-rows":
        res = build_identity_rows(args.image_dir, args.out_dir, args.batch, args.all_characters, args.cols, args.rows)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] == "PASS" else 1
    res = crop_face(args.source, args.destination)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
