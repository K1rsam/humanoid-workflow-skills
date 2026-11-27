#!/usr/bin/env python3
"""Block formal cards while a required scene anchor or scale pyramid is pending."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


SCENE_RE = re.compile(r"场景(\d+-\d+)")


def formal_card_exists(project: Path, scene_id: str) -> bool:
    cards = project / "episodes"
    if not cards.exists():
        return False
    return any(path.name.startswith(scene_id) and not path.name.endswith(".raw.md") for path in cards.rglob("*.md"))


def validate(project: Path) -> list[str]:
    failures: list[str] = []
    root = project / "reference_assets" / "scene_blocking"
    if not root.exists():
        return failures
    for path in root.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        scene = SCENE_RE.search(text) or SCENE_RE.search(path.stem)
        scene_id = scene.group(1) if scene else path.stem
        required = "状态：REQUIRED" in text or "scene_blocking_reference_gate = REQUIRED" in text
        has_formal = formal_card_exists(project, scene_id)
        master_confirmed = bool(re.search(r"Master Anchor状态：\s*CONFIRMED", text))
        pyramid_confirmed = bool(re.search(r"景别锚点组状态：\s*CONFIRMED", text))
        if required and has_formal and not master_confirmed:
            failures.append(f"MASTER_ANCHOR_PENDING_BUT_FORMALIZED:{scene_id}")
        if required and has_formal and not pyramid_confirmed:
            failures.append(f"SHOT_SCALE_ANCHOR_PYRAMID_MISSING:{scene_id}")
        if pyramid_confirmed:
            for label in ("wide_master", "relation_medium", "character_medium"):
                if label not in text:
                    failures.append(f"SHOT_SCALE_ANCHOR_LEVEL_MISSING:{scene_id}:{label}")
    return sorted(set(failures))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--report")
    args = parser.parse_args()
    failures = validate(Path(args.project))
    payload = {"workflow_version": "2.20.0", "status": "PASS" if not failures else "FAIL", "hard_failures": failures}
    if args.report:
        Path(args.report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 52


if __name__ == "__main__":
    raise SystemExit(main())
