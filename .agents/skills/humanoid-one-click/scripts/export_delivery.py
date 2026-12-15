#!/usr/bin/env python3
"""Export a verified director MD and its referenced images into one directory."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
IMAGE_TYPES = {
    "character": "CH", "animal": "CH", "extras": "CH", "scene": "SC",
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


@dataclass(frozen=True)
class CastInputs:
    ledger: dict
    queue: list
    source_sha256: str
    original: Path | None
    ledger_sha256: str
    queue_sha256: str
    registry: Path | None
    aesthetic_profile: str
    episode_scope: list | str | None = None


def load_skill_module(relative_path: str):
    path = SKILLS / relative_path
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


timing_rules = load_skill_module("ai-director-workflow/scripts/shot_timing.py")
transaction = load_skill_module("humanoid-one-click/scripts/delivery_transaction.py")


def project_markdown(lines: list[str], fragments: list[dict], cap: int, quality,
                     video_aspect_ratio: str | None = None, waivers: dict | None = None,
                     facts: dict | None = None) -> tuple[str, list[str]]:
    """Project actual asset references while preserving quoted source text."""
    references: dict[str, None] = {}
    shot_bodies: list[str] = []
    fragment_texts: list[str] = []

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
        fragment_lines = []
        lock_line = ""
        first_shot = ""
        for index in range(header + 1, span.stop):
            lines[index] = BODY_TOKEN.sub(replace_token, lines[index])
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
            if quality.POSITION_LOCK_LINE.match(lines[index].strip()):
                lock_line = lines[index].strip()
                if lock_issues := quality.audit_position_lock(lock_line):
                    raise ValueError(f"{fragment['key']} 站位锁定 " + json.dumps(lock_issues, ensure_ascii=False))
            if shot := SHOT_LINE.fullmatch(lines[index].rstrip("\r\n")):
                shot_bodies.append(shot[2])
                if not first_shot:
                    first_shot = shot[2]
                issues = quality.audit_shot(shot[2])
                if issues:
                    raise ValueError(f"{fragment['key']} 镜头{shot[1]} "
                                     + json.dumps(issues, ensure_ascii=False))
            fragment_lines.append(lines[index])
        if lock_line and first_shot:
            if open_issues := quality.audit_opening_state_conflict(lock_line, first_shot):
                raise ValueError(f"{fragment['key']} 站位起态与首镜冲突 " + json.dumps(open_issues, ensure_ascii=False))
        frag_body_text = "".join(fragment_lines)
        header_block = "".join(lines[span.start:header])
        if tod_match := quality.TOD_LINE.search(header_block):
            if tod_issues := quality.audit_time_of_day_mismatch(tod_match[1], frag_body_text):
                raise ValueError(f"{fragment['key']} 场次时辰与场景图状态冲突 " + json.dumps(tod_issues, ensure_ascii=False))
        fragment_texts.append(frag_body_text)
        if not prefix_found:
            raise ValueError(f"{fragment['key']} 缺少前缀，请补全本片段声画要求与成片画幅")
    # A text-stage deferral cannot approve an image or suppress a final delivery error.
    if doc_issues := quality.audit_document_quality(shot_bodies, fragment_texts):
        raise ValueError("整本分镜文字质量门禁未通过 " + json.dumps(doc_issues, ensure_ascii=False))
    if facts and (issues := quality.audit_visual_facts(fragment_texts, facts)):
        raise ValueError("分镜与实图矛盾 " + json.dumps(issues[:8], ensure_ascii=False))
    if not references:
        raise ValueError("最终 MD 没有可解析的图片引用")
    return "".join(lines), list(references)


def index_approved_images(manifest: dict, base: Path, layout_report: dict | None, records) -> dict[str, ApprovedImage]:
    for asset in manifest["assets"]:
        if CATEGORY_PREFIX.match(asset["canonical_name"]):
            raise ValueError(f"清单 canonical_name 须使用无类别前缀的逻辑名 {asset['canonical_name']}")
    records.validate_manifest(manifest, base)
    images: dict[str, ApprovedImage] = {}

    def register(reference: str, path: Path, digest: str) -> None:
        if reference in images:
            raise ValueError(f"同一正文引用有多张候选图 {reference}")
        images[reference] = ApprovedImage(path, digest)

    for asset in manifest["assets"]:
        if asset["status"] in records.FINAL:
            final_image = asset["final_image"]
            reference = asset["canonical_name"] + IMAGE_TYPES[asset["asset_kind"]]
            path = records.resolved(final_image["path"], base)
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


def read_cast_inputs(args, config, records) -> CastInputs:
    """Load the director's independent cast decisions and the matching image queue."""
    state = args.project_config.parent if args.project_config else args.source.parent / "state"
    ledger_path = args.cast_coverage or state / "cast_coverage.json"
    queue_path = args.batch or ledger_path.parent / "base_image_prompt_batch.json"
    for path in (ledger_path, queue_path):
        if not path.is_file():
            raise ValueError(f"人物覆盖待补：缺少 {path}，从原剧本补审出镜人物并重建文字包")

    if not args.project_config and (ledger_path.parent / "project_config.json").is_file():
        config = records.load(ledger_path.parent / "project_config.json")
    if not isinstance(config, dict):
        raise ValueError("人物覆盖核验需要导演项目配置对象")
    source_sha = config.get("source_sha256")
    original = args.original
    frozen = args.source.name == "分镜.md" and (args.source.parent / "handoff.json").is_file()
    if original is None and not frozen and isinstance(config.get("source_file"), str):
        original = Path(config["source_file"])
    if original is None and not frozen:
        raise ValueError("人物覆盖待补：独立导出须用 --original 或导演配置 source_file 核对原剧本；跨机可直接使用已冻结完整文字包")
    if original is not None:
        actual_sha = records.file_digest(original)
        if source_sha is not None and source_sha != actual_sha:
            raise ValueError("人物覆盖待补：原剧本与导演配置的 SHA-256 不符")
        source_sha = actual_sha
    if not isinstance(source_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha):
        raise ValueError("人物覆盖待补：传入冻结包的 --project-config 或用 --original 指定原剧本")
    ledger_data, queue_data = ledger_path.read_bytes(), queue_path.read_bytes()
    registry = next((path for path in (ledger_path.with_name("asset_context.json"),
                                       queue_path.with_name("asset_context.json")) if path.is_file()), None)
    return CastInputs(json.loads(ledger_data.decode("utf-8-sig")), json.loads(queue_data.decode("utf-8-sig")),
                      source_sha, original, transaction.digest(ledger_data), transaction.digest(queue_data),
                      registry, config.get("image_aesthetic_profile", "project"), config.get("episodes"))


