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
from validate_records import verify_visible_pixels


def review_files(source: Path, *, characters_only: bool = False) -> list[Path]:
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
        if name in pages or not re.fullmatch(prefix + r"[0-9]+\.jpg", name):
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
    files = review_files(image_dir)
    if image_dir.resolve() == out_dir.resolve():
        raise ValueError("Review output must be separate from input images")
    report_before = prior_report(out_dir, "review_sheets_report.json")
    previous = report_before.get("pages", {})
    previous_images = report_before.get("verified_pixels_v2", {})
    verified_pixels = {}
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
            if digest in previous_images:
                w, h, sr, vr = previous_images[digest]
            else:
                with Image.open(BytesIO(raw)) as im:
                    im.load()
                    verify_visible_pixels(im)
                    w, h = im.size
                    sr, vr = red_pixel_stats(im)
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
        key = page_identity(chunk, file_hashes, ["sheets-v2", cols, rows])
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
                    rgb = im.convert("RGB")
                    rgb.thumbnail((tw - 4, th - 4))
                    canvas.paste(rgb, (x0 + 2, y0 + label_h + 2))
                    dim = f"{im.width}x{im.height}"
            except Exception:
                dim = "ERR"
            draw.rectangle([x0, y0, x0 + tw - 1, y0 + label_h - 1], fill=(28, 28, 28))
            draw.text((x0 + 6, y0 + 5), f"[{start + idx + 1:03d}] {f.stem} ({dim})"[:48], fill=(255, 255, 255), font=font)
        pages[sp.name] = save_page(canvas, sp, 88, key)

    report = {
        "status": "PASS" if files and not (corrupt or non_16_9 or duplicates) else "FAIL",
        "image_dir": str(image_dir),
        "total_files": len(files),
        "sheets_created": len(sheets) - reused,
        "sheets_reused": reused,
        "sheet_paths": sheets,
        "dims_summary": dims_summary,
        "verified_pixels_v2": verified_pixels,
        "corrupt": corrupt,
        "non_16_9": non_16_9,
        "duplicates": duplicates,
        "red_suspects_top20": red_suspects[:20],
        "red_suspects": red_suspects,
        "text_props_require_zoom_check": text_props_need_zoom,
    }
    finish_report(out_dir, "review_sheets_report.json", report, pages, previous, "sheet_")
    return report


def build_cast_faces(image_dir: Path, out_dir: Path, leads: list[str] | None = None, cols: int = 6, rows: int = 4) -> dict:
    """Build anti-lookalike portrait comparison sheets from top-right portraits of all single-character five-view PNGs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if image_dir.resolve() == out_dir.resolve():
        raise ValueError("Review output must be separate from input images")
    previous = prior_report(out_dir, "cast_faces_report.json").get("pages", {})
    pages = {}
    reused = 0
    errors = []
    lead_tokens = [t.strip() for t in (leads or []) if t.strip()]
    chars = review_files(image_dir, characters_only=True)
    file_hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in chars}

    def is_lead(path: Path) -> bool:
        return any(tok in path.stem for tok in lead_tokens)

    # Pin leads first on every sheet's first entries (or front of overall list)
    lead_files = [f for f in chars if is_lead(f)]
    other_files = [f for f in chars if not is_lead(f)]
    ordered = lead_files + other_files

    per_sheet = cols * rows
    tw, th, label_h = 320, 270, 30
    font = load_font(17)
    sheets = []
    for start in range(0, len(ordered), per_sheet):
        chunk = ordered[start:start + per_sheet]
        sp = out_dir / f"cast_faces_{start // per_sheet + 1:02d}.jpg"
        key = page_identity(chunk, file_hashes, ["cast-v2", cols, rows], {p.name for p in lead_files})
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
                with Image.open(f) as im:
                    w, h = im.size
                    portrait = im.crop((int(w * 0.67), 0, w, int(h * 0.50))).convert("RGB")
                    portrait.thumbnail((tw - 6, th - 6))
                    px = x0 + (tw - portrait.width) // 2
                    py = y0 + label_h + (th - portrait.height) // 2
                    canvas.paste(portrait, (px, py))
            except (OSError, ValueError) as exc:
                errors.append({"file": f.name, "reason": str(exc)})
            bar_color = (160, 40, 40) if lead_flag else (34, 34, 34)
            draw.rectangle([x0, y0, x0 + tw - 1, y0 + label_h - 1], fill=bar_color)
            prefix = "★" if lead_flag else ""
            label = f"{prefix}{f.stem.removeprefix('角色-')}"[:17]
            draw.text((x0 + 6, y0 + 5), label, fill=(255, 255, 255), font=font)
            if lead_flag:
                draw.rectangle([x0 + 1, y0 + 1, x0 + tw - 2, y0 + th + label_h - 2], outline=(185, 35, 35), width=3)
        entry = save_page(canvas, sp, 90, key)
        if len(errors) == page_error_count:
            pages[sp.name] = entry

    report = {
        "status": "FAIL" if errors else "PASS",
        "errors": errors,
        "image_dir": str(image_dir),
        "single_characters_found": len(ordered),
        "leads_pinned": [f.name for f in lead_files],
        "sheets_created": len(sheets) - reused,
        "sheets_reused": reused,
        "sheet_paths": sheets,
    }
    finish_report(out_dir, "cast_faces_report.json", report, pages, previous, "cast_faces_")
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

    p_crop = sub.add_parser("crop-face", help="Crop right-top portrait of a five-view character sheet for lock-face repair")
    p_crop.add_argument("source", type=Path)
    p_crop.add_argument("destination", type=Path)

    args = parser.parse_args()
    if args.command != "crop-face" and (args.rows < 1 or args.cols < 1):
        parser.error("--rows and --cols must be positive")
    if args.command == "sheets":
        res = build_sheets(args.image_dir, args.out_dir, args.cols, args.rows)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] == "PASS" else 1
    if args.command == "cast-faces":
        leads = [s.strip() for s in args.leads.split(",") if s.strip()]
        res = build_cast_faces(args.image_dir, args.out_dir, leads, args.cols, args.rows)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] == "PASS" else 1
    res = crop_face(args.source, args.destination)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
