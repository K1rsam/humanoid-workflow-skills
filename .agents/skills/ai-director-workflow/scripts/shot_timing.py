"""Segment limits and exact decimal shot timing for the director and exports."""

import json
from decimal import Decimal
from pathlib import Path


MINIMUM_SEGMENT_SECONDS = 4
MAXIMUM_SEGMENT_SECONDS = 30
SHOT_SECONDS = r"\d+(?:\.\d+)?"


def project_segment_cap(config: dict) -> int:
    """Read the locked ceiling and enforce the native limit of the declared model."""
    model = config.get("model")
    model_cap = MAXIMUM_SEGMENT_SECONDS
    if model is not None:
        path = Path(__file__).resolve().parents[1] / "config/model_capabilities.json"
        models = json.loads(path.read_text(encoding="utf-8"))["models"]
        if model not in models:
            raise ValueError(f"导演项目配置的成片模型无效：{model!r}")
        model_cap = models[model]["max_card_duration_seconds"]
    cap = config.get(
        "director_container_ceiling_seconds",
        config.get("effective_card_cap", config.get("segment_seconds", model_cap)),
    )
    if type(cap) not in (int, float) or not MINIMUM_SEGMENT_SECONDS <= cap <= model_cap:
        raise ValueError(
            f"导演项目配置的有效片段上限须在 {MINIMUM_SEGMENT_SECONDS}–{model_cap} 秒，实际 {cap!r}"
        )
    return int(cap)


def format_seconds(seconds: Decimal | int | float) -> str:
    text = format(Decimal(str(seconds)), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def decimal_json(value: object) -> int | float:
    if not isinstance(value, Decimal):
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")
    return int(value) if value == value.to_integral_value() else float(value)
