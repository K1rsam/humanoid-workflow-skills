#!/usr/bin/env python3
"""Deterministic model/container capability resolver for V2.17.0."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAP_PATH = ROOT / "config" / "model_capabilities.json"


def load_caps() -> dict:
    return json.loads(CAP_PATH.read_text(encoding="utf-8"))


def resolve(model: str, requested_container: float | None, container_source: str | None, previous_model: str | None = None) -> dict:
    caps = load_caps()["models"]
    if model not in caps:
        return {"status": "ERROR", "error": "UNSUPPORTED_MODEL", "model": model}

    model_cap = float(caps[model]["max_card_duration_seconds"])
    model_default = float(caps[model]["default_container_seconds"])
    source = container_source or "MODEL_DEFAULT"

    if source not in load_caps()["container_sources"]:
        return {"status": "ERROR", "error": "INVALID_CONTAINER_SOURCE", "container_source": source}
    if requested_container is not None and float(requested_container) <= 0:
        return {
            "status": "ERROR",
            "error": "INVALID_CONTAINER_VALUE",
            "requested_container_seconds": requested_container,
        }

    # User choice is authoritative if legal.
    if source == "USER_EXPLICIT":
        if requested_container is None:
            return {"status": "ERROR", "error": "USER_EXPLICIT_CONTAINER_MISSING"}
        if requested_container > model_cap:
            return {
                "status": "ERROR",
                "error": "USER_CONTAINER_EXCEEDS_MODEL_CAP",
                "requested_container_seconds": requested_container,
                "model_max_card_seconds": model_cap,
            }
        effective = float(requested_container)
    else:
        # Model/project/legacy values are not sticky across a model capability change.
        # Re-resolve against the active model instead of carrying a 15 s ceiling into 2.5.
        if previous_model and previous_model != model:
            effective = model_default
            source = "MODEL_DEFAULT"
        elif requested_container is None:
            effective = model_default
        else:
            effective = min(float(requested_container), model_cap)
            # If legacy/default state is below the new model default because it came from an older model,
            # prefer the active model default. Caller should pass previous_model when known.

    return {
        "status": "PASS",
        "model": model,
        "model_max_card_seconds": model_cap,
        "director_container_ceiling_seconds": effective,
        "container_source": source,
        "previous_model": previous_model,
        "natural_runtime_is_quota": False,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--container", type=float)
    p.add_argument("--source", choices=["USER_EXPLICIT", "MODEL_DEFAULT", "PROJECT_DEFAULT", "LEGACY_INHERITED"])
    p.add_argument("--previous-model")
    args = p.parse_args()
    print(json.dumps(resolve(args.model, args.container, args.source, args.previous_model), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
