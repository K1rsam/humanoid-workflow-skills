"""Render local comparison pages from the exact pilot receipts. No adoption effects."""
import hashlib
import json
from collections import defaultdict
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from build_review_sheets import atomic_write, load_font
from image_pixel_review import decode_png


def build_preview(samples, work_dir):
    """Show both choices on the same page, even if the two jobs finished out of order."""
    if not samples:
        raise ValueError("没有可对照的试样")
    groups = defaultdict(list)
    for sid, receipt in samples.items():
        groups[receipt["key"]].append((sid, receipt))
    ordered = [item for group in groups.values() if len(group) > 1 for item in group]
    ordered.extend(group[0] for group in groups.values() if len(group) == 1)
    folder = Path(work_dir).resolve() / "pilot" / "preview"
    font, label = load_font(26), load_font(22)
    pages = []
    for start in range(0, len(ordered), 2):
        pair = ordered[start:start+2]
        canvas = Image.new("RGB", (2224, len(pair) * 576), "#eef1f4")
        draw = ImageDraw.Draw(canvas)
        for index, (sid, record) in enumerate(pair):
            raw = Path(record["output"]).read_bytes()
            if hashlib.sha256(raw).hexdigest() != record["sha256"]:
                raise ValueError(f"试样已变化，需重新核对 {sid}")
            y = index * 576
            draw.text((16, y+12), f"{sid}   {record['key']}", fill="#162d44", font=font)
            with decode_png(raw) as board:
                w, h = board.size
                if abs(w * 9 - h * 16) > 8:
                    raise ValueError(f"试样需 16:9 横版五视图 {sid}")
                regions = [
                    (16, 896, "", (0, 0, w, h)),
                    (928, 512, "正面", (2*w//3, 0, w, h//2)),
                    (1456, 512, "斜侧", (2*w//3, h//2, w, h)),
                    (1984, 224, "领肩与衣身", (0, 0, 2*w//9, 5*h//8)),
                ]
                for x, width, name, box in regions:
                    draw.text((x, y+16), name, fill="#456078", font=label)
                    part = ImageOps.contain(board.crop(box).convert("RGB"), (width, 504),
                                            Image.Resampling.LANCZOS)
                    canvas.paste(part, (x + (width-part.width)//2, y+56+(504-part.height)//2))
        key = [(sid, receipt["key"], receipt["sha256"]) for sid, receipt in pair]
        tag = hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16]
        path = folder / f"pilot-{start//2+1:02d}-{tag}.png"
        buf = BytesIO()
        canvas.save(buf, "PNG")
        pages.append((path, buf.getvalue()))
    folder.mkdir(parents=True, exist_ok=True)
    for path, data in pages:
        if path.exists():
            if path.read_bytes() != data:
                raise ValueError(f"已有不同内容的试样对照页，请先核对 {path.name}")
        else:
            atomic_write(path, data)
    return [str(path) for path, _ in pages]
