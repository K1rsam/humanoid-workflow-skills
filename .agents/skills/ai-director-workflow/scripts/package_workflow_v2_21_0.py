#!/usr/bin/env python3
"""Create a clean, deterministic AI Director V2.26.0 + SoulInk v28 workflow ZIP.

The script filename is retained for compatibility with existing launchers.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = "AI_Director_V2_26_0_SoulInk_v28"
DEFAULT_OUTPUT = ROOT / "output" / "ai_director_codex_workflow_v2_26_0_soulink_v28.zip"
TOP_FILES = ("SKILL.md", "AGENTS.md", "README.md", "INSTALL.md", "VERSION.md", "CHANGELOG.md")
DOC_FILES = {
    "ACTION_CINEMA_RESEARCH_SYNTHESIS.md",
    "ACTION_IMPACT_REACTION_RESEARCH_SYNTHESIS.md",
    "ACTION_REFERENCE_SOURCE_INDEX.md",
    "ARCHITECTURE.md",
    "EXTERNAL_DIRECTOR_TEMPLATE_ANALYSIS.md",
    "EXTERNAL_DIRECTOR_TEMPLATE_ANALYSIS_V2.md",
    "EXTERNAL_DIRECTOR_TEMPLATE_FULL_D_ANALYSIS.md",
    "LOCKED_REQUIREMENTS.md",
    "PERMISSION_MATRIX.md",
    "PIPELINE_FLOW.md",
    "STORYBOARD_OUTPUT_EXAMPLE.md",
    "XIANXIA_VFX_ACTION_RESEARCH_SYNTHESIS.md",
    "XIANXIA_VFX_REFERENCE_SOURCE_INDEX.md",
    "V2_21_0_UPGRADE_AND_PERFORMANCE.md",
    "V2_21_0_TEST_REPORT.md",
    "V2_21_1_TEST_REPORT.md",
    "V2_21_1_THREE_SKILL_FUSION_REPORT.md",
}
OBSOLETE_SCRIPT_NAMES = {
    "enforce_shot_segment_format_v2_20_12.py",
    "qa_shot_segment_format_v2_20_12.py",
    "qa_long_dialogue_semantic_cut_v2_19_11.py",
}


def allowed_script(path: Path) -> bool:
    name = path.name
    if name in OBSOLETE_SCRIPT_NAMES or name == "self_test.py":
        return False
    if name.startswith("build_") or name.startswith("migrate_") or name.startswith("register_"):
        return False
    if name.startswith("package_workflow_v2_") and name != "package_workflow_v2_21_0.py":
        return False
    if name.startswith("self_test_v2_") and name != "self_test_v2_21_0.py":
        return False
    return path.suffix.lower() in {".py", ".ps1"}


def allowed_reference(path: Path) -> bool:
    name = path.name
    if name in {"output_format.md", "shot_segment_separator_duration_v2_20_12.md"}:
        return False
    if re.fullmatch(r"output_format_v2_.+\.md", name):
        return name == "output_format_v2_21_0.md"
    return path.is_file()


def allowed_skill_file(path: Path) -> bool:
    if any(part in {"__pycache__", ".pytest_cache"} for part in path.parts):
        return False
    if path.suffix.lower() in {".pyc", ".pyo"}:
        return False
    if path.name == "single_relation_balance_knowledge_v2_20_5.md":
        return False
    if re.fullmatch(r"output_format_v2_.+\.md", path.name):
        return path.name == "output_format_v2_21_0.md"
    return path.is_file()


def collect() -> list[Path]:
    paths: set[Path] = set()
    for name in TOP_FILES:
        path = ROOT / name
        if not path.is_file():
            raise RuntimeError(f"required file missing: {name}")
        paths.add(path)
    for path in (ROOT / ".agents" / "skills").rglob("*"):
        if allowed_skill_file(path):
            paths.add(path)
    for directory in ("config", "schemas", "tools", "tests"):
        iterator = (ROOT / directory).rglob("*") if directory == "tests" else (ROOT / directory).glob("*")
        for path in iterator:
            if path.is_file() and path.suffix.lower() not in {".pyc", ".pyo"}:
                paths.add(path)
    for path in (ROOT / "scripts").glob("*"):
        if path.is_file() and allowed_script(path):
            paths.add(path)
    for path in (ROOT / "references").glob("*"):
        if allowed_reference(path):
            paths.add(path)
    for name in DOC_FILES:
        path = ROOT / "docs" / name
        if path.is_file():
            paths.add(path)
    return sorted(paths, key=lambda item: item.relative_to(ROOT).as_posix())


def audit(paths: list[Path]) -> None:
    relative = {path.relative_to(ROOT).as_posix() for path in paths}
    required = {
        "references/md_first_layout_v2_26.md",
        "scripts/apply_layout_bindings_v2_26.py",
        "tests/test_md_first_layout_v2_26.py",
        "references/pacing_v21.md",
        "references/pacing_v21_source.txt",
        "references/pacing_v21_provenance.json",
        "tests/test_pacing_v21_original_template.py",
        "references/lighting_material_v21.md",
        "references/lighting_v21_provenance.json",
        "tests/test_lighting_v21_original_template.py",
        "references/current_rules_v2_21_0.md",
        "references/output_format_v2_21_0.md",
        "references/hard_fail_registry_v2_21_0.md",
        "scripts/enforce_compact_shot_format_v2_21_0.py",
        "scripts/qa_compact_shot_format_v2_21_0.py",
        "scripts/finalize_seedance_prompts_batch_v2_21_0.py",
        "scripts/incremental_stage_runner_v2_21_0.py",
        "scripts/runtime_critical_path_gate.py",
        "scripts/qa_direct_execution_semantics_v2_21_1.py",
        "scripts/prompt_control_budget_gate.py",
        "scripts/continuity_edit_gate.py",
        "scripts/release_contract_gate.py",
        "scripts/qa_cinematic_decision_contract_v2_21_1.py",
        "scripts/render_timestamp_shot_prompts_v2_21_1.py",
        "scripts/generated_video_review_gate_v2_21_1.py",
        "references/cinematic_decision_layer_v2_21_1.md",
        "references/timestamp_compilation_view_v2_21_1.md",
        "references/generated_video_review_gate_v2_21_1.md",
        "references/natural_runtime_duration_budget_knowledge.md",
        "tests/test_runtime_critical_path_gate.py",
        "tests/test_init_project_runtime_contract.py",
        "tests/test_direct_execution_semantics_v2_21_1.py",
        "tests/test_single_relation_ratio_v2_21_1.py",
        "tests/test_qa_validate_v221_integration.py",
        "tests/test_v221_forward_regressions.py",
        "tests/test_release_contract_gate.py",
        "tests/test_cinematic_decision_contract_v2_21_1.py",
        "tests/test_timestamp_renderer_v2_21_1.py",
        "tests/test_generated_video_review_gate_v2_21_1.py",
        "tests/test_soulink_asset_documents_v2_22_1.py",
        "tests/test_soulink_storyboard_format_v2_22_6.py",
        ".agents/skills/media-review-remediation-loop/SKILL.md",
        ".agents/skills/17-final-calibration-gate/SKILL.md",
        ".agents/skills/18-soulink-v28-export/SKILL.md",
        ".agents/skills/18-soulink-v28-export/references/output-format.md",
        ".agents/skills/18-soulink-v28-export/scripts/build_natural_timeline.py",
        ".agents/skills/18-soulink-v28-export/scripts/validate.py",
    }
    missing = required - relative
    if missing:
        raise RuntimeError(f"package required files missing: {sorted(missing)}")
    forbidden = [
        name for name in relative
        if "/__pycache__/" in f"/{name}/"
        or "/_tmp/" in f"/{name}/"
        or "/cache/" in f"/{name}/"
        or name.endswith((".raw.md", ".pyc", ".pyo", ".docx", ".pptx"))
        or "output_format_v2_20_12" in name
        or "shot_segment_format_v2_20_12" in name
    ]
    if forbidden:
        raise RuntimeError(f"forbidden package entries: {forbidden[:10]}")
    root_skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    if "调用导演" not in root_skill or "version: 2.27.0" not in root_skill:
        raise RuntimeError("root trigger/version contract missing")


def main() -> int:
    parser = argparse.ArgumentParser(description="Package AI Director V2.26.0 + SoulInk v28")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    destination = Path(args.output).resolve()
    if destination.exists() and not args.overwrite:
        raise SystemExit(f"refusing to overwrite: {destination}")

    files = collect()
    audit(files)
    manifest_lines = []
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        manifest_lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {relative}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            info = zipfile.ZipInfo(f"{PACKAGE_ROOT}/{relative}", (2026, 10, 14, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
        info = zipfile.ZipInfo(f"{PACKAGE_ROOT}/SHA256SUMS.txt", (2026, 10, 14, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        archive.writestr(info, ("\n".join(manifest_lines) + "\n").encode("utf-8"))

    print(f"PASS {destination} files={len(files)} sha256={hashlib.sha256(destination.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
