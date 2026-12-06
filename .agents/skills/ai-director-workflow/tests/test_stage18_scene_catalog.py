"""Stage 18 must retain the source heading when approved cards change their SC."""
from contextlib import redirect_stdout
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_soulink_storyboard_format_v2_22_6 import BUILDER, VALIDATOR


FIELD, WINDOW = "河畔苗圃夜景", "木屋后窗夜景"


def compiled(locations):
    scene = {"episode": 51, "id": "51-1", "period": "夜", "interior": "外",
             "location": WINDOW, "scene_display_name": "木屋后窗"}
    fragments = []
    for loc in locations:
        direct = f"固定场景锚点：{loc}@[{loc}SC]。\n镜头1：窗缝透出一点灯光。"
        fragments.append({
            "assets": {"characters": [], "props": [], "scenes": [BUILDER.locked_card_location(scene, direct)]},
            "duration": 4, "prefix": "全程无BGM，无字幕。", "station": "夜色里，门窗紧闭。",
            "timeline": [{"start": 0, "end": 4, "prompt": "中景，窗缝透出一点灯光。"}],
        })
    return [{"scene": scene, "fragments": fragments, "people": []}]


class Stage18SceneCatalogTests(unittest.TestCase):
    def test_project_compiler_reads_every_formal_card_and_relative_original(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            state = project / "state"
            state.mkdir()
            event = "窗外灯影晃动，木牌上印着“收镜点待定”。"
            locked = "固定近景。窗外灯影晃动，木牌上印着“收镜点待定”。直切。"
            (project / "原剧本.txt").write_text(f"第51集\n51-1 夜 外 木屋后窗\n{event}", encoding="utf-8")
            scene = compiled([WINDOW])[0]["scene"]
            cards, blocks = [], []
            for key, scene_key in zip(("51-1A", "51-1B", "51-1C"), (FIELD, WINDOW, FIELD)):
                cards.append({"id": key, "episode": 51, "scene_id": "51-1", "shots": [
                    {"source_uid": key, "duration_seconds": 4, "atom": {"text": event, "kind": "action"}}
                ]})
                blocks.append(f"# 第51集｜场51-1｜片段{key}\n抽卡时长：4秒\n{BUILDER.DIRECT_MARKER}\n"
                              f"前缀：全程无BGM，无字幕。\n固定场景锚点：{scene_key}@[{scene_key}SC]。\n"
                              f"站位锁定：门窗紧闭，灯光从木框内透出。\n时长：4秒\n镜头1：{locked}")
            for name, data in [
                ("project_config", {"source_file": "原剧本.txt", "episodes": [51]}),
                ("production_plan", {"cards": cards}), ("source_scenes", [scene]),
                ("blocking_plan", {"scenes": []}), ("script_atoms", {"atoms": []}),
            ]:
                (state / (name + ".json")).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            (project / "07_最终Seedance中文导演提示词_整本.md").write_text("\n".join(blocks), encoding="utf-8")
            output, qa, runtime = (project / n for n in ("out.md", "qa.json", "runtime.json"))
            args = [str(BUILDER.__file__), "--project", str(project), "--output", str(output),
                    "--qa", str(qa), "--runtime-manifest", str(runtime)]
            with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()):
                self.assertEqual(0, BUILDER.main())
            self.assertEqual([], VALIDATOR.validate_text(output.read_text("utf8")))
            records = json.loads(runtime.read_text("utf8"))["scenes"]
            self.assertEqual(["51-1"], [r["scene_id"] for r in records])
            self.assertEqual([[FIELD], [WINDOW], [FIELD]], [f["assets"]["scenes"] for f in records[0]["fragments"]])
            report = json.loads(qa.read_text("utf8"))
            self.assertEqual("VERIFIED_AGAINST_SOURCE", report["source_scene_order"])
            self.assertEqual("APPROVED_CARD_TEXT", report["station_source"])
            self.assertEqual("UPSTREAM_TEXT_REVIEW", report["station_continuity_review"])
            self.assertIsNone(report["station_handoff_mismatch_count"])
            for path in (BUILDER.asset_prompt_output_path(output), BUILDER.asset_episode_index_output_path(output)):
                self.assertEqual(1, path.read_text("utf8").count("### " + FIELD))
                self.assertEqual(1, path.read_text("utf8").count("### " + WINDOW))
            approved = output.read_text("utf8")
            self.assertEqual(3, approved.count("镜头1：" + locked + "\n"))
            # A raw card or a custom projector must not turn an offered object into a completed handoff.
            bad = BUILDER.GENERIC_HANDOFF_CAMERA + "手伸出去，又收了回来。"
            legacy = project / "07_最终Seedance中文导演提示词_整本.md"
            legacy.write_text("\n".join(blocks).replace(locked, bad, 1), encoding="utf8")
            retry = project / "retry"
            retry.mkdir()
            retry_args = [*args[:4], str(retry / "out.md"), "--qa", str(retry / "qa.json"),
                          "--runtime-manifest", str(retry / "runtime.json")]
            with patch.object(sys, "argv", retry_args), self.assertRaisesRegex(ValueError, "AUTHOR_SHOT_REQUIRED: 51-1A 镜头1"):
                BUILDER.main()
            self.assertEqual([], list(retry.iterdir()))
            self.assertEqual(approved, output.read_text("utf8"))
            self.assertIn("AUTHOR_SHOT_REQUIRED", str(VALIDATOR.validate_text(approved.replace(locked, bad, 1))))

            # Old project flags cannot authorize the exporter to invent an opening position.
            legacy.write_text("\n".join(blocks).replace("站位锁定：门窗紧闭，灯光从木框内透出。\n", "", 1), encoding="utf8")
            with patch.object(sys, "argv", retry_args), self.assertRaisesRegex(ValueError, "51-1A 正式卡缺少唯一可用的文字站位"):
                BUILDER.main()
            self.assertEqual([], list(retry.iterdir()))

    def test_resolving_visual_handles_preserves_spoken_and_printed_literals(self):
        literal = "“阿禾@[阿禾CH]”【屏幕文字：系统提示音@[系统提示音CH]】"
        shot = "阿禾@[阿禾CH]收回钥匙。" + literal
        self.assertEqual("阿禾工装@[阿禾工装CH]收回钥匙。" + literal,
                         BUILDER.replace_state_handles(shot, {"_asset_map": {"阿禾": "阿禾工装"}}))

    def test_return_cut_preserves_card_order_and_both_asset_documents(self):
        records = compiled([FIELD, WINDOW, FIELD])
        for humanoid in (False, True):
            md, fragments, shots = BUILDER.render_storyboard_document(records, "", humanoid=humanoid)
            self.assertEqual((3, 3), (fragments, shots))
            self.assertEqual(["51-1"], [s for s in md.splitlines() if s.startswith("51-")])
            self.assertEqual(["片段1", "片段2", "片段3"], [s for s in md.splitlines() if s.startswith("片段") and s[-1].isdigit()])
            self.assertIn(f"场景：场景-{FIELD}、场景-{WINDOW}\n", md)
            self.assertEqual([FIELD, WINDOW, FIELD], [s.split("@[")[1][:-4] for s in md.splitlines() if "是@[" in s])
            self.assertEqual([], VALIDATOR.validate_text(md))
        prompts = BUILDER.build_asset_generation_prompts(records, {}, {}, {})
        self.assertEqual([FIELD, WINDOW], list(prompts["场景"]))
        self.assertEqual({FIELD: [51], WINDOW: [51]}, BUILDER.build_asset_episode_index(records)["场景"])
        self.assertEqual(WINDOW, BUILDER.locked_card_location(records[0]["scene"], "固定场景锚点：窗沿潮湿。"))
        with self.assertRaisesRegex(ValueError, "多个SC"):
            BUILDER.locked_card_location(records[0]["scene"], f"固定场景锚点：@[{FIELD}SC]。\n镜头1：@[{WINDOW}SC]。")

    def test_rejects_wrong_unused_unlisted_duplicate_and_missing_scene_bindings(self):
        md, _, _ = BUILDER.render_storyboard_document(compiled([FIELD, WINDOW, FIELD]), "", humanoid=True)
        header = f"场景：场景-{FIELD}、场景-{WINDOW}"
        cases = [
            (md.replace(header, f"场景：场景-{WINDOW}、场景-{FIELD}"), "首见顺序"),
            (md.replace(header, header + "、场景-无关"), "无片段使用"),
            (md.replace(header, f"场景：场景-{FIELD}"), "未列入"),
            (md.replace(header, header + f"、场景-{FIELD}"), "重复"),
            (md.replace(header, f"场景：场景-{FIELD}、{WINDOW}"), "逐项带"),
            (md.replace("片段3\n", "片段1\n"), "连续编号"),
            (md.replace(f"{FIELD}是@[{FIELD}SC]。\n", "", 1), "只能有一行"),
            (md.replace("镜头1：中景", f"镜头1：后窗@[{WINDOW}SC]，中景", 1), "绑定行以外"),
        ]
        for broken, expected in cases:
            with self.subTest(expected=expected):
                self.assertIn(expected, str(VALIDATOR.validate_text(broken)))

    def test_stage18_cli_checks_original_source_in_selected_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            source, output = base / "原剧本.txt", base / "分镜.md"
            source.write_text("第50集\n50-1 日 内\n窗开了。\n第51集\n51-1 夜 外 木屋后窗\n窗外透光。", encoding="utf-8")
            md, _, _ = BUILDER.render_storyboard_document(compiled([FIELD, WINDOW]), "", humanoid=True)
            output.write_text(md, encoding="utf-8")
            args = [str(output), "--source", str(source), "--episodes", "51"]
            self.assertEqual(0, VALIDATOR.main(args))
            output.write_text(md.replace("51-1\n", "51-4\n"), encoding="utf-8")
            self.assertEqual(1, VALIDATOR.main(args))
