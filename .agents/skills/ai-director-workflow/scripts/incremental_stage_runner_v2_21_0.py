#!/usr/bin/env python3
"""Content-hash stage runner for dependency-aware V2.21.1 rebuilds.

The compatibility filename remains v2_21_0.

Manifest paths and command placeholders are resolved relative to ``project``.
Use ``workspace:relative/path`` for repository-level inputs or outputs.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import subprocess
import sys
import time
import os
from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[1]


def expand(value: str, project: Path) -> str:
    return value.replace("{python}", sys.executable).replace("{workspace}", str(WORKSPACE)).replace("{project}", str(project))


def resolve_pattern(pattern: str, project: Path) -> tuple[Path, str]:
    if pattern.startswith("workspace:"):
        return WORKSPACE, pattern.removeprefix("workspace:")
    return project, pattern.removeprefix("project:")


def matching_files(patterns: list[str], project: Path) -> list[Path]:
    found: set[Path] = set()
    for pattern in patterns:
        base, relative = resolve_pattern(pattern, project)
        for name in glob.glob(str(base / relative), recursive=True):
            path = Path(name)
            if path.is_file():
                found.add(path.resolve())
    return sorted(found, key=str)


def outputs_exist(patterns: list[str], project: Path) -> bool:
    return bool(patterns) and all(matching_files([pattern], project) for pattern in patterns)


def stage_fingerprint(stage: dict, project: Path, dependency_fingerprints: list[str]) -> str:
    value = hashlib.sha256()
    value.update(json.dumps(stage.get("command", []), ensure_ascii=False).encode("utf-8"))
    for fingerprint in dependency_fingerprints:
        value.update(fingerprint.encode("ascii"))
    for path in matching_files(stage.get("inputs", []), project):
        value.update(str(path).encode("utf-8"))
        value.update(hashlib.sha256(path.read_bytes()).digest())
    return value.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="V2.21.1 dependency-aware incremental stage runner")
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--cache", required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--force-stage", action="append", default=[])
    args = parser.parse_args()

    project = Path(args.project_root).resolve()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    cache_path = Path(args.cache)
    try:
        old_cache = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        old_cache = {"stages": {}}
    old_stages = old_cache.get("stages", {})

    stages = manifest.get("stages", [])
    names = [stage.get("name") for stage in stages]
    if not names or None in names or len(set(names)) != len(names):
        raise SystemExit("INVALID_STAGE_MANIFEST_NAMES")

    records: list[dict] = []
    current: dict[str, dict] = {}
    dirty_names: set[str] = set()
    overall = "PASS"
    for stage in stages:
        name = stage["name"]
        dependencies = stage.get("depends_on", [])
        if any(dependency not in current for dependency in dependencies):
            raise SystemExit(f"INVALID_STAGE_DEPENDENCY:{name}:{dependencies}")
        fingerprints = [current[dependency]["fingerprint"] for dependency in dependencies]
        fingerprint = stage_fingerprint(stage, project, fingerprints)
        dirty = (
            name in args.force_stage
            or any(dependency in dirty_names for dependency in dependencies)
            or old_stages.get(name, {}).get("fingerprint") != fingerprint
            or not outputs_exist(stage.get("outputs", []), project)
        )
        status = "DIRTY" if dirty else "CACHED"
        returncode = 0
        elapsed = 0.0
        if dirty:
            dirty_names.add(name)
            if args.execute:
                command = [expand(str(part), project) for part in stage.get("command", [])]
                if not command:
                    raise SystemExit(f"MISSING_STAGE_COMMAND:{name}")
                started = time.perf_counter()
                environment = os.environ.copy()
                environment["PYTHONIOENCODING"] = "utf-8"
                result = subprocess.run(
                    command,
                    cwd=WORKSPACE,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=environment,
                )
                elapsed = round(time.perf_counter() - started, 4)
                returncode = result.returncode
                status = "PASS" if returncode == 0 and outputs_exist(stage.get("outputs", []), project) else "FAIL"
                if status == "PASS":
                    # A deterministic normalization stage may rewrite one of
                    # its declared inputs. Cache the post-stage content state.
                    fingerprint = stage_fingerprint(stage, project, fingerprints)
                if status == "FAIL":
                    overall = "FAIL"
            else:
                status = "WOULD_RUN"
        record = {
            "name": name,
            "status": status,
            "fingerprint": fingerprint,
            "returncode": returncode,
            "elapsed_seconds": elapsed,
        }
        if args.execute and dirty and returncode:
            record["stdout_tail"] = result.stdout[-800:]
            record["stderr_tail"] = result.stderr[-800:]
        records.append(record)
        current[name] = record
        if overall == "FAIL":
            break

    if args.execute and overall == "PASS":
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps({"workflow_version": "2.21.1", "stages": current}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"workflow_version": "2.21.1", "status": overall, "execute": args.execute, "stages": records}, ensure_ascii=False, indent=2))
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