def check_frozen_cast_inputs(source_path: Path, source_bytes: bytes, cast: CastInputs,
                             expected_sha: str | None = None) -> tuple[dict | None, dict | None]:
    """If exporting a portable package, consume exactly its reviewed inputs."""
    import text_handoff as handoff
    folder = source_path.parent
    manifest = folder / handoff.MANIFEST
    if source_path.name != handoff.MD or not manifest.is_file():
        if expected_sha is not None or manifest.is_file() and handoff.load(manifest).get("schema") in handoff.CUT_REVIEW_SCHEMAS:
            raise ValueError("本次导出已绑定文字包回执，须传入对应完整文字包的分镜.md")
        return None, None
    raw = (folder / handoff.MANIFEST).read_bytes()
    info = json.loads(raw.decode("utf-8-sig"))
    actual_sha = transaction.digest(raw)
    if expected_sha is not None and expected_sha != actual_sha:
        raise ValueError("最终导出的文字包与采用的文字回执 SHA-256 不符")
    receipt = handoff.check_files(folder, actual_sha, for_production=True,
                                  original=cast.original if info["schema"] in handoff.CUT_REVIEW_SCHEMAS else None)
    if (info["files"].get(handoff.MD) != transaction.digest(source_bytes)
            or info["source"]["sha256"] != cast.source_sha256
            or info["files"].get(handoff.CAST) != cast.ledger_sha256
            or info["files"].get(handoff.QUEUE) != cast.queue_sha256):
        raise ValueError("当前基础分镜、原文指纹、出镜证据或生图队列与已冻结文字包不一致，请复核后重新冻结")
    return receipt, info.get("source_scene_order") if info["schema"] in handoff.SCENE_SCHEMAS else None


