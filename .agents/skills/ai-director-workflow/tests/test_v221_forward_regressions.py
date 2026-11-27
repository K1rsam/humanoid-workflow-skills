#!/usr/bin/env python3
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from enforce_compact_shot_format_v2_21_0 import compile_card
from finalize_seedance_prompt import bind_text, count_bound, count_expected, parse_inventory
from finalize_seedance_prompts_batch_v2_21_0 import run_one
from qa_compact_shot_format_v2_21_0 import candidates


def compact_card(first: int, second: int, total: int = 5) -> str:
    return f"""第1集｜场1-1｜片段1-1A

【剧本核对区｜不参与抽卡】
本片段对应原文：甲：短句。乙完成一个明显更长的动作描述。

分镜原文映射：
镜头1：甲：短句。
镜头2：乙完成一个明显更长的动作描述。

抽卡时长：{total}秒

【Seedance直接执行区｜整段复制】
时长：{first}秒
镜头1：甲：短句。
时长：{second}秒
镜头2：乙接过钥匙，放进口袋。
"""


class ForwardRegressionTests(unittest.TestCase):
    def test_compact_enforcer_preserves_explicit_natural_runtime(self):
        compiled, record = compile_card(compact_card(2, 3))
        self.assertEqual([2, 3], record["shot_durations_seconds"])
        self.assertEqual("EXPLICIT_NATURAL_RUNTIME_PRESERVED", record["duration_source"])
        self.assertIn("时长：2秒\n镜头1", compiled)
        self.assertIn("时长：3秒\n镜头2", compiled)

    def test_compact_enforcer_rejects_explicit_sum_mismatch(self):
        with self.assertRaisesRegex(ValueError, "EXPLICIT_SHOT_DURATION_SUM_MISMATCH"):
            compile_card(compact_card(2, 2))

    def test_batch_finalizer_handles_none_output_and_sets_utf8_child_env(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw = root / "1-1A.raw.md"
            inventory = root / "inventory.txt"
            raw.write_text("raw", encoding="utf-8")
            inventory.write_text("@[甲CH]", encoding="utf-8")
            job = {
                "raw": raw,
                "inventory": inventory,
                "output": root / "out/1-1A.md",
                "report": root / "report/1-1A.json",
                "aspect": "9:16",
                "fingerprint": "x",
            }
            with patch(
                "finalize_seedance_prompts_batch_v2_21_0.subprocess.run",
                return_value=SimpleNamespace(returncode=1, stdout=None, stderr=None),
            ) as mocked:
                result = run_one(job)
            self.assertEqual("FAIL", result["status"])
            self.assertEqual("", result["stdout_tail"])
            self.assertEqual("", result["stderr_tail"])
            kwargs = mocked.call_args.kwargs
            self.assertEqual("utf-8", kwargs["encoding"])
            self.assertEqual("replace", kwargs["errors"])
            self.assertEqual("utf-8", kwargs["env"]["PYTHONIOENCODING"])

    def test_action_before_dialogue_is_bound_but_dialogue_owner_and_body_stay_clean(self):
        registry = parse_inventory("人物：@[甲CH] @[乙CH]\n")
        source = "镜头1：甲看向乙；甲：钥匙在这里。"
        bound = bind_text(source, registry)
        self.assertEqual("镜头1：甲@[甲CH]看向乙@[乙CH]；甲：钥匙在这里。", bound)
        self.assertEqual(2, count_expected(bound, registry))
        self.assertEqual(2, count_bound(bound, registry))

    def test_project_root_compact_qa_prefers_formal_over_duplicate_raw(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw = root / "_tmp/raw_cards/EP001/1-1A.raw.md"
            formal = root / "episodes/EP001/cards/1-1A.md"
            raw.parent.mkdir(parents=True)
            formal.parent.mkdir(parents=True)
            raw.write_text(compact_card(2, 3), encoding="utf-8")
            formal.write_text(compact_card(2, 3), encoding="utf-8")
            self.assertEqual([formal], candidates(root))


if __name__ == "__main__":
    unittest.main()
