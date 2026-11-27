#!/usr/bin/env python3
"""Export a verified director MD and its referenced images into one directory."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

SKILLS = Path(__file__).resolve().parents[2]
IMAGE_TYPES = {
    "character": "CH", "extras": "CH", "scene": "SC",
    "prop": "PR", "opening_reference": "SC",
}
IMAGE_REF_TYPES = set(IMAGE_TYPES.values())
CATEGORY_MARKER = r"(?:角色|场景|道具)[-－—]"
CATEGORY_PREFIX = re.compile(CATEGORY_MARKER)
BODY_TOKEN = re.compile(
    r"[@＠]*\[(?P<name>[^\[\]\r\n]+?)(?P<kind>CH|SC|PR|SE)\]"
    r'|“[^”\r\n]*”|‘[^’\r\n]*’|「[^」\r\n]*」|『[^』\r\n]*』|"[^"\r\n]*"'
    r"|【(?:屏幕文字|屏幕内容|手机内容|UI文字)[：:][^】\r\n]*】"
    rf"|(?P<prefix>{CATEGORY_MARKER})|(?P<malformed>[@＠]+\s*[\[［])"
)
TIMING = re.compile(r"时长：(\d+)秒")
SHOT_LINE = re.compile(r"镜头(\d+)：(.*)")
VIDEO_ASPECT = re.compile(r"(?<![\d:：])(9|16)\s*[:：]\s*(9|16)(?![\d:：])\s*(横屏|竖屏)?")
WINDOWS_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


@dataclass(frozen=True)
class ApprovedImage:
    path: Path
    digest: str


def load_skill_module(relative_path: str):
    path = SKILLS / relative_path
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


timing_rules = load_skill_module("ai-director-workflow/scripts/shot_timing.py")


def project_markdown(lines: list[str], fragments: list[dict], cap: int, quality,
                     video_aspect_ratio: str | None = None) -> tuple[str, list[str]]:
    """Project actual asset references while preserving quoted source text."""
    references: dict[str, None] = {}

    def replace_token(match: re.Match[str]) -> str:
        if match["malformed"]:
            raise ValueError(f"第 {index + 1} 行有未解析的资产引用 {lines[index].strip()}")
        if match["prefix"]:
            return ""
        name = match["name"]
        if name is None:
            return match[0]
        while (prefix := CATEGORY_PREFIX.match(name)):
            name = name[prefix.end():]
        if not name:
            raise ValueError(f"资产引用没有逻辑名称 {match[0]}")
        kind = match["kind"]
        reference = name + kind
        if kind in IMAGE_REF_TYPES:
            references[reference] = None
        return f"@[{reference}]"

    for fragment in fragments:
        span = range(fragment["begin"], fragment["end"])
        header = next(index for index in span if lines[index].rstrip() == "片段正文：")
        durations = [
            int(match[1]) for index in range(span.start, header)
            if (match := TIMING.fullmatch(lines[index].strip()))
        ]
        if len(durations) != 1:
            raise ValueError(f"{fragment['key']} 片段须有唯一的整数时长")
        if not timing_rules.MINIMUM_SEGMENT_SECONDS <= durations[0] <= cap:
            raise ValueError(
                f"{fragment['key']} 片段时长 {durations[0]} 秒超出 "
                f"{timing_rules.MINIMUM_SEGMENT_SECONDS}–{cap} 秒范围，返回导演重新分段"
            )

        prefix_found = False
        for index in range(header + 1, span.stop):
            if prefix := quality.PREFIX_LINE.match(lines[index]):
                prefix_found = True
                opening = quality.with_opening(prefix[2])
                issues = quality.audit_prefix(opening)
                if issues:
                    raise ValueError(f"{fragment['key']} 前缀 " + json.dumps(issues, ensure_ascii=False))
                if video_aspect_ratio is not None:
                    ratios = VIDEO_ASPECT.findall(quality.without_literal_text(opening))
                    orientation = "横屏" if video_aspect_ratio == "16:9" else "竖屏"
                    if not ratios or any(
                        f"{width}:{height}" != video_aspect_ratio or label not in ("", orientation)
                        for width, height, label in ratios
                    ):
                        raise ValueError(f"{fragment['key']} 前缀成片画幅必须为 {video_aspect_ratio} {orientation}")
                lines[index] = prefix[1] + opening + lines[index][prefix.end():]
            if shot := SHOT_LINE.fullmatch(lines[index].rstrip("\r\n")):
                issues = quality.audit_shot(shot[2])
                if issues:
                    raise ValueError(f"{fragment['key']} 镜头{shot[1]} "
                                     + json.dumps(issues, ensure_ascii=False))
            lines[index] = BODY_TOKEN.sub(replace_token, lines[index])
        if video_aspect_ratio is not None and not prefix_found:
            raise ValueError(f"{fragment['key']} 缺少注明成片画幅的前缀")
    if not references:
        raise ValueError("最终 MD 没有可解析的图片引用")
    return "".join(lines), list(references)


def index_approved_images(manifest_path: Path, layout_report: dict | None, records) -> dict[str, ApprovedImage]:
    manifest = records.load(manifest_path)
    for asset in manifest["assets"]:
        if CATEGORY_PREFIX.match(asset["canonical_name"]):
            raise ValueError(f"清单 canonical_name 须使用无类别前缀的逻辑名 {asset['canonical_name']}")
    records.validate_manifest(manifest, manifest_path.parent)
    images: dict[str, ApprovedImage] = {}

    def register(reference: str, path: Path, digest: str) -> None:
        if reference in images:
            raise ValueError(f"同一正文引用有多张候选图 {reference}")
        images[reference] = ApprovedImage(path, digest)

    for asset in manifest["assets"]:
        if asset["status"] in records.FINAL:
            final_image = asset["final_image"]
            reference = asset["canonical_name"] + IMAGE_TYPES[asset["asset_kind"]]
            path = records.resolved(final_image["path"], manifest_path.parent)
            register(reference, path, final_image["sha256"])

    if layout_report is not None:
        layouts = {row["layout_id"]: row for row in layout_report["verified_files"]}
        for name in layout_report["layout_name_map"]:
            row = layouts[name["layout_id"]]
            path = Path(row["path"])
            reference = name["reference_name"]
            if path.name != f"场景-{reference.removesuffix('CH')}.png":
                raise ValueError(f"站位图正式文件名不合规 {path.name}")
            register(reference, path, row["sha256"])
    return images


def collect_referenced_images(references: list[str], images: dict[str, ApprovedImage]) -> list[ApprovedImage]:
    from PIL import Image

    missing = [reference for reference in references if reference not in images]
    if missing:
        raise ValueError(f"引用缺少已通过实审的图片 ({len(missing)}) " + "、".join(missing[:20]))
    selected = [images[reference] for reference in references]
    names = [image.path.name.casefold() for image in selected]
    if len(set(names)) != len(names):
        raise ValueError("引用图片文件名冲突")
    for image in selected:
        with Image.open(image.path) as picture:
            width, height = picture.size
            if picture.format != "PNG" or width <= height or abs(9 * width - 16 * height) > 8:
                raise ValueError(f"引用图片须为 16:9 横屏 PNG {image.path.name} ({width}×{height})")
    return selected


def verify_delivery(folder: Path, name: str, markdown: bytes,
                    images: list[ApprovedImage], file_digest) -> None:
    expected = {image.path.name: image.digest for image in images}
    picture_folder = folder / "引用图片"
    if (
        {entry.name for entry in folder.iterdir()} != {name, "引用图片"}
        or not (folder / name).is_file()
        or (folder / name).read_bytes() != markdown
        or not picture_folder.is_dir()
        or {entry.name for entry in picture_folder.iterdir()} != expected.keys()
    ):
        raise ValueError(f"交付目录与本版不一致 {folder}")
    for filename, digest in expected.items():
        picture = picture_folder / filename
        if not picture.is_file() or file_digest(picture) != digest:
            raise ValueError(f"交付图片与已审版本不一致 {picture}")


def publish(folder: Path, name: str, markdown: bytes, images: list[ApprovedImage], file_digest) -> None:
    if folder.exists():
        verify_delivery(folder, name, markdown, images, file_digest)
        return
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent, prefix=".交付校验-") as scratch:
        staged = Path(scratch) / "交付"
        pictures = staged / "引用图片"
        pictures.mkdir(parents=True)
        (staged / name).write_bytes(markdown)
        for image in images:
            shutil.copyfile(image.path, pictures / image.path.name)
        verify_delivery(staged, name, markdown, images, file_digest)
        staged.rename(folder)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--layout-plan", type=Path, help="启用站位图时提供已审定的计划，默认使用文字锚点")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--title", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cap", type=int, default=timing_rules.MAXIMUM_SEGMENT_SECONDS)
    parser.add_argument("--project-config", type=Path, help="开工锁定的导演配置，核对站位模式、成片画幅与片长范围")
    args = parser.parse_args()
    if not timing_rules.MINIMUM_SEGMENT_SECONDS <= args.cap <= timing_rules.MAXIMUM_SEGMENT_SECONDS:
        parser.error(f"--cap 必须在 {timing_rules.MINIMUM_SEGMENT_SECONDS}–{timing_rules.MAXIMUM_SEGMENT_SECONDS} 秒")
    title = WINDOWS_INVALID.sub("－", args.title).strip(" .")
    if not title:
        parser.error("--title 需要有效剧名")

    try:
        director = load_skill_module("ai-director-workflow/scripts/apply_layout_bindings_v2_26.py")
        quality = load_skill_module("ai-director-workflow/scripts/humanoid_prompt_quality.py")
        records = load_skill_module("gpt-image25-asset-workflow/scripts/validate_records.py")
        cap = args.cap
        video_aspect_ratio = None
        if args.project_config is not None:
            config = records.load(args.project_config)
            if not isinstance(config, dict):
                raise ValueError("导演项目配置须为 JSON 对象")
            if config.get("layout_workflow") == "TEXT_ANCHOR" and args.layout_plan is not None:
                raise ValueError("文字锚点模式须直接从基础 MD 导出，检查旧站位图计划")
            video_aspect_ratio = config.get("aspect_ratio")
            if video_aspect_ratio not in ("9:16", "16:9"):
                raise ValueError("导演项目配置的成片画幅须为 9:16 或 16:9")
            cap = min(cap, timing_rules.project_segment_cap(config))

        source = args.source.read_bytes()
        layout_report = None
        if args.layout_plan is None:
            native_md = source.decode("utf-8-sig")
            director.validate_source(native_md)
        else:
            plan = records.load(args.layout_plan)
            native_md, layout_report = director.render(source, plan, args.layout_plan.parent, "final")
        lines, fragments = director.source_fragments(native_md)
        if layout_report is None:
            lines = [director.render_catalog(line, []) if line.startswith(("场景：", "人物：", "道具：")) else line
                     for line in lines]
        markdown, references = project_markdown(lines, fragments, cap, quality, video_aspect_ratio)
        images = index_approved_images(args.manifest, layout_report, records)
        selected = collect_referenced_images(references, images)
        output = args.output.resolve()
        md_name = f"{title}_全剧提示词_最终版.md"
        publish(output, md_name, markdown.encode("utf-8"), selected, records.file_digest)
        print(json.dumps({
            "status": "PASS",
            "md": str(output / md_name),
            "image_directory": str(output / "引用图片"),
            "segments": len(fragments),
            "unique_references": len(references),
            "images": len(selected),
            "layout_images": len(layout_report["verified_files"]) if layout_report is not None else 0,
        }, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError, ImportError) as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