def check_rendered_scene_order(base_md, rendered_md, cast, packet, witness):
    """Guard the bytes about to be published, after catalog and layout projection."""
    import text_handoff as handoff
    from source_scene_order import storyboard_scene_order

    if packet is not None and packet["schema"] not in handoff.SCENE_SCHEMAS and cast.original is None:
        # Old signed SoulInk packets used standalone episode and scene headings.
        # Preserve every occurrence without applying the V8 screenplay parser to
        # prose or quotations that these packets never agreed to validate.
        headings = re.compile(r"^(?:第\d+集|\d+-\d+[A-Za-z]?)[ \t]*\r?$", re.MULTILINE)
        if headings.findall(rendered_md) != headings.findall(base_md):
            raise ValueError("最终渲染改变了旧签稿中的集号、场号或物理场序")
        return "NOT_RECORDED_UNDER_V8"
    if storyboard_scene_order(rendered_md) != storyboard_scene_order(base_md):
        raise ValueError("最终渲染改变了定稿中的集号、场号或物理场序")
    base_scope = sorted(handoff.episode_parts(base_md))
    scope = handoff.episodes(cast.episode_scope) if cast.episode_scope is not None else base_scope
    if scope != base_scope:
        raise ValueError("最终导出集范围与导演配置不一致")
    if cast.original is not None:
        authoritative = handoff.build_source_scene_order(
            cast.original, cast.source_sha256, scope, legacy_docx=packet is not None and packet["schema"] not in handoff.CUT_REVIEW_SCHEMAS)
        if witness is not None and witness != authoritative:
            raise ValueError("原剧本的场序证据与冻结记录不符")
        witness = authoritative
    if witness is None:
        raise ValueError("最终导出缺少原剧本场序证据")
    handoff.verify_scene_order(witness, rendered_md, cast.source_sha256, scope)
    method = "VERIFIED_FROM_ORIGINAL" if cast.original else "VERIFIED_FROM_V8_WITNESS"
    return handoff.scene_order_receipt(witness, method)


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
    transaction.validate_tree(folder, transaction.snapshot_for(name, markdown, images), file_digest)


