#!/usr/bin/env python3
"""Check PNG evidence and create optional, non-overwriting working copies."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat

from validate_records import verify_visible_pixels


def decode_png(raw: bytes) -> Image.Image:
    try:
        with Image.open(BytesIO(raw)) as check:
            if check.format != "PNG" or getattr(check, "n_frames", 1) != 1:
                raise ValueError("Expected a single-frame PNG")
            if raw[24] > 8 and ("A" in check.getbands() or "transparency" in check.info):
                raise ValueError("16-bit alpha cannot be measured exactly by Pillow; supply an 8-bit working copy")
            check.verify()
        with Image.open(BytesIO(raw)) as image:
            image.load()
            verify_visible_pixels(image)
            return image.copy()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"PNG verification failed: {exc}") from exc


def alpha_stats(image: Image.Image) -> dict:
    encoded = "A" in image.getbands() or "transparency" in image.info
    result = dict(hasTransparency=False, redundantAlpha=encoded, hiddenRgbAtZeroAlpha=0, fullyClearPixels=0,
                  faintAlphaHazePct=0.0, borderDirtyAlphaPct=0.0, borderFaintAlphaPct=0.0)
    if not encoded:
        return result
    r, g, b, alpha = image.convert("RGBA").split()
    if alpha.getextrema()[0] == 255:
        return result
    hist = alpha.histogram()
    hidden = 0
    if hist[0]:
        colors = ImageChops.lighter(r, ImageChops.lighter(g, b))
        hidden = hist[0] - colors.histogram(mask=alpha.point([255] + [0] * 255))[0]
    # Subtract the interior once so an edge pixel never counts twice, even on a tiny crop.
    w, h = image.size
    dx, dy = max(1, w // 20), max(1, h // 20)
    interior = [0] * 256
    if 2 * dx < w and 2 * dy < h:
        interior = alpha.crop((dx, dy, w - dx, h - dy)).histogram()
    edge = [total - inside for total, inside in zip(hist, interior)]
    border = sum(edge)
    result.update(hasTransparency=True, redundantAlpha=False, hiddenRgbAtZeroAlpha=hidden, fullyClearPixels=hist[0],
                  faintAlphaHazePct=round(100 * sum(hist[1:48]) / (w * h), 4),
                  borderDirtyAlphaPct=round(100 * sum(edge[1:]) / border, 4),
                  borderFaintAlphaPct=round(100 * sum(edge[1:49]) / border, 4))
    return result


def assess_alpha(stats: dict, background_mode: str) -> dict:
    if background_mode not in ("solid", "rgba"):
        raise ValueError("Unknown background mode")
    errors, warnings = [], []
    if stats["redundantAlpha"]:
        warnings.append("REDUNDANT_ALPHA")
    if stats["hasTransparency"] != (background_mode == "rgba"):
        errors.append("TRANSPARENCY_REQUIRED" if background_mode == "rgba" else "UNEXPECTED_TRANSPARENCY")
    elif background_mode == "rgba" and not stats["fullyClearPixels"]:
        errors.append("NO_CLEAR_BACKGROUND")
    if stats["hiddenRgbAtZeroAlpha"]:
        errors.append("HIDDEN_RGB_AT_ZERO_ALPHA")
    # Strong opaque content near an edge or intentional interior glass alone is not fog.
    if stats["borderFaintAlphaPct"] > 0.5:
        errors.append("DIRTY_ALPHA_HAZE")
    elif stats["faintAlphaHazePct"] > 2 or stats["borderDirtyAlphaPct"] > 0.5:
        warnings.append("REVIEW_ALPHA_EDGES")
    return dict(stats, status="FAIL" if errors else "PASS", errors=errors, warnings=warnings)


def inspect_png(path, *, allow_rgba_panels=False) -> dict:
    raw = Path(path).read_bytes()
    image = decode_png(raw)
    review = assess_alpha(alpha_stats(image), "rgba" if allow_rgba_panels else "solid")
    return dict(review, path=str(path), size=list(image.size), sha256=hashlib.sha256(raw).hexdigest())


def garment_sample(path, region, *, expected=None):
    """Measure a reviewer-selected, lit garment patch. Never infer subject or garment location."""
    import colorsys
    raw = Path(path).read_bytes()
    with decode_png(raw) as im:
        x, y, w, h = region
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > im.width or y + h > im.height:
            raise ValueError("样本矩形超出原图")
        patch = im.crop((x, y, x + w, y + h))
        if alpha_stats(patch)["hasTransparency"]:
            raise ValueError("取样区含透明像素，请选择衣料内部")
        rgb = ImageStat.Stat(patch.convert('RGB')).median
    hue, saturation, value = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    result = dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), region=list(region),
                  median_rgb=rgb, hue_deg=round(hue * 360, 1), expected=expected,
                  status="PASS", visualReviewRequired=True)
    # A human picks the expected hue and area. Gray, very dark patches and
    # obvious hue disagreements need visual confirmation under neutral light.
    if expected:
        ref = bytes.fromhex(expected.removeprefix('#'))
        if len(ref) != 3:
            raise ValueError('对照色使用 RRGGBB')
        ref_hue, ref_saturation, ref_value = colorsys.rgb_to_hsv(*(c / 255 for c in ref))
        delta = abs(hue - ref_hue)
        result['hue_delta_deg'] = round(min(delta, 1 - delta) * 360, 1)
        if min(saturation, ref_saturation, value, ref_value) < 0.1:
            result.update(status='REVIEW', reason='LOW_CHROMA_OR_DARK')
        elif result['hue_delta_deg'] > 60:
            result.update(status='REVIEW', reason='CHECK_GARMENT_COLOR')
    return result


def _publish_copy(image, output, profile, *, rgba=False):
    output = Path(output)
    if output.suffix.lower() != ".png":
        raise ValueError("Output must be a new PNG file")
    # Publish only verified bytes. A parallel writer or an existing source must never be replaced.
    with NamedTemporaryFile(dir=output.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        image.save(tmp, "PNG", icc_profile=profile)
        review = inspect_png(tmp, allow_rgba_panels=rgba)
        if review["errors"]:
            raise ValueError("Working copy failed pixel checks: " + ", ".join(review["errors"]))
        if os.name == "nt":
            tmp.rename(output)
        else:
            os.link(tmp, output)
        return dict(review, path=str(output))
    finally:
        tmp.unlink(missing_ok=True)


def clean_png(source, output, *, allow_rgba_panels=False, clean_exterior_haze=False) -> dict:
    raw = Path(source).read_bytes()
    image = decode_png(raw)
    if raw[24] > 8:
        raise ValueError("Do not downsample a 16-bit source during cleanup")
    if clean_exterior_haze and not allow_rgba_panels:
        raise ValueError("Exterior cleanup requires explicit RGBA approval")
    stats = alpha_stats(image)
    if stats["hasTransparency"] != allow_rgba_panels:
        raise ValueError("Cannot invent transparency or flatten a transparent source")
    cleared = 0
    if allow_rgba_panels:
        result = image.convert("RGBA")
        alpha = result.getchannel("A")
        clear = alpha.point([255] + [0] * 255)
        if clean_exterior_haze:
            # A one-pixel frame joins all four sides. Enclosed translucent artwork stays intact.
            mask = ImageOps.expand(alpha.point([0] * 49 + [255] * 207), border=1, fill=0)
            ImageDraw.floodfill(mask, (0, 0), 128)
            exterior = ImageOps.crop(mask, 1).point(lambda x: 255 if x == 128 else 0)
            cleared = sum(alpha.histogram(mask=exterior)[1:])
            clear = ImageChops.lighter(clear, exterior)
        result.paste((0, 0, 0, 0), mask=clear)
    else:
        result = image.convert("RGB")
    result.info.pop("transparency", None)
    review = _publish_copy(result, output, image.info.get("icc_profile"), rgba=allow_rgba_panels)
    return dict(review, sourceSha256=hashlib.sha256(raw).hexdigest(), exteriorHazeCleared=cleared,
                hiddenRgbCleared=stats["hiddenRgbAtZeroAlpha"], visualReviewRequired=True)


def compose_q_pair(normal_path, strip_path, output, *, non_child=False) -> dict:
    """Keep the approved 16:9 board pixel-exact, fit only the 1:3 strip to the 21:10 canvas."""
    if not non_child:
        raise ValueError("PAIR-Q requires explicit non-child confirmation")
    normal_raw, strip_raw = Path(normal_path).read_bytes(), Path(strip_path).read_bytes()
    normal, strip = decode_png(normal_raw), decode_png(strip_raw)
    if abs(9 * normal.width - 16 * normal.height) > 8 or abs(3 * strip.width - strip.height) > 1:
        raise ValueError("Expected a 16:9 parent and a 1:3 strip")
    if normal.info.get("icc_profile") != strip.info.get("icc_profile"):
        raise ValueError("ICC profiles differ; normalize the strip working copy first")
    if max(normal_raw[24], strip_raw[24]) > 8 or any(alpha_stats(im)["hasTransparency"] for im in (normal, strip)):
        raise ValueError("PAIR-Q requires opaque images with at most 8 bits per channel")
    units = (normal.height + 9) // 10
    canvas = Image.new("RGB", (21 * units, 10 * units), "white")
    normal = normal.convert("RGB")
    canvas.paste(normal, (0, 0))
    column = canvas.width - normal.width
    original_size = strip.size
    strip = strip.convert("RGB")
    strip.thumbnail((column, canvas.height), Image.Resampling.LANCZOS)
    canvas.paste(strip, (normal.width + (column - strip.width) // 2, (canvas.height - strip.height) // 2))
    if canvas.crop((0, 0, *normal.size)).tobytes() != normal.tobytes():
        raise ValueError("PAIR-Q composition altered parent pixels")
    review = _publish_copy(canvas, output, normal.info.get("icc_profile"))
    return dict(review, normalSha256=hashlib.sha256(normal_raw).hexdigest(),
                qSha256=hashlib.sha256(strip_raw).hexdigest(), normalPixelsExact=True,
                qResampled=strip.size != original_size, visualReviewRequired=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    sample = commands.add_parser("garment-sample", help="复核指定衣料区域的中位 RGB 和色相差")
    sample.add_argument("source", type=Path)
    sample.add_argument("region", type=int, nargs=4, metavar=("X", "Y", "WIDTH", "HEIGHT"))
    sample.add_argument("--expected", help="对照色 RRGGBB，仅作复看提示")
    clean = commands.add_parser("clean")
    for command in (inspect, clean):
        command.add_argument("source", type=Path)
        command.add_argument("--allow-rgba-panels", action="store_true")
    clean.add_argument("output", type=Path)
    clean.add_argument("--clean-exterior-haze", action="store_true")
    pair = commands.add_parser("q-pair")
    pair.add_argument("normal", type=Path)
    pair.add_argument("strip", type=Path)
    pair.add_argument("output", type=Path)
    pair.add_argument("--non-child", action="store_true", required=True)
    args = parser.parse_args()
    try:
        if args.command == "garment-sample":
            result = garment_sample(args.source, args.region, expected=args.expected)
        elif args.command == "inspect":
            result = inspect_png(args.source, allow_rgba_panels=args.allow_rgba_panels)
        elif args.command == "clean":
            result = clean_png(args.source, args.output, allow_rgba_panels=args.allow_rgba_panels,
                               clean_exterior_haze=args.clean_exterior_haze)
        else:
            result = compose_q_pair(args.normal, args.strip, args.output, non_child=args.non_child)
    except (ValueError, OSError) as exc:
        result = {"status": "FAIL", "errors": [str(exc)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
