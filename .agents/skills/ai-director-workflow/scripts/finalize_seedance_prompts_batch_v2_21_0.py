#!/usr/bin/env python3
"""Parallel, content-addressed wrapper around the mandatory card finalizer.

Every dirty card still runs ``finalize_seedance_prompt.py``. Unchanged cards
whose final output and PASS binding report still exist are safely reused.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FINALIZER = ROOT / "scripts" / "finalize_seedance_prompt.py"


def digest(parts: list[bytes]) -> str:
    value = hashlib.sha256()
    for part in parts:
        value.update(len(part).to_bytes(8, "big"))
        value.update(part)
    return value.hexdigest()


def raw_cards(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    preferred = sorted(root.glob("EP*/*.raw.md"))
    return preferred or sorted(root.rglob("*.raw.md"))


def destinations(path: Path, cards_root: Path, output_root: Path, report_root: Path) -> tuple[Path, Path]:
    relative = Path(path.name) if cards_root.is_file() else path.relative_to(cards_root)
    name = relative.name.removesuffix(".raw.md") + ".md"
    if len(relative.parts) >= 2 and relative.parts[0].upper().startswith("EP"):
        output = output_root / relative.parts[0] / "cards" / name
        report = report_root / relative.parts[0] / (name + ".asset_binding_report.json")
    else:
        output = output_root / relative.parent / name
        report = report_root / relative.parent / (name + ".asset_binding_report.json")
    return output, report


def valid_cached(output: Path, report: Path) -> bool:
    if not output.is_file() or not report.is_file():
        return False
    try:
        payload = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    syntax_coverage = payload.get("tag_syntax_coverage", payload.get("binding_coverage"))
    return (
        payload.get("status") == "PASS"
        and syntax_coverage == 1.0
        and payload.get("binding_coverage_domain", "TAG_SYNTAX") == "TAG_SYNTAX"
    )


def run_one(job: dict) -> dict:
    job["output"].parent.mkdir(parents=True, exist_ok=True)
    job["report"].parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(FINALIZER),
        "--input", str(job["raw"]),
        "--inventory", str(job["inventory"]),
        "--output", str(job["output"]),
        "--aspect", job["aspect"],
        "--report", str(job["report"]),
    ]
    started = time.perf_counter()
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["PYTHONUTF8"] = "1"
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=environment,
    )
    return {
        "card": str(job["raw"]),
        "output": str(job["output"]),
        "report": str(job["report"]),
        "fingerprint": job["fingerprint"],
        "status": "PASS" if result.returncode == 0 and valid_cached(job["output"], job["report"]) else "FAIL",
        "returncode": result.returncode,
        "elapsed_seconds": round(time.perf_counter() - started, 4),
        "stdout_tail": (result.stdout or "")[-800:],
        "stderr_tail": (result.stderr or "")[-800:],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="V2.21.1 parallel incremental Seedance finalizer (compatibility filename)")
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--report-root", required=True)
    parser.add_argument("--aspect", required=True, choices=("9:16", "16:9"))
    parser.add_argument("--cache", required=True)
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    started = time.perf_counter()
    cards_root = Path(args.cards_root)
    inventory = Path(args.inventory)
    output_root = Path(args.output_root)
    report_root = Path(args.report_root)
    cache_path = Path(args.cache)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        previous = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        previous = {"cards": {}}
    previous_cards = previous.get("cards", {})

    inventory_bytes = inventory.read_bytes()
    finalizer_bytes = FINALIZER.read_bytes()
    opening_rules = FINALIZER.with_name("humanoid_prompt_quality.py").read_bytes()
    config = inventory.with_name("project_config.json")
    config_bytes = config.read_bytes() if config.is_file() else b""
    jobs: list[dict] = []
    cached: list[dict] = []
    for raw in raw_cards(cards_root):
        output, report = destinations(raw, cards_root, output_root, report_root)
        fingerprint = digest([raw.read_bytes(), inventory_bytes, args.aspect.encode(), finalizer_bytes, opening_rules, config_bytes])
        key = str(raw.resolve())
        if not args.force and previous_cards.get(key, {}).get("fingerprint") == fingerprint and valid_cached(output, report):
            cached.append({"card": str(raw), "output": str(output), "report": str(report), "fingerprint": fingerprint, "status": "CACHED"})
        else:
            jobs.append({
                "raw": raw,
                "inventory": inventory,
                "output": output,
                "report": report,
                "aspect": args.aspect,
                "fingerprint": fingerprint,
            })

    completed: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for result in pool.map(run_one, jobs):
            completed.append(result)

    failures = [item for item in completed if item["status"] != "PASS"]
    cache_cards = {
        str(Path(item["card"]).resolve()): {
            "fingerprint": item["fingerprint"],
            "output": item["output"],
            "report": item["report"],
        }
        for item in cached + [item for item in completed if item["status"] == "PASS"]
    }
    cache_path.write_text(json.dumps({"workflow_version": "2.21.1", "cards": cache_cards}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    payload = {
        "workflow_version": "2.21.1",
        "status": "PASS" if (cached or completed) and not failures else "FAIL",
        "cards": len(cached) + len(completed),
        "processed": len(completed),
        "cached": len(cached),
        "failed": len(failures),
        "jobs": max(1, args.jobs),
        "elapsed_seconds": round(time.perf_counter() - started, 4),
        "results": cached + completed,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
