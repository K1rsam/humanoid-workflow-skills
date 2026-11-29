#!/usr/bin/env python3
"""Release-surface, domain-status and asset-resolution contract gate.

Internal state may legitimately contain source paths and working directories;
the release allowlist may not.  Strict domain checks activate only for the new
machine-continuity contract (or an explicit V2.21.1 strict flag), preserving
read compatibility with older archived projects.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path


PUBLIC_TEXT_SUFFIXES = {".md", ".txt", ".json", ".csv", ".yaml", ".yml"}
PUBLIC_DIRS = {"episodes", "deliverables", "delivery", "release", "reports", "qa", "state"}
INTERNAL_ONLY_DIRS = {"checkpoints", "cache", "_tmp", "tmp", "raw_cards", "__pycache__"}
DOMAIN_FIELDS = (
    "text_contract_status", "media_validation_status",
    "release_status", "continuity_claim",
)
TEXT_STATUS_ALLOWED = {"TEXT_STRUCTURAL_PASS"}
MEDIA_STATUS_ALLOWED = {"MEDIA_CONTINUITY_UNVERIFIED", "MEDIA_CONTINUITY_PASS", "NOT_APPLICABLE"}
RELEASE_STATUS_ALLOWED = {"TEXT_READY", "TEXT_READY_LAYOUT_PENDING", "READY_FOR_GENERATION", "READY_FOR_RELEASE", "RELEASED"}
CONTINUITY_CLAIM_ALLOWED = {
    "TEXT_STATE_AND_EDIT_INTERFACE_VALIDATED_MEDIA_UNVERIFIED",
    "TEXT_AND_MEDIA_CONTINUITY_VALIDATED",
    "NOT_APPLICABLE",
}


def _load(path: Path, default=None):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return default


def _strict(cfg: dict) -> bool:
    mode = str(
        cfg.get("strict_mode") or cfg.get("workflow_strict_mode")
        or cfg.get("workflow_version") or cfg.get("base_workflow_version")
        or cfg.get("platform_profile_version") or ""
    ).upper()
    return bool(cfg.get("machine_continuity_gates_required")) or "2.21.1" in mode


def public_text_files(root: Path) -> list[Path]:
    manifest_path = root / "state" / "release_manifest.json"
    manifest = _load(manifest_path, {}) or {}
    listed = manifest.get("files") or manifest.get("release_files")
    if isinstance(listed, list):
        files = [manifest_path] if manifest_path.is_file() else []
        for item in listed:
            raw = item.get("path") if isinstance(item, dict) else item
            if not raw:
                continue
            path = Path(str(raw))
            candidate = path if path.is_absolute() else root / path
            if candidate.is_file() and candidate.suffix.lower() in PUBLIC_TEXT_SUFFIXES:
                files.append(candidate)
        return sorted(set(files), key=lambda path: str(path).lower())

    files = [
        path for path in root.iterdir()
        if path.is_file() and path.suffix.lower() in PUBLIC_TEXT_SUFFIXES
    ]
    for dirname in PUBLIC_DIRS:
        directory = root / dirname
        if directory.exists():
            files.extend(
                path for path in directory.rglob("*")
                if path.is_file() and path.suffix.lower() in PUBLIC_TEXT_SUFFIXES
                and not any(part.lower() in INTERNAL_ONLY_DIRS for part in path.relative_to(directory).parts[:-1])
            )
    # Stable ordering and de-duplication matters for deterministic reports.
    return sorted(set(files), key=lambda path: str(path).lower())


def scan_release_text(path: Path, text: str, username: str | None = None) -> list[dict]:
    issues = []
    rel = str(path)
    if re.search(r"(?i)(?:^|[.\\/])raw(?:[.\\/]|$)|\.raw\.", path.name):
        issues.append({"code": "RELEASE_RAW_ARTIFACT_LEAK", "file": rel})
    if re.search(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][^\s<>\"|]+", text):
        issues.append({"code": "RELEASE_ABSOLUTE_WINDOWS_PATH_LEAK", "file": rel})
    if re.search(r"(?i)(?:^|[\\/])(?:_?tmp|cache|__pycache__|raw)(?:[\\/]|$)", text):
        issues.append({"code": "RELEASE_WORK_PATH_LEAK", "file": rel})
    if re.search(r"(?i)\.raw\.md\b|(?:raw_path|cache_path|tmp_path)\s*[\"']?\s*[:=]", text):
        issues.append({"code": "RELEASE_RAW_ARTIFACT_LEAK", "file": rel})
    current_user = str(username or os.getenv("USERNAME") or "").strip()
    if current_user:
        user_pattern = re.escape(current_user)
        if re.search(rf"(?i)(?:user(?:name)?|用户名)\s*[:=：]\s*[\"']?{user_pattern}\b", text):
            issues.append({"code": "RELEASE_LOCAL_USERNAME_LEAK", "file": rel})
    return issues


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _status_pass(document) -> bool:
    return isinstance(document, dict) and str(
        document.get("status") or document.get("result") or ""
    ).upper() in {"PASS", "LOCKED", "OK"}


def _formal_targets(document: dict) -> tuple[list[tuple[str, str]], bool]:
    """Return (relative path, expected sha) pairs and whether evidence existed."""
    targets = []
    evidence_present = False
    artifacts = document.get("formal_artifacts")
    if isinstance(artifacts, list):
        evidence_present = True
        for item in artifacts:
            if isinstance(item, dict) and item.get("path") and (item.get("sha256") or item.get("formal_sha256")):
                targets.append((str(item["path"]), str(item.get("sha256") or item.get("formal_sha256"))))

    hashes = document.get("formal_sha256")
    file_map = document.get("formal_files") or document.get("formal_file_map") or {}
    if isinstance(hashes, str):
        evidence_present = True
        path = document.get("formal_file") or document.get("formal_path")
        if path:
            targets.append((str(path), hashes))
    elif isinstance(hashes, dict):
        evidence_present = True
        normalized_map = {}
        if isinstance(file_map, dict):
            normalized_map = {str(key): str(value) for key, value in file_map.items()}
        elif isinstance(file_map, list):
            for item in file_map:
                if not isinstance(item, dict):
                    continue
                key = item.get("segment_id") or item.get("card_id") or item.get("id")
                value = item.get("path") or item.get("file")
                if key is not None and value:
                    normalized_map[str(key)] = str(value)
        for key, expected in hashes.items():
            targets.append((normalized_map.get(str(key), str(key)), str(expected)))
    return targets, evidence_present


def validate_report_formal_hashes(root: Path, files: list[Path], strict: bool) -> list[dict]:
    issues = []
    for path in files:
        if path.suffix.lower() != ".json":
            continue
        document = _load(path)
        if not isinstance(document, dict):
            continue
        targets, evidence_present = _formal_targets(document)
        looks_like_qa = bool(re.search(r"(?i)(?:qa|quality|report|报告|校验)", path.stem))
        if strict and looks_like_qa and _status_pass(document) and not evidence_present:
            issues.append({"code": "RELEASE_QA_FORMAL_SHA_MISSING", "file": str(path)})
        if evidence_present and not targets:
            issues.append({"code": "RELEASE_FORMAL_SHA_TARGET_UNRESOLVED", "file": str(path), "target": "?"})
        for raw_target, expected in targets:
            target = Path(raw_target)
            if target.is_absolute():
                # Absolute paths are independently rejected on the release
                # surface; resolve them only to prove staleness if possible.
                resolved = target
            else:
                resolved = root / target
                # The runtime graph intentionally keys formal_sha256 by stable
                # card id rather than by a release path. Resolve that compact
                # key only when it maps to exactly one formal card; ambiguity
                # still fails closed below.
                if not resolved.is_file() and len(target.parts) == 1 and not target.suffix:
                    matches = list((root / "episodes").glob(f"EP*/cards/{raw_target}.md"))
                    if len(matches) == 1:
                        resolved = matches[0]
            if not resolved.exists() or not resolved.is_file():
                issues.append({
                    "code": "RELEASE_FORMAL_SHA_TARGET_UNRESOLVED",
                    "file": str(path), "target": raw_target,
                })
                continue
            actual = _sha256(resolved)
            expected_clean = expected.lower().removeprefix("sha256:")
            if actual != expected_clean:
                issues.append({
                    "code": "RELEASE_FORMAL_SHA_STALE", "file": str(path),
                    "target": raw_target, "expected": expected_clean,
                    "actual": actual,
                })
    return issues


def validate_domain_status(state: Path, strict: bool) -> list[dict]:
    if not strict:
        return []
    sources = []
    for name in ("release_contract.json", "release_manifest.json", "calibration_state.json", "integrity_report.json"):
        document = _load(state / name)
        if isinstance(document, dict):
            sources.append((name, document))
    merged = {}
    for _name, document in sources:
        for field in DOMAIN_FIELDS:
            if field in document and field not in merged:
                merged[field] = document[field]
        domain = document.get("domain_status")
        if isinstance(domain, dict):
            for field in DOMAIN_FIELDS:
                if field in domain and field not in merged:
                    merged[field] = domain[field]
    missing = [field for field in DOMAIN_FIELDS if merged.get(field) in (None, "", {})]
    issues = []
    if missing:
        issues.append({"code": "DOMAIN_STATUS_FIELDS_MISSING", "fields": missing})
    for name, document in sources:
        status = str(document.get("status") or "").upper()
        has_scope = any(field in document for field in DOMAIN_FIELDS) or isinstance(document.get("domain_status"), dict)
        if status in {"PASS", "LOCKED"} and not has_scope:
            issues.append({"code": "UNSCOPED_MACHINE_STATUS", "file": name, "status": status})
    continuity_claim = merged.get("continuity_claim")
    if isinstance(continuity_claim, str) and continuity_claim.upper() in {"PASS", "LOCKED"}:
        issues.append({"code": "CONTINUITY_CLAIM_UNSCOPED"})
    def status_value(value):
        if isinstance(value, dict):
            return str(value.get("status") or value.get("value") or "").upper()
        return str(value or "").upper()
    if merged.get("text_contract_status") not in (None, "", {}):
        value = status_value(merged["text_contract_status"])
        if value not in TEXT_STATUS_ALLOWED:
            issues.append({"code": "TEXT_CONTRACT_STATUS_NOT_PASS", "actual": value, "allowed": sorted(TEXT_STATUS_ALLOWED)})
    if merged.get("media_validation_status") not in (None, "", {}):
        value = status_value(merged["media_validation_status"])
        if value not in MEDIA_STATUS_ALLOWED:
            issues.append({"code": "MEDIA_VALIDATION_STATUS_FAIL", "actual": value, "allowed": sorted(MEDIA_STATUS_ALLOWED)})
    if merged.get("release_status") not in (None, "", {}):
        value = status_value(merged["release_status"])
        if value not in RELEASE_STATUS_ALLOWED:
            issues.append({"code": "RELEASE_STATUS_NOT_PASS", "actual": value, "allowed": sorted(RELEASE_STATUS_ALLOWED)})
    if status_value(merged.get("release_status")) in {"TEXT_READY", "TEXT_READY_LAYOUT_PENDING"}:
        if status_value(merged.get("media_validation_status")) != "MEDIA_CONTINUITY_UNVERIFIED":
            issues.append({"code": "PENDING_LAYOUT_CANNOT_CLAIM_MEDIA_PASS"})
        if status_value(continuity_claim) != "TEXT_STATE_AND_EDIT_INTERFACE_VALIDATED_MEDIA_UNVERIFIED":
            issues.append({"code": "PENDING_LAYOUT_REQUIRES_TEXT_ONLY_CLAIM"})
    if continuity_claim not in (None, "", {}):
        value = status_value(continuity_claim)
        if value not in CONTINUITY_CLAIM_ALLOWED:
            issues.append({"code": "CONTINUITY_CLAIM_NOT_MACHINE_VERIFIED", "actual": value, "allowed": sorted(CONTINUITY_CLAIM_ALLOWED)})
    return issues


def _find_field(documents: list[dict], name: str):
    def walk(value):
        if isinstance(value, dict):
            if name in value:
                return value[name]
            for child in value.values():
                found = walk(child)
                if found is not None:
                    return found
        elif isinstance(value, list):
            for child in value:
                found = walk(child)
                if found is not None:
                    return found
        return None
    for document in documents:
        found = walk(document)
        if found is not None:
            return found
    return None


def _coverage_value(value):
    raw = value.get("value", value.get("coverage")) if isinstance(value, dict) else value
    try:
        numeric = float(raw)
    except (TypeError, ValueError):
        return None
    return numeric / 100.0 if numeric > 1.0 else numeric


def _resolution_records(documents: list[dict]) -> list[dict]:
    for key in ("asset_resolution_records", "resolved_assets", "resolved_asset_records"):
        value = _find_field(documents, key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            return [
                {"handle": handle, **item} if isinstance(item, dict) else {"handle": handle, "value": item}
                for handle, item in value.items()
            ]
    return []


def _record_has_real_evidence(root: Path, record: dict) -> bool:
    if any(record.get(key) not in (None, "") for key in ("platform_asset_id", "uploaded_asset_id", "media_asset_id")):
        return True
    for key in ("resolved_file", "file_path", "asset_file"):
        raw = record.get(key)
        if not raw:
            continue
        path = Path(str(raw))
        resolved = path if path.is_absolute() else root / path
        if resolved.exists() and resolved.is_file():
            return True
    return False


def validate_asset_coverage(root: Path, state: Path, strict: bool) -> list[dict]:
    if not strict:
        return []
    documents = [
        document for document in (
            _load(state / "coverage_ledger.json", {}),
            _load(state / "asset_context.json", {}),
            _load(state / "release_contract.json", {}),
        ) if isinstance(document, dict)
    ]
    tag = _find_field(documents, "tag_syntax_coverage")
    resolved = _find_field(documents, "resolved_asset_coverage")
    issues = []
    missing = []
    if tag is None:
        missing.append("tag_syntax_coverage")
    if resolved is None:
        missing.append("resolved_asset_coverage")
    if missing:
        issues.append({"code": "ASSET_COVERAGE_FIELDS_MISSING", "fields": missing})
        return issues

    if isinstance(resolved, dict):
        provenance = str(resolved.get("basis") or resolved.get("derived_from") or "").upper()
        if provenance in {"TAG_SYNTAX", "TAG_SYNTAX_COVERAGE", "HANDLE_COVERAGE", "LOGICAL_HANDLE_COVERAGE"}:
            issues.append({"code": "ASSET_COVERAGE_DOMAIN_CONFLATION"})
    resolved_value = _coverage_value(resolved)
    records = _resolution_records(documents)
    valid_records = [record for record in records if _record_has_real_evidence(root, record)]
    required_count = None
    if isinstance(resolved, dict):
        required_count = resolved.get("required_count") or resolved.get("denominator")
    if required_count is None:
        required_count = _find_field(documents, "required_asset_count")
    try:
        required_count = int(required_count) if required_count is not None else None
    except (TypeError, ValueError):
        required_count = None

    if resolved_value is not None and resolved_value > 0:
        if not records or not valid_records:
            issues.append({"code": "RESOLVED_ASSET_COVERAGE_WITHOUT_EVIDENCE"})
        elif resolved_value >= 1.0 - 1e-9 and len(valid_records) != len(records):
            issues.append({"code": "RESOLVED_ASSET_COVERAGE_FALSE_100"})
        if resolved_value >= 1.0 - 1e-9 and required_count is not None and required_count > len(valid_records):
            issues.append({
                "code": "RESOLVED_ASSET_COVERAGE_FALSE_100",
                "required_count": required_count, "evidence_count": len(valid_records),
            })
    return issues


def validate_runtime_release(root: Path, state: Path, manifest: dict, strict: bool) -> list[dict]:
    if not strict:
        return []
    cfg = _load(state / "project_config.json", {}) or {}
    mode = " ".join(
        str(cfg.get(key) or "")
        for key in ("strict_mode", "workflow_strict_mode", "workflow_version", "base_workflow_version")
    ).upper()
    if cfg.get("runtime_feasibility_required") is not True and "2.21.1" not in mode:
        return []
    required = {
        "state/temporal_beat_graph.json",
        "state/runtime_feasibility_report.json",
    }
    listed_raw = manifest.get("files") or manifest.get("release_files") or []
    listed = set()
    if isinstance(listed_raw, list):
        for item in listed_raw:
            value = item.get("path") if isinstance(item, dict) else item
            if value:
                listed.add(str(value).replace("\\", "/").removeprefix("./"))
    issues = []
    missing = sorted(required - listed)
    if missing:
        issues.append({"code": "RUNTIME_RELEASE_ARTIFACT_NOT_LISTED", "targets": missing})
    for relative in sorted(required):
        if not (root / relative).is_file():
            issues.append({"code": "RUNTIME_RELEASE_ARTIFACT_MISSING", "target": relative})
    if issues:
        return issues
    try:
        from runtime_critical_path_gate import evaluate_project as evaluate_runtime_project
        runtime = evaluate_runtime_project(root, require_stored_report=True)
    except Exception as exc:  # release must fail closed if the gate cannot load
        return [{"code": "RUNTIME_RELEASE_GATE_ERROR", "detail": str(exc)}]
    if runtime.get("status") != "PASS":
        issues.extend({
            "code": item.get("code", "RUNTIME_RELEASE_NOT_PASS"),
            "target": item.get("scope", "project"),
        } for item in runtime.get("issues", []))
    return issues


def evaluate_project(project_root: str | Path) -> dict:
    root = Path(project_root)
    state = root / "state"
    cfg = _load(state / "project_config.json", {}) or {}
    strict = _strict(cfg)
    files = public_text_files(root)
    issues = []
    manifest = _load(state / "release_manifest.json", {}) or {}
    listed = manifest.get("files") or manifest.get("release_files")
    if isinstance(listed, list):
        for item in listed:
            raw = item.get("path") if isinstance(item, dict) else item
            if not raw:
                continue
            path = Path(str(raw))
            candidate = path if path.is_absolute() else root / path
            if not candidate.is_file():
                issues.append({"code": "RELEASE_MANIFEST_FILE_MISSING", "target": str(raw)})
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        issues.extend(scan_release_text(path.relative_to(root), text))
    issues.extend(validate_report_formal_hashes(root, files, strict))
    issues.extend(validate_domain_status(state, strict))
    issues.extend(validate_asset_coverage(root, state, strict))
    issues.extend(validate_runtime_release(root, state, manifest, strict))
    return {
        "status": "PASS" if not issues else "FAIL",
        "strict": strict,
        "scanned_public_text_files": len(files),
        "issues": issues,
    }


def main():
    parser = argparse.ArgumentParser(description="Release contract gate")
    parser.add_argument("--project", required=True)
    parser.add_argument("--report")
    args = parser.parse_args()
    result = evaluate_project(args.project)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
