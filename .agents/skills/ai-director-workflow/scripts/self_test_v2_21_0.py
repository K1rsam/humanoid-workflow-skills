#!/usr/bin/env python3
"""Self-test the V2.21.1 compact format and incremental batch finalizer.

The filename is retained for compatibility with existing launchers.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from enforce_compact_shot_format_v2_21_0 import compile_card
from finalize_seedance_prompt import find_ledger_bare_entities, parse_inventory
from qa_compact_shot_format_v2_21_0 import validate
from qa_direct_execution_semantics_v2_21_1 import validate_text as validate_direct_semantics
from runtime_critical_path_gate import evaluate as evaluate_runtime


ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "scripts" / "finalize_seedance_prompts_batch_v2_21_0.py"


CARD = """第1集｜场1-1｜片段1-1A

【剧本核对区｜不参与抽卡】
本片段对应原文：
林屿抬眼。林屿：我没事。肖文山冷笑。

分镜原文映射：
镜头1：林屿抬眼。林屿：我没事。
镜头2：肖文山冷笑。

抽卡时长：8秒

━━━━━━━━━━━━━━━━

【Seedance直接执行区｜整段复制】
1-1A
前缀：现实主义都市短剧真人实拍，9:16竖屏，柔和侧逆轮廓光。
固定场景锚点：包厢以圆桌和落地窗为固定结构。
站位锁定：林屿坐在圆桌左侧；肖文山坐在其对面。补充说明：二人不换座。

********* 分镜1
时长：6秒
镜头1：林屿近景，摄影机缓慢推进；林屿抬眼，林屿：我没事。
********* 分镜2
时长：2秒
镜头2：肖文山反应近景，摄影机轻微横移；肖文山冷笑。
"""


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=environment)


def parse_stdout(result: subprocess.CompletedProcess[str]) -> dict:
    if result.returncode:
        raise AssertionError(result.stderr or result.stdout)
    return json.loads(result.stdout)


def main() -> int:
    compiled, record = compile_card(CARD)
    assert all(value > 0 for value in record["shot_durations_seconds"])
    assert record["duration_sum_seconds"] == 8
    assert "*********" not in compiled
    assert len(re.findall(r"(?m)^时长：\d+秒$", compiled)) == 2
    assert compile_card(compiled)[0] == compiled

    with tempfile.TemporaryDirectory(prefix="ai-director-v2-21-") as name:
        project = Path(name)
        raw = project / "_tmp" / "raw_cards" / "EP01" / "1-1A.raw.md"
        raw.parent.mkdir(parents=True)
        raw.write_text(compiled, encoding="utf-8")
        inventory = project / "state" / "asset_inventory.txt"
        inventory.parent.mkdir(parents=True)
        inventory.write_text("人物：@[林屿CH] @[肖文山CH]\n场景：@[包厢SC]\n", encoding="utf-8")
        registry = parse_inventory(inventory.read_text(encoding="utf-8"))
        assert find_ledger_bare_entities("站位锁定：林屿左席；肖文山右席。", registry)
        assert not find_ledger_bare_entities(
            "站位锁定：林屿@[林屿CH]左席；肖文山@[肖文山CH]右席。", registry
        )

        errors, qa_record = validate(raw)
        assert not errors and qa_record and qa_record["shot_duration_sum"] == 8

        broken = project / "broken.raw.md"
        broken.write_text(
            re.sub(r"(?m)^(时长：\d+秒)$", r"********* 分镜1\n\1", compiled, count=1),
            encoding="utf-8",
        )
        errors, _ = validate(broken)
        assert any(item["code"] == "LEGACY_STAR_SEPARATOR_PRESENT" for item in errors)

        common = [
            sys.executable, str(BATCH),
            "--cards-root", str(project / "_tmp" / "raw_cards"),
            "--inventory", str(inventory),
            "--output-root", str(project / "episodes"),
            "--report-root", str(project / "state" / "asset_binding_reports"),
            "--aspect", "9:16",
            "--cache", str(project / "state" / "finalizer_cache_v2_21_0.json"),
            "--jobs", "2",
        ]
        cold = parse_stdout(run(common))
        warm = parse_stdout(run(common))
        assert cold["status"] == "PASS" and cold["processed"] == 1 and cold["cached"] == 0
        assert warm["status"] == "PASS" and warm["processed"] == 0 and warm["cached"] == 1

        binding_report = project / "state" / "asset_binding_reports" / "EP01" / "1-1A.md.asset_binding_report.json"
        binding_payload = json.loads(binding_report.read_text(encoding="utf-8"))
        assert binding_payload["tag_syntax_coverage"] == 1.0
        assert binding_payload["binding_coverage_domain"] == "TAG_SYNTAX"
        assert binding_payload["resolved_asset_coverage"]["status"] == "NOT_VALIDATED"
        assert binding_payload["resolved_asset_coverage"]["value"] is None

        formal = project / "episodes" / "EP01" / "cards" / "1-1A.md"
        errors, qa_record = validate(formal)
        assert not errors and qa_record and qa_record["shot_duration_sum"] == 8
        final_text = formal.read_text(encoding="utf-8")
        audit = final_text.split("【Seedance直接执行区｜整段复制】", 1)[0]
        assert "@[" not in audit
        assert "林屿@[林屿CH]：我没事" not in final_text
        assert "林屿：我没事" in final_text
        assert "站位锁定：林屿@[林屿CH]坐在圆桌左侧；肖文山@[肖文山CH]坐在其对面" in final_text

        assert not validate_direct_semantics(final_text, formal.name)
        leaked = final_text.replace("摄影机缓慢推进", "摄影机缓慢推进，定位H3，阶段=RECOVERY")
        leak_codes = {item["code"] for item in validate_direct_semantics(leaked, formal.name)}
        assert "INTERNAL_POSITION_SLOT_LEAK" in leak_codes
        assert "INTERNAL_ACTION_PHASE_LEAK" in leak_codes

        runtime = {
            "schema_version": "1.0",
            "scope": "self-test",
            "locked_card_ids": ["1-1A"],
            "minimum_necessary_card_count": 1,
            "card_boundary_reasons": [],
            "cards": [{
                "id": "1-1A", "cap_seconds": 30, "selected_seconds": 2,
                "shots": [{
                    "id": 1, "allocated_seconds": 2,
                    "beats": [{
                        "id": "completed-look", "event_phase_id": "completed-look",
                        "kind": "action", "description": "the look completes naturally",
                        "seconds": {"floor": 2, "preferred": 2, "ceiling": 2},
                        "evidence": {"kind": "DIRECTOR_ESTIMATE", "basis": "self-test"},
                    }],
                }],
            }],
        }
        assert evaluate_runtime(runtime, strict_contract=True)["status"] == "PASS"
        del runtime["locked_card_ids"]
        assert evaluate_runtime(runtime, strict_contract=True)["status"] == "FAIL"

    print("PASS V2.21.1 self-test: compact format, duration conservation, runtime contract, direct semantics, asset finalization, and warm cache")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