def publish(folder: Path, name: str, markdown: bytes, images: list[ApprovedImage], file_digest,
            previous: dict | None = None) -> dict:
    return transaction.publish_incremental(folder, name, markdown, images, file_digest, previous)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--layout-plan", type=Path, help="启用站位图时提供已审定的计划，默认使用文字锚点")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--title")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cap", type=int, default=timing_rules.MAXIMUM_SEGMENT_SECONDS)
    parser.add_argument("--project-config", type=Path, help="开工锁定的导演配置，核对站位模式、成片画幅与片长范围")
    parser.add_argument("--cast-coverage", type=Path, help="逐镜出镜人物证据，默认读取文字包 state/cast_coverage.json")
    parser.add_argument("--batch", type=Path, help="导演生图队列，默认读取出镜证据同目录的 base_image_prompt_batch.json")
    parser.add_argument("--original", type=Path, help="旧配置缺少原文指纹时提供实际原剧本")
    parser.add_argument("--expect-handoff-sha256", help="制图接收的文字包回执 SHA-256，正式导出沿用")
    parser.add_argument("--gate-waivers", type=Path, help="兼容旧文字阶段待办记录；成品核验须通过全部硬门禁")
    parser.add_argument("--facts", type=Path, help="已审实图外观表 visual_facts.json")
    parser.add_argument("--work-dir", type=Path, help="V12 试样与回执所在的 image-production 目录")
    parser.add_argument("--receipts", type=Path, help="V12 须提供实际回执或使用工作目录的 receipts。旧版可选。核对实际生图执行回执（run-result.json 或目录），拦截衍生图误走纯 T2I")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify-only", action="store_true", help="在原路径核验绑定与审图证据，仅输出 JSON")
    mode.add_argument("--recover-only", action="store_true", help="只恢复中断的发布，只需 --output")
    parser.add_argument("--previous-receipt", type=Path, help="无发布台账的旧包首次修订时提供旧验收快照 JSON")
    args = parser.parse_args()
    if not timing_rules.MINIMUM_SEGMENT_SECONDS <= args.cap <= timing_rules.MAXIMUM_SEGMENT_SECONDS:
        parser.error(f"--cap 必须在 {timing_rules.MINIMUM_SEGMENT_SECONDS}–{timing_rules.MAXIMUM_SEGMENT_SECONDS} 秒")
    if not args.recover_only and not all((args.source, args.manifest, args.title)):
        parser.error("核验及发布需要 --source、--manifest、--title")

    try:
        records = load_skill_module("gpt-image25-asset-workflow/scripts/validate_records.py")
        output = args.output.absolute()
        if args.recover_only:
            with transaction.locked(output) as state:
                recovered = transaction.recover(output, state, records.file_digest)
            print(json.dumps({"status": "PASS", "recovered": recovered}))
            return 0
        title = WINDOWS_INVALID.sub("－", args.title).strip(" .")
        if not title:
            raise ValueError("--title 需要有效剧名")
        director = load_skill_module("ai-director-workflow/scripts/apply_layout_bindings_v2_26.py")
        quality = load_skill_module("ai-director-workflow/scripts/humanoid_prompt_quality.py")
        cap = args.cap
        video_aspect_ratio = None
        config = {}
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
        allow_repeated = args.original is not None or (
            args.source.name == "分镜.md" and (args.source.parent / "handoff.json").is_file()
        )
        layout_report = None
        if args.layout_plan is None:
            native_md = source.decode("utf-8-sig")
            director.validate_source(native_md, allow_repeated_scenes=allow_repeated)
        else:
            plan = records.load(args.layout_plan)
            native_md, layout_report = director.render(
                source, plan, args.layout_plan.parent, "final", allow_repeated_scenes=allow_repeated
            )
        lines, fragments = director.source_fragments(native_md)
        if layout_report is None:
            lines = [director.render_catalog(line, []) if line.startswith(("场景：", "人物：", "道具：")) else line
                     for line in lines]
        fact_path = args.facts
        if fact_path is None:
            candidates = [p.parent / "visual_facts.json" for p in (args.project_config, args.manifest) if p]
            fact_path = next((p for p in candidates if p.is_file()), None)
        facts = records.load(fact_path) if fact_path is not None else {}
        if (not isinstance(facts, dict) or
                any(not isinstance(row, dict) or not isinstance(row.get("absent", []), list)
                    or any(not isinstance(item, str) or not item for item in row.get("absent", []))
                    for row in facts.values())):
            raise ValueError("实图外观表须为以逻辑引用名为键、含可选 absent 字符串数组的对象")
        markdown, references = project_markdown(lines, fragments, cap, quality, video_aspect_ratio,
                                                quality.load_waivers(args.gate_waivers), facts)
        manifest = records.load(args.manifest)
        if not isinstance(manifest, dict):
            raise ValueError("制图清单须为 JSON 对象")
        receipt_values = [v for v in (args.expect_handoff_sha256, manifest.get("text_handoff_sha256")) if v is not None]
        if any(not isinstance(v, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", v) for v in receipt_values):
            raise ValueError("文字交接回执须为 64 位 SHA-256")
        if len({v.lower() for v in receipt_values}) > 1:
            raise ValueError("指定文字回执与制图清单的文字回执不一致")
        expected_sha = receipt_values[0].lower() if receipt_values else None
        cast = read_cast_inputs(args, config, records)
        packet, scene_witness = check_frozen_cast_inputs(args.source, source, cast, expected_sha)
        scene_review = check_rendered_scene_order(source.decode("utf-8-sig"), markdown, cast, packet, scene_witness)
        packet_sha = packet["sha256"] if packet else None
        sys.path.insert(0, str(SKILLS / "ai-director-workflow" / "scripts"))
        from cast_coverage import validate_cast_coverage
        import text_handoff as handoff
        v12 = bool(packet and packet["schema"] == handoff.SCHEMA)
        if not v12 and (config.get("handoff_version") == 12 or manifest.get("review_protocol") == "humanoid-review/v12"
                        or any("casting_design" in row for row in cast.queue)):
            raise ValueError("V12 制图须从匹配的完整文字包导出，不能改用旧式裸稿绕开审图")
        if v12:
            from batch_review_evidence import check_rendered_episodes
            from release_audit import reviewed_queue, audit_production, production_root
            frozen = args.source.parent
            if args.project_config and args.project_config.read_bytes() != (frozen / handoff.CONFIG).read_bytes():
                raise ValueError("导出开工配置与 V12 冻结包不符")
            if (frozen / handoff.PLAN).exists() != bool(args.layout_plan):
                raise ValueError("V12 站位模式与文字包不符")
            if manifest.get("text_handoff_sha256") != packet_sha:
                raise ValueError("V12 采用清单须绑定本版文字包 SHA-256")
            check_rendered_episodes(source.decode("utf-8-sig"), markdown, native_md,
                                    frozen_plan=frozen / handoff.PLAN, source_bytes=source)
        elif packet and packet["schema"] in handoff.CUT_REVIEW_SCHEMAS:
            from batch_review_evidence import rendered_shots
            reviewed = rendered_shots(source.decode("utf-8-sig"))
            if list(rendered_shots(markdown).items()) != list(reviewed.items()):
                raise ValueError("最终渲染改变了独审签收的镜文、镜序或时窗")
        coverage = validate_cast_coverage(cast.ledger, markdown, cast.queue, cast.source_sha256, source_path=cast.original,
                                          legacy_docx=packet is not None and packet["schema"] not in handoff.CUT_REVIEW_SCHEMAS)
        design_queue = cast.queue
        if v12:
            config = handoff.load(frozen / handoff.CONFIG)
            work = production_root(args.manifest, args.receipts, args.work_dir)
            args.receipts = args.receipts or work / "receipts"
            design_queue = reviewed_queue(frozen, args.manifest, args.receipts, work)
        if packet_sha is None:
            uses = handoff.collect_usage(handoff.episode_parts(source.decode("utf-8-sig")))
            design_queue = handoff.queue_rows(cast.queue, records.load(cast.registry) if cast.registry else None,
                                              uses, cast=cast.ledger)
            handoff.check_prompt_batch(design_queue, {"image_aesthetic_profile": cast.aesthetic_profile})
        images = index_approved_images(manifest, args.manifest.parent, layout_report, records)
        cast_images = records.validate_cast_images(manifest, cast.ledger, design_queue, require_approved=True,
                                                 manifest_base=args.manifest.parent,
                                                 current_casting=packet is None or packet["schema"] in handoff.FEATURED_SCHEMAS,
                                                 strict_review=v12)
        receipt_audit = None
        if v12:
            receipt_audit = audit_production(design_queue, config, args.manifest, args.receipts)
        elif args.receipts is not None:
            submission_mod = load_skill_module("gpt-image25-asset-workflow/scripts/submission_checks.py")
            receipt_audit = submission_mod.verify_execution_receipts(
                design_queue, args.receipts, require_all_derived=True,
                manifest_path=args.manifest if packet and packet["schema"] in handoff.ROUTING_SCHEMAS else None,
            )
        selected = collect_referenced_images(references, images)
        parent_only_retained = sorted(set(images) - set(references))
        md_name = f"{title}_全剧提示词_最终版.md"
        md_bytes = markdown.encode("utf-8")
        summary = {
            "status": "PASS",
            "segments": len(fragments),
            "unique_references": len(references),
            "images": len(selected),
            "manifest_approved_assets": len(images),
            "parent_only_masters_retained_count": len(parent_only_retained),
            "parent_only_masters_retained": parent_only_retained[:30],
            "layout_images": len(layout_report["verified_files"]) if layout_report is not None else 0,
            "source_scene_order": scene_review,
            "cast_coverage": coverage,
            "cast_images": cast_images,
            "cast_coverage_sha256": cast.ledger_sha256,
            "image_queue_sha256": cast.queue_sha256,
        }
        if receipt_audit is not None:
            summary["execution_receipts"] = receipt_audit
        summary["batch_cut_review"] = packet.get("batch_cut_review", "NOT_RECORDED_UNDER_V9") if packet else "UNSIGNED_INPUT"
        if packet_sha is not None:
            summary["text_handoff_sha256"] = packet_sha
        if args.verify_only:
            summary.update(mode="verify-only", source_sha256=transaction.digest(source),
                           snapshot=transaction.snapshot_for(md_name, md_bytes, selected),
                           bindings={ref: str(images[ref].path.resolve()) for ref in references}, images_written=0)
        else:
            previous = None
            if args.previous_receipt:
                receipt = transaction.read_json(args.previous_receipt)
                previous = transaction.validate_snapshot(receipt.get("snapshot", receipt) if isinstance(receipt, dict) else receipt)
            summary.update(publish(output, md_name, md_bytes, selected, records.file_digest, previous),
                           mode="published", md=str(output / md_name), image_directory=str(output / "引用图片"))
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError, ImportError) as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
