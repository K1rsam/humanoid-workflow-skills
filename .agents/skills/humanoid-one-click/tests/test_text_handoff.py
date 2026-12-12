"""Regression tests for text-only handoff, package mobility and stale inputs."""
import copy
import shutil
import sys
import tempfile
import unittest
from zipfile import ZipFile
from unittest.mock import patch
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import text_handoff as handoff


STORY = """**【标准化剧本】**

第1集
1-1
场景：柜台日间
人物：掌柜冬装
道具：无
片段1
时长：4秒
日 内
片段正文：
掌柜是@[掌柜冬装CH]。
柜台是@[柜台日间SC]。
前缀：全程无BGM，无字幕。9:16竖屏仿真人，木窗落光，保留算盘木珠碰撞声。
站位锁定：掌柜@[掌柜冬装CH]坐在画左木柜里侧，右手搭着账页下沿。
0-4秒：
镜头1：中近景从柜台一侧拍掌柜@[掌柜冬装CH]低头核账，右手指腹停在末行，左手压住账角；木珠在柜外响了一声。
"""

class TestHandoff(unittest.TestCase):
    def setUp(self):
        # Replay historical fixture issuance without weakening the V12 CLI.
        self.enterContext(patch.object(handoff, "ISSUE_SCHEMA", handoff.ROUTING_SCHEMA))
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        def file(name, data):
            p=self.root/name
            p.write_bytes(handoff.packed(data) if not isinstance(data,str) else data.encode())
            return p
        self.file=file
        self.story=file("locked.md", STORY)
        self.source=file("原文.txt","第1集\n掌柜核账，右指停在末行，左手压账。柜外算盘响。")
        self.config=file("config.json",dict(locked=True,project_title="掌柜",asset_medium="live_action",
                         model="Seedance 2.5",layout_workflow="TEXT_ANCHOR",aspect_ratio="9:16",
                         asset_aspect_ratio="16:9",episodes=[1],aesthetic_direction="市井冬日写实",
                         reference_purpose="无外部素材",image_aesthetic_profile="project",
                         featured_casting={"decisions": [], "empty_reason":"本段只见核账的男掌柜。"}))
        self.rows=[
            dict(asset_id="C2",reference="掌柜冬装CH",age_stage="adult",
                 figure_profile_reason="柜台值班穿棉袄，承接掌柜核账的冬日戏。",depends_on=["掌柜母版CH"],prompt="身形敦实，棉袄，五官随已确认母版。"),
            dict(asset_id="S1",reference="柜台日间SC",depends_on=[],prompt="街边店铺的固定柜台，右侧木窗照入晨光。"),
            dict(asset_id="C1",reference="掌柜母版CH",age_stage="adult",
                 figure_profile_reason="银灰短发与方脸锁定掌柜在柜台后的辨识度。",depends_on=[],prompt="掌柜，银灰短发，面部轮廓方正。"),
        ]
        self.batch=file("rows.json",self.rows)
        self.coverage=dict(schema="humanoid-cast/v1",action_bindings=[],source_sha256=handoff.digest(self.source.read_bytes()),
            identities=[dict(id="keeper",aliases=["掌柜"],refs=["掌柜冬装CH"])],
            sources=[dict(id="keeper",kind="visible",line=2,quote="掌柜核账")],
            cards=[dict(scene="1-1",segment=1,shot_count=1,
                        cast=[dict(id="keeper",ref="掌柜冬装CH",shots=[1],lines=[2])])])
        self.file("cast_coverage.json",self.coverage)
        self.review_data=dict(status="PASS",findings=[],source_sha256=handoff.digest(self.source.read_bytes()),
                              participants=dict(author="work-A", finisher="edit-B", reviewer="read-C"),
                              cut_evidence=dict(scene="1-1", segment=1, shot=1, source_line=2, source_quote="右指停在末行",
                                                shot_quote="右手指腹停在末行", judgment="指腹停在末行，观众跟掌柜在此处核住账目。"),
                              episodes=[1],storyboard_sha256=handoff.digest(self.story.read_bytes()),
                              cast_sha256=handoff.cast_scope_hash(self.coverage,[1]))
        self.review=file("review.json",self.review_data)
        self.args=Namespace(storyboard=self.story,config=self.config,choices=None,source=self.source,
                            review=[self.review],batch=self.batch,registry=None,layout_plan=None,output=self.root/"包")

    def set_numbered_original(self):
        body = self.source.read_text(encoding="utf-8").replace("第1集\n", "第1集\n1-1 柜台 日 内\n")
        self.file("原文.txt", body)
        source_sha = handoff.digest(self.source.read_bytes())
        self.coverage["source_sha256"] = source_sha
        self.coverage["sources"][0]["line"] = 3
        self.coverage["cards"][0]["cast"][0]["lines"] = [3]
        self.file("cast_coverage.json", self.coverage)
        self.review_data["cut_evidence"]["source_line"] = 3
        self.review_data.update(source_sha256=source_sha, cast_sha256=handoff.cast_scope_hash(self.coverage, [1]))
        self.file("review.json", self.review_data)

    def test_freeze_keeps_original_name_and_v10_rechecks_with_original_contract(self):
        registry = [dict(reference_tag=r["reference"], asset_id=r["asset_id"]) for r in self.rows]
        registry[0].update(originalName="掌柜", parent_asset_id="C1")
        registry[2].update(originalName="掌柜")
        self.args.registry = self.file("registry.json", {"assets": registry})
        receipt = handoff.freeze(self.args)
        self.assertEqual("humanoid-text-handoff/v11", receipt["schema"])
        queue = handoff.load(self.args.output / handoff.QUEUE)
        self.assertEqual(["掌柜", "掌柜"], [r["originalName"] for r in queue if r["reference"].endswith("CH")])
        self.assertEqual(receipt, handoff.check_files(self.args.output))
        info = handoff.load(self.args.output / handoff.MANIFEST)
        info["schema"] = "humanoid-text-handoff/v10"
        for row in queue:
            row.pop("originalName", None)
        raw = handoff.packed(queue)
        (self.args.output / handoff.QUEUE).write_bytes(raw)
        info["files"][handoff.QUEUE] = handoff.digest(raw)
        (self.args.output / handoff.MANIFEST).write_bytes(handoff.packed(info))
        self.assertEqual(info["schema"], handoff.check_files(self.args.output)["schema"])

    def test_frozen_scene_and_prop_prompts_preflight_without_rewriting_text(self):
        config = {"asset_medium": "2d", "image_aesthetic_profile": "project"}
        panel = dict(reference="潮汐读数PR", sub_type="system-panel", depends_on=[], prompt="系统面板，标题。")
        with self.assertRaisesRegex(ValueError, "PANEL_DESIGN_REQUIRED"):
            handoff.check_prompt_batch([panel], config)
        self.assertEqual("PASS", handoff.check_prompt_batch([panel], config, check_dependencies=False)["status"])
        panel["prompt"] = "螺钿边框，顶部潮汐纹图标，下栏显示读数，透明背景。"
        with self.assertRaisesRegex(ValueError, "TRANSPARENCY_CONFLICT"):
            handoff.check_prompt_batch([panel], config)
        config["image_settings"] = {"panel_transparency_purpose": "后期叠加到实拍水面"}
        original = panel.copy()
        self.assertEqual("PASS", handoff.check_prompt_batch([panel], config)["status"])
        self.assertEqual(original, panel)
        with self.assertRaisesRegex(ValueError, "PROP_STATE_LAYOUT_CONFLICT"):
            handoff.check_prompt_batch([dict(reference="茶盒PR", prompt="四宫格展示茶盒状态。")], config)

    def test_registry_parent_cannot_be_erased_in_flat_batch(self):
        registry = [dict(reference_tag=r["reference"], asset_id=r["asset_id"]) for r in self.rows]
        registry[0].update(depends_on=["掌柜母版CH"])
        self.rows[0]["depends_on"] = []
        with self.assertRaisesRegex(ValueError, "漏掉了登记的父依赖"):
            handoff.queue_rows(self.rows, {"assets": registry}, {})

    def test_freeze_checks_original_before_working_scene_and_offline_rechecks(self):
        self.set_numbered_original()
        self.file("locked.md", STORY.replace("\n1-1\n", "\n1-4\n"))
        with self.assertRaisesRegex(ValueError, "源场序"):
            handoff.freeze(self.args)
        self.assertFalse(self.args.output.exists())
        self.file("locked.md", STORY)
        receipt = handoff.freeze(self.args)
        self.assertEqual(receipt["source_scene_order"]["numbered_episodes"], 1)
        self.source.unlink()
        folder = self.args.output
        self.assertEqual(handoff.check_files(folder, receipt["sha256"]), receipt)
        bad_md = STORY.replace("\n1-1\n", "\n1-1\n1-4\n").encode()
        (folder / handoff.MD).write_bytes(bad_md)
        manifest = handoff.load(folder / handoff.MANIFEST)
        manifest["files"][handoff.MD] = handoff.digest(bad_md)
        (folder / handoff.MANIFEST).write_bytes(handoff.packed(manifest))
        with self.assertRaisesRegex(ValueError, "源场序"):
            handoff.check_files(folder)

    def test_independent_cut_must_use_this_source_and_physical_shot(self):
        self.set_numbered_original()
        original = self.review_data["cut_evidence"]
        for change, message in [
            ({"shot": 2}, "镜文"),
            ({"source_line": 2, "source_quote": "柜台"}, "正本第2行"),
            ({"source_quote": "右手握紧"}, "原文摘句"),
            ({"shot_quote": "账页下沿"}, "镜文摘句"),
            ({"shot_quote": "@[掌柜冬装CH]"}, "实际动作"),
            ({"judgment": "审核通过。"}, "judgment"),
            ({"judgment": "很好。"}, "judgment"),
            ({"judgment": "没问题！"}, "judgment"),
            ({"judgment": "看得很清楚。"}, "judgment"),
        ]:
            with self.subTest(change=change):
                self.file("review.json", {**self.review_data, "cut_evidence": {**original, **change}})
                with self.assertRaisesRegex(ValueError, message):
                    handoff.freeze(self.args)
                self.assertFalse(self.args.output.exists())
        self.file("review.json", {k:v for k,v in self.review_data.items() if k != "cut_evidence"})
        with self.assertRaisesRegex(ValueError, "cut_evidence"):
            handoff.freeze(self.args)
        for worker in ("work-A", "edit-B"):
            self.file("review.json", {**self.review_data, "participants": {
                **self.review_data["participants"], "reviewer": worker}})
            with self.assertRaisesRegex(ValueError, "候选"):
                handoff.freeze(self.args)

    def test_source_title_cannot_be_a_batch_cut_witness(self):
        from batch_review_evidence import original_quotes
        body = "第1集\n1-1 柜台 日 内\n剧名：掌柜\n# 冬日的算盘\n掌柜核账。"
        self.file("原文.txt", body)
        lines = original_quotes(self.source, handoff.digest(self.source.read_bytes()), {1}, {2, 3, 4, 5})
        self.assertEqual(lines, {5: (1, "1-1", "掌柜核账。")})

    def test_bare_model_does_not_identify_review_assignment_but_short_judgment_can_pass(self):
        row = self.review_data
        for name in ("Astra", "gpt-6.2-astra", "Ｇｅｍｉｎｉ　３　Ｐｒｏ", "Claude Sonnet 4.5"):
            with self.subTest(name=name):
                self.file("review.json", {**row, "participants": {**row["participants"], "reviewer": name}})
                with self.assertRaisesRegex(ValueError, "执行主体标识"):
                    handoff.freeze(self.args)
        self.file("review.json", {**row, "participants": {**row["participants"], "reviewer": "gemini/job-31"},
                                  "cut_evidence": {**row["cut_evidence"], "judgment": "停指露了疑心。"}})
        self.assertEqual(handoff.freeze(self.args)["state"], "TEXT_READY")

    def test_v9_offline_witness_old_v8_and_image_entry(self):
        self.set_numbered_original()
        receipt = handoff.freeze(self.args)
        folder = self.args.output
        self.assertEqual(receipt["batch_cut_review"]["verified_batches"], 1)
        with_original = handoff.check_files(folder, receipt["sha256"], original=self.source)
        self.assertEqual(with_original["batch_cut_review"]["source"], "VERIFIED_FROM_ORIGINAL")
        self.assertEqual(with_original["sha256"], receipt["sha256"])
        self.assertTrue(handoff.prompts.current_casting_for_batch(folder / handoff.QUEUE))
        info = handoff.load(folder / handoff.MANIFEST)
        seen = info["reviews"][0]["cut_evidence"]
        seen["source_line"] = 4
        (folder / handoff.MANIFEST).write_bytes(handoff.packed(info))
        with self.assertRaisesRegex(ValueError, "签发"):
            handoff.check_files(folder)
        with self.assertRaisesRegex(ValueError, "签发"):
            handoff.prompts.current_casting_for_batch(folder / handoff.QUEUE)
        del info["reviews"][0]["cut_evidence"], info["reviews"][0]["participants"]
        info["schema"] = handoff.SCENE_SCHEMA
        (folder / handoff.MANIFEST).write_bytes(handoff.packed(info))
        old = handoff.check_files(folder, original=self.source)
        self.assertEqual(old["source_scene_order"]["status"], "VERIFIED_FROM_ORIGINAL")
        self.assertNotIn("batch_cut_review", old)
        self.source.unlink()
        self.assertEqual(handoff.check_files(folder, old["sha256"])["state"], "TEXT_READY")

    def test_signed_v8_word_source_uses_its_original_line_coordinates(self):
        self.set_numbered_original()
        source = self.root / "正本.docx"
        ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        para = lambda text: f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
        body = "".join(para(line) for line in self.source.read_text("utf-8").splitlines())
        doc = f'<w:document xmlns:w="{ns}"><w:body><w:del>{para("旧封面")}</w:del>{body}</w:body></w:document>'
        with ZipFile(source, "w") as archive:
            archive.writestr("word/document.xml", doc.encode())
        self.args.source = source
        sha = handoff.digest(source.read_bytes())
        self.coverage["source_sha256"] = sha
        self.file("cast_coverage.json", self.coverage)
        self.review_data.update(source_sha256=sha, cast_sha256=handoff.cast_scope_hash(self.coverage, [1]))
        self.file("review.json", self.review_data)
        handoff.freeze(self.args)
        folder = self.args.output
        info = handoff.load(folder / handoff.MANIFEST)
        self.assertEqual(info["source_scene_order"]["episodes"][0]["scenes"][0]["line"], 2)
        old_witness = handoff.build_source_scene_order(source, sha, [1], legacy_docx=True)
        self.assertEqual(old_witness["episodes"][0]["scenes"][0]["line"], 3)
        info.update(schema=handoff.SCENE_SCHEMA, source_scene_order=old_witness)
        review = info["reviews"][0]
        del review["cut_evidence"], review["participants"]
        old_cast = handoff.load(folder / handoff.CAST)
        old_cast["sources"][0]["line"] = 4
        old_cast["cards"][0]["cast"][0]["lines"] = [4]
        (folder / handoff.CAST).write_bytes(handoff.packed(old_cast))
        info["files"][handoff.CAST] = handoff.digest(handoff.packed(old_cast))
        review["cast_sha256"] = handoff.cast_scope_hash(old_cast, [1])
        (folder / handoff.MANIFEST).write_bytes(handoff.packed(info))
        receipt = handoff.check_files(folder, handoff.digest(handoff.packed(info)), original=source)
        self.assertEqual(receipt["source_scene_order"]["status"], "VERIFIED_FROM_ORIGINAL")
        import export_delivery as export
        cast = export.CastInputs(old_cast, [], sha, source, "", "", None, "project", [1])
        checked = export.check_rendered_scene_order(STORY, STORY, cast, receipt, old_witness)
        self.assertEqual(checked["status"], "VERIFIED_FROM_ORIGINAL")

    def test_v9_refuses_machine_authored_placeholder_bypassing_compiler(self):
        bad = STORY.replace("左手压住账角", "左手压住账角，摄影机待补")
        self.file("locked.md", bad)
        self.file("review.json", {**self.review_data, "storyboard_sha256": handoff.digest(self.story.read_bytes())})
        with self.assertRaisesRegex(ValueError, "待写内容"):
            handoff.freeze(self.args)
        self.assertFalse(self.args.output.exists())

    def test_scene_receipt_labels_unnumbered_source_and_signed_v7(self):
        receipt = handoff.freeze(self.args)
        self.assertEqual(receipt["source_scene_order"]["unnumbered_episodes"], [1])
        folder = self.args.output
        manifest = handoff.load(folder / handoff.MANIFEST)
        del manifest["source_scene_order"]
        (folder / handoff.MANIFEST).write_bytes(handoff.packed(manifest))
        with self.assertRaisesRegex(ValueError, "源场序"):
            handoff.check_files(folder)
        manifest["schema"] = handoff.FEATURED_SCHEMA
        (folder / handoff.MANIFEST).write_bytes(handoff.packed(manifest))
        receipt = handoff.check_files(folder)
        self.assertEqual(receipt["source_scene_order"], "NOT_RECORDED_UNDER_V8")
        self.assertEqual(handoff.check_files(folder, receipt["sha256"], original=self.source)
                         ["source_scene_order"]["status"], "VERIFIED_FROM_ORIGINAL")
        # V7 keeps the featured-casting checks used when the packet was signed.
        with patch.object(handoff, "validate_featured_casting", side_effect=ValueError("V7 选角复审")):
            with self.assertRaisesRegex(ValueError, "V7 选角复审"):
                handoff.check_files(folder)

    def use_historical_cast_fields(self):
        # Mimic the data that the V1/V2 queue formats could represent.
        for row in self.rows:
            row.pop("figure_profile_reason", None)
        self.file("rows.json", self.rows)
        key = "casting/掌柜冬装CH"
        self.file("asset_plan_review.json", [dict(ids=[key], witness=key, excerpt="棉袄",
                  reason="掌柜在柜后核账，按成年值班人的身份取敦实体形和棉袄。")])

    def test_asset_plan_freeze_checks_current_witness_offline(self):
        self.rows[0].update(age_stage="unknown", figure_profile_reason="")
        self.file("rows.json", self.rows)
        self.args.cast_coverage = None
        plan = handoff.preview_asset_plan(self.args)
        item, = plan["casting_reviews"]
        with self.assertRaisesRegex(ValueError, "待复核"):
            handoff.freeze(self.args)
        observation = dict(ids=[item["id"]], witness=item["id"], excerpt="棉袄",
                           reason="剧本只交代掌柜在柜后核账，确切年龄不详，以冬日值班棉袄保留身份。")
        self.file("asset_plan_review.json", [observation])
        receipt = handoff.freeze(self.args)
        self.assertEqual(receipt["asset_plan_review"]["casting_reviews"], 1)
        self.source.unlink()
        self.assertEqual(handoff.check_files(self.args.output), receipt)
        manifest = self.args.output / handoff.MANIFEST
        data = handoff.load(manifest)
        data["asset_plan_review"][0]["excerpt"] = "另一人物的长衫"
        manifest.write_bytes(handoff.packed(data))
        with self.assertRaisesRegex(ValueError, "摘"):
            handoff.check_files(self.args.output)

    def test_spatial_sound_review_is_bound_at_freeze_and_offline_receipt(self):
        text = STORY.replace("木珠在柜外响了一声。", "循声回头。")
        self.story.write_bytes(text.encode())
        self.review_data["storyboard_sha256"] = handoff.digest(self.story.read_bytes())
        self.file("review.json", self.review_data)
        finding, = handoff.quality.inspect_shot_evidence(text)["review_candidates"]
        self.assertEqual(finding["code"], "sync_sound")
        with self.assertRaisesRegex(ValueError, "未决镜头"):
            handoff.freeze(self.args)
        self.review_data["direction_review"] = [
            dict(ids=[finding["id"]], witness=finding["id"], excerpt="循声回头",
                 reason="前缀已指明是柜外算盘声，听到才转头。")]
        self.file("review.json", self.review_data)
        receipt = handoff.freeze(self.args)
        self.assertEqual(receipt["schema"], handoff.ROUTING_SCHEMA)
        self.assertEqual(receipt["shot_review"], dict(candidate_groups=1, signed_retained=1,
                                                       open_groups=0, observed_hard_errors=0))
        folder = self.args.output
        original = handoff.load(folder/handoff.MANIFEST)
        tampered = copy.deepcopy(original)
        tampered["reviews"][0]["direction_review"][0]["reason"] = "掌柜和伙计分属两个阵营。"
        (folder/handoff.MANIFEST).write_bytes(handoff.packed(tampered))
        with self.assertRaisesRegex(ValueError, "理由须回答"):
            handoff.check_files(folder)
        # V4 did not collect the new class of observation: use its signed contract.
        previous = copy.deepcopy(original)
        del previous["checks"]["asset_plan_review"], previous["asset_plan_review"]
        previous["schema"] = handoff.ACTION_SCHEMA
        del previous["reviews"][0]["direction_review"]
        (folder/handoff.MANIFEST).write_bytes(handoff.packed(previous))
        old = handoff.check_files(folder)
        self.assertEqual(old["state"], "TEXT_READY")
        self.assertEqual(old["shot_review"], "NOT_RECORDED_UNDER_V5")
        self.args.replace_sha256 = old["sha256"]
        self.assertEqual(handoff.freeze(self.args), receipt)

    def test_v7_checks_preflight_offline_and_respects_older_v6_receipt(self):
        receipt = handoff.freeze(self.args)
        self.assertEqual(receipt["schema"], handoff.ROUTING_SCHEMA)
        folder = self.args.output
        config_file = folder / handoff.CONFIG
        manifest_file = folder / handoff.MANIFEST
        config = handoff.load(config_file)
        del config["featured_casting"]
        config_file.write_bytes(handoff.packed(config))
        manifest = handoff.load(manifest_file)
        manifest["files"][handoff.CONFIG] = handoff.digest(config_file.read_bytes())
        manifest_file.write_bytes(handoff.packed(manifest))
        with self.assertRaisesRegex(ValueError, "featured_casting"):
            handoff.check_files(folder)
        manifest["schema"] = handoff.EXTENDED_SCHEMA
        manifest_file.write_bytes(handoff.packed(manifest))
        old_hash = handoff.digest(manifest_file.read_bytes())
        self.assertEqual(handoff.check_files(folder, old_hash)["state"], "TEXT_READY")
        self.file("config.json",config)
        with self.assertRaisesRegex(ValueError, "featured_casting"):
            handoff.freeze(self.args)

    def test_v5_uses_its_signed_detectors_when_v6_requires_another_review(self):
        handoff.freeze(self.args)
        folder = self.args.output
        previous = handoff.load(folder / handoff.MANIFEST)
        previous["schema"] = handoff.SHOT_SCHEMA
        (folder / handoff.MANIFEST).write_bytes(handoff.packed(previous))
        digest = handoff.digest((folder / handoff.MANIFEST).read_bytes())
        self.source.unlink()
        with patch.object(handoff.quality, "inspect_review_sources",
                          side_effect=AssertionError("V5 invoked the V6 editorial rules")), \
             patch.object(handoff.prompts, "review_asset_plan",
                          side_effect=AssertionError("V5 invoked the V6 asset rules")):
            receipt = handoff.check_files(folder, digest)
        self.assertEqual(receipt["state"], "TEXT_READY")
        self.assertEqual(receipt["extended_review"], "NOT_RECORDED_UNDER_V6")

    def test_v6_refuses_silent_time_jump_then_accepts_repaired_script(self):
        changed = STORY.replace("木珠在柜外响了一声。", "木珠在柜外响了一声。将近两个钟头过去，街口的灯全灭了。")
        self.story.write_bytes(changed.encode())
        self.review_data["storyboard_sha256"] = handoff.digest(self.story.read_bytes())
        self.file("review.json", self.review_data)
        with self.assertRaisesRegex(ValueError, "未决镜头.*visual_space"):
            handoff.freeze(self.args)
        self.story.write_bytes(STORY.encode())
        self.review_data["storyboard_sha256"] = handoff.digest(self.story.read_bytes())
        self.file("review.json", self.review_data)
        current = handoff.freeze(self.args)
        self.assertEqual(current["extended_review"], "VERIFIED_UNDER_V6")
        self.assertEqual(handoff.check_files(self.args.output, current["sha256"]), current)

    def test_review_report_distinguishes_open_signoffs_and_rejects_outside_scope(self):
        text = STORY.replace("木珠在柜外响了一声。", "循声回头。")
        self.story.write_bytes(text.encode())
        audit = handoff.quality.audit_markdown_file(self.story)
        self.assertEqual((audit["status"], audit["mechanical_status"]), ("REVIEW_REQUIRED", "PASS"))
        self.assertEqual(audit["independent_review"]["by_code"], {"sync_sound": 1})
        details = handoff.quality.review_details(text, [1])
        self.assertEqual(details["candidate_groups_by_code"], audit["independent_review"]["by_code"])
        with self.assertRaisesRegex(ValueError, "超出输入"):
            handoff.quality.review_details(text, [2])

    def test_moves_offline_and_validates_projected_assets_and_parent_only_master(self):
        record=handoff.freeze(self.args)
        self.assertEqual(record,handoff.freeze(self.args))
        moved=Path(shutil.move(self.args.output,self.root/'接收端'))
        self.source.unlink()
        self.config.unlink()
        self.assertEqual(record,handoff.check_files(moved,record['sha256']))
        rows=handoff.load(moved/handoff.QUEUE)
        by_ref={r["reference"]:r for r in rows}
        self.assertEqual(([],[1]),(by_ref["掌柜母版CH"]["episodes"],by_ref["掌柜母版CH"]["required_for_episodes"]))
        self.assertLess(rows.index(by_ref["掌柜母版CH"]),rows.index(by_ref["掌柜冬装CH"]))
        self.assertEqual(sorted(p.name for p in moved.glob("*.md")),sorted([handoff.MD,handoff.PROMPTS,handoff.INDEX]))
        self.assertFalse(list(moved.rglob("*.png")))
        self.assertEqual(handoff.load(moved/handoff.CONFIG)["image_route"],"DEFERRED")

    def test_foreign_episode_and_mismatched_prompt_review(self):
        self.file("review.json",{**self.review_data,"episodes":[3]})
        with self.assertRaisesRegex(ValueError,"集数"): handoff.freeze(self.args)
        self.file("review.json",{**self.review_data,"storyboard_sha256":"0"*64})
        with self.assertRaisesRegex(ValueError,"已变化"): handoff.freeze(self.args)

    def test_missing_parent_or_referenced_image_and_cycle(self):
        for rows in (self.rows[:2],self.rows[1:],[{**self.rows[2],"depends_on":["掌柜冬装CH"]},*self.rows[:2]]):
            self.file("rows.json",rows)
            with self.assertRaises(ValueError): handoff.freeze(self.args)
            self.assertFalse(self.args.output.exists())

    def test_double_reference_and_false_episodes_rejected(self):
        bad=STORY.replace("掌柜是@[","掌柜是@@[")
        self.file("locked.md",bad)
        self.file("review.json",{**self.review_data,"storyboard_sha256":handoff.digest(self.story.read_bytes())})
        with self.assertRaises(ValueError): handoff.freeze(self.args)
        self.file("locked.md",STORY)
        self.file("review.json",self.review_data)
        self.file("rows.json",[{**self.rows[0],"episodes":[2]},*self.rows[1:]])
        with self.assertRaisesRegex(ValueError,"实际"): handoff.freeze(self.args)

    def test_freeze_rejects_missing_source_action_ledger_and_absent_positive_prop(self):
        del self.coverage["action_bindings"]
        self.review_data["cast_sha256"]=handoff.cast_scope_hash(self.coverage,[1])
        self.file("review.json",self.review_data)
        self.file("cast_coverage.json",self.coverage)
        with self.assertRaisesRegex(ValueError,"action_bindings"):
            handoff.freeze(self.args)
        self.coverage["action_bindings"]=[]
        self.source.write_text(self.source.read_text("utf8")+"\n△掌柜摸出手机。",encoding="utf8")
        self.coverage["source_sha256"]=handoff.digest(self.source.read_bytes())
        self.review_data.update(source_sha256=self.coverage["source_sha256"],
                                cast_sha256=handoff.cast_scope_hash(self.coverage,[1]))
        self.file("review.json",self.review_data)
        self.file("cast_coverage.json",self.coverage)
        with self.assertRaisesRegex(ValueError,"源动作尚未判定.*手机"):
            handoff.freeze(self.args)
        self.assertFalse(self.args.output.exists())

    def test_wrong_file_digest_and_manifest_escape(self):
        record=handoff.freeze(self.args)
        output=self.args.output
        (output/handoff.QUEUE).write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError,"校验失败"): handoff.check_files(output)
        info=handoff.load(output/handoff.MANIFEST)
        info["files"]["../原文.txt"]=info["files"][handoff.MD]
        (output/handoff.MANIFEST).write_bytes(handoff.packed(info))
        with self.assertRaisesRegex(ValueError,"非合同路径"): handoff.check_files(output)
        with self.assertRaisesRegex(ValueError,"回执"): handoff.check_files(output,record["sha256"])

    def test_range_four_accepted_seedance_two_over_15_rejected(self):
        data=handoff.load(self.config)
        self.file("config.json",{**data,"model":"Seedance 2.0","effective_card_cap":15})
        self.assertEqual(handoff.freeze(self.args)["state"],"TEXT_READY")
        self.file("locked.md",STORY.replace("时长：4秒","时长：16秒").replace("0-4秒","0-16秒"))
        self.file("review.json",{**self.review_data,"storyboard_sha256":handoff.digest(self.story.read_bytes())})
        with self.assertRaisesRegex(ValueError,"片长"): handoff.freeze(self.args)

    def test_explicit_layout_and_legacy_parent_ids(self):
        data=handoff.load(self.config)
        self.file("config.json",{**data,"layout_workflow":"MD_FIRST_DEMAND_BASED"})
        with self.assertRaisesRegex(ValueError,"计划"): handoff.freeze(self.args)
        plan=dict(version="2.27.0",dialogue_cps=6,source_md_sha256=self.review_data["storyboard_sha256"],
                  segments=[dict(segment_id="1A",episode=1,scene="1-1",fragment=1,need="OPTIONAL",reason="测试开镜布局",layout_id="L")],
                  layouts=[dict(layout_id="L",asset_name="场景-柜门开镜线稿",status="PENDING",
                                prompt="白底黑线。掌柜坐画左柜内，右手在账页下沿。",depends_on=["掌柜冬装CH","柜台日间SC"])])
        self.args.layout_plan=self.file("plan.json",plan)
        base=copy.deepcopy(self.rows)
        registry=[]
        for row in base:
            parent=row.pop("depends_on")
            registry.append(dict(reference_tag=row["reference"],asset_id=row["asset_id"],parent_asset_id="C1" if parent else None))
        self.args.registry=self.file("registry.json",{"assets":registry})
        self.file("rows.json",base)
        record=handoff.freeze(self.args)
        self.assertTrue((self.args.output/handoff.PLAN).exists())
        self.assertEqual(handoff.check_files(self.args.output)["sha256"],record["sha256"])

    def test_changed_source_and_overlapping_reviews(self):
        self.source.write_bytes(b"another source")
        with self.assertRaisesRegex(ValueError,"已变化"): handoff.freeze(self.args)
        self.review_data["source_sha256"]=handoff.digest(self.source.read_bytes())
        self.file("review.json",self.review_data)
        self.args.review.append(self.review)
        with self.assertRaisesRegex(ValueError,"集数"): handoff.freeze(self.args)

    def test_multi_batch_review_digest_survives_new_machine_line_endings(self):
        story=STORY+STORY.split("第1集")[1].replace("1-1","2-1")
        story=story.replace("2-1\n","第2集\n2-1\n")
        self.file("locked.md",story)
        self.file("原文.txt",self.source.read_text(encoding="utf8")+"\n第2集\n掌柜再次核账。")
        source_hash=handoff.digest(self.source.read_bytes())
        cast=copy.deepcopy(self.coverage)
        cast["source_sha256"]=source_hash
        cast["sources"].append(dict(id="keeper",kind="visible",line=4,quote="掌柜再次核账"))
        cast["cards"].append(dict(scene="2-1",segment=1,shot_count=1,
                                  cast=[dict(id="keeper",ref="掌柜冬装CH",shots=[1],lines=[4])]))
        self.file("cast_coverage.json",cast)
        self.file("config.json",{**handoff.load(self.config),"episodes":[1,2]})
        parts=handoff.episode_parts(story)
        self.args.review=[]
        for ep in (1,2):
            receipt={**self.review_data,"source_sha256":source_hash,"episodes":[ep],
                     "storyboard_sha256":handoff.scope_hash(parts,[ep]),"cast_sha256":handoff.cast_scope_hash(cast,[ep])}
            receipt["cut_evidence"] = {**self.review_data["cut_evidence"], "scene": f"{ep}-1",
                                       "source_line": ep * 2, "source_quote": "右指停在末行" if ep == 1 else "掌柜再次核账。"}
            self.args.review.append(self.file(f"review{ep}.json",receipt))
        record=handoff.freeze(self.args)
        self.assertEqual(record["episodes"],2)
        second = handoff.load(self.args.review[1])
        second["participants"]["author"] = "READ-c"
        self.file("review2.json", second)
        with self.assertRaisesRegex(ValueError, "同一执行主体"):
            handoff.freeze(self.args)

    def test_missing_coverage_blocks_freeze_and_legacy_can_be_replaced(self):
        self.use_historical_cast_fields()
        self.file("cast_coverage.json",self.coverage).unlink()
        with self.assertRaisesRegex(ValueError,"cast_coverage"):
            handoff.freeze(self.args)
        self.file("cast_coverage.json",self.coverage)
        handoff.freeze(self.args)
        out=self.args.output
        old=handoff.load(out/handoff.MANIFEST)
        del old["files"][handoff.CAST],old["checks"]["cast_coverage"],old["checks"]["character_design"],old["checks"]["source_asset_bindings"]
        (out/handoff.CAST).unlink()
        del old["checks"]["asset_plan_review"], old["asset_plan_review"]
        old["schema"]=handoff.LEGACY_SCHEMA
        (out/handoff.MANIFEST).write_bytes(handoff.packed(old))
        with self.assertRaisesRegex(ValueError,"旧文字包"):
            handoff.check_files(out)
        with patch("builtins.print") as display:
            self.assertEqual(handoff.main(["verify", str(out), "--inspect-legacy"]), 0)
        self.assertIn("LEGACY_CAST_UNVERIFIED", display.call_args.args[0])
        self.args.replace_sha256=handoff.digest((out/handoff.MANIFEST).read_bytes())
        self.assertEqual(handoff.freeze(self.args)["state"],"TEXT_READY")

    def test_cast_checked_again_when_received_offline(self):
        handoff.freeze(self.args)
        out=self.args.output
        cast=handoff.load(out/handoff.CAST)
        cast["cards"]=[]
        content=handoff.packed(cast)
        (out/handoff.CAST).write_bytes(content)
        manifest=handoff.load(out/handoff.MANIFEST)
        manifest["files"][handoff.CAST]=handoff.digest(content)
        (out/handoff.MANIFEST).write_bytes(handoff.packed(manifest))
        with self.assertRaises(ValueError):
            handoff.check_files(out)

    def test_changed_identity_evidence_requires_reviewer_even_with_identical_md(self):
        self.coverage["identities"][0]["aliases"].append("老掌柜")
        self.file("cast_coverage.json",self.coverage)
        with self.assertRaisesRegex(ValueError, "同版独审"):
            handoff.freeze(self.args)

    def test_replace_resigned_packet_with_verified_recovery(self):
        old=handoff.freeze(self.args)
        self.file("locked.md", STORY.replace("木窗落光","木窗映光"))
        self.file("review.json",{**self.review_data,"storyboard_sha256":handoff.digest(self.story.read_bytes())})
        with self.assertRaisesRegex(ValueError,"replace-sha256"): handoff.freeze(self.args)
        self.args.replace_sha256=old["sha256"]
        rename=Path.rename
        def interrupt(path,target):
            if path.name=="text-next":
                raise OSError("interrupted")
            return rename(path,target)
        with patch.object(Path,"rename",interrupt),self.assertRaises(OSError):
            handoff.freeze(self.args)
        self.assertEqual(handoff.check_files(self.args.output)["sha256"],old["sha256"])
        new=handoff.freeze(self.args)
        self.assertNotEqual(old["sha256"],new["sha256"])
        self.assertFalse(list(self.root.rglob("text-previous")))
        self.assertFalse(list(self.root.rglob("text-next")))
        self.assertFalse(list(self.root.rglob("text-publish.json")))

    def test_protect_foreign_directory_and_outdated_hash(self):
        self.args.output.mkdir()
        note=self.args.output/"笔记.txt"
        note.write_bytes(b"private")
        with self.assertRaises((OSError,ValueError)): handoff.freeze(self.args)
        self.assertEqual(note.read_bytes(),b"private")

    def test_external_pictures_are_content_addressed(self):
        self.rows[0]["reference_assets"]=["leader"]
        self.file("rows.json",self.rows)
        with self.assertRaisesRegex(ValueError,"来源哈希"): handoff.freeze(self.args)
        self.file("config.json",{**handoff.load(self.config),"reference_assets":[
            {"id":"leader","sha256":"a"*64,"purpose":"外形与年龄参照"}]})
        self.assertEqual(handoff.freeze(self.args)["base_assets"],3)

    def test_registry_design_survives_portable_freeze_and_cannot_be_overridden(self):
        reg=[dict(reference_tag=r["reference"],asset_id=r["asset_id"]) for r in self.rows]
        for entry in (reg[0],reg[2]):
            entry.update(identity_id="face-a",story_character_id="keeper",age=32,figure_profile="general")
        reg[0].update(wardrobe_occasion="冬日值班",wardrobe_signature="棉袄")
        registry=self.file("asset_context.json",{"assets":reg})
        frozen=handoff.freeze(self.args)
        queue=handoff.load(self.args.output/handoff.QUEUE)
        current=next(r for r in queue if r["reference"]=="掌柜冬装CH")
        for field in ("age","identity_id","story_character_id","figure_profile","wardrobe_signature","wardrobe_occasion"):
            self.assertEqual(current[field],reg[0][field])
        self.file("rows.json",[{**self.rows[0],"age":13},*self.rows[1:]])
        with self.assertRaisesRegex(ValueError,"age"):
            handoff.freeze(self.args)
        registry.unlink()
        self.source.unlink()
        self.assertEqual(handoff.check_files(self.args.output),frozen)

    def test_age_follows_explicit_same_age_parent_and_never_crosses_age_change(self):
        parent={"reference":"小韩工作服CH","age":25,"story_character_id":"han","identity_id":"face",
                "figure_profile":"adult_glamour_female","figure_profile_reason":"导演的成年造型决定"}
        outfit={"reference":"小韩晚宴CH","story_character_id":"han","identity_id":"face","same_age_as":parent["reference"],
                "depends_on":[parent["reference"]]}
        younger={"reference":"小韩往事CH","age":13,"story_character_id":"han","identity_id":"teenface",
                 "depends_on":[parent["reference"]]}
        rows=handoff.resolve_character_designs([outfit,younger,parent])
        self.assertEqual((rows[0]["age"],rows[0]["figure_profile"]),(25,"adult_glamour_female"))
        self.assertEqual(rows[1]["age"],13)
        self.assertNotIn("figure_profile",rows[1])
        with self.assertRaisesRegex(ValueError,"其他故事人物|共同身份"):
            handoff.resolve_character_designs([{**outfit,"story_character_id":"other"},parent])
        with self.assertRaisesRegex(ValueError,"身份"):
            handoff.resolve_character_designs([parent,{**younger,"identity_id":"face","story_character_id":"other"}])

    def test_new_package_rechecks_prompts_offline_and_v2_is_recoverable(self):
        self.use_historical_cast_fields()
        handoff.freeze(self.args)
        out=self.args.output
        with patch.object(handoff.prompts,"check_batch",return_value={"status":"FAIL","issues":[{"reference":"掌柜冬装CH","code":"REPAIR"}]}):
            with self.assertRaisesRegex(ValueError,"REPAIR"):
                handoff.check_files(out)
        old=handoff.load(out/handoff.MANIFEST)
        del old["checks"]["asset_plan_review"], old["asset_plan_review"]
        old["schema"]=handoff.CAST_SCHEMA
        del old["checks"]["character_design"],old["checks"]["source_asset_bindings"]
        (out/handoff.MANIFEST).write_bytes(handoff.packed(old))
        with self.assertRaisesRegex(ValueError,"旧 V2"):
            handoff.check_files(out)
        record=handoff.check_files(out,allow_legacy=True)
        self.assertEqual(record["state"],"LEGACY_DESIGN_UNVERIFIED")
        self.args.replace_sha256=record["sha256"]
        self.assertEqual(handoff.freeze(self.args)["state"],"TEXT_READY")

    def test_missing_age_metadata_needs_director_review(self):
        for row in self.rows:
            row.pop("age_stage",None)
        self.file("rows.json",self.rows)
        with self.assertRaisesRegex(ValueError,"年龄"):
            handoff.freeze(self.args)
        self.assertFalse(self.args.output.exists())

    def test_ordinary_same_person_multi_outfit_requires_each_occasion_and_actual_prompt(self):
        states=[dict(reference="掌柜冬装CH",story_character_id="keeper",age=32,episodes=[1],prompt="棉袄"),
                dict(reference="掌柜夏装CH",story_character_id="keeper",age=32,episodes=[2],prompt="布衫")]
        with self.assertRaisesRegex(ValueError,"WARDROBE_STATE_NOT_IN_PROMPT"):
            handoff.check_prompt_batch(states,{"image_aesthetic_profile":"project"})
        for state, occasion in zip(states, ["冬天值班","夏日探亲"]):
            state.update(wardrobe_occasion=occasion, wardrobe_signature=state["prompt"])
        self.assertEqual(handoff.check_prompt_batch(states,{"image_aesthetic_profile":"project"})["status"],"PASS")
        states[1].update(prompt="棉袄",wardrobe_signature="棉袄")
        with self.assertRaisesRegex(ValueError,"CROSS_OCCASION_COSTUME_REPEAT"):
            handoff.check_prompt_batch(states,{"image_aesthetic_profile":"project"})
        states[1]["wardrobe_continuity_reason"]="承接前场，连续穿同一套值班棉袄去见家人"
        self.assertEqual(handoff.check_prompt_batch(states,{"image_aesthetic_profile":"project"})["status"],"PASS")

    def test_director_and_batch_character_prompt_disagreement_cannot_freeze(self):
        reg = [dict(reference_tag=r["reference"],asset_id=r["asset_id"]) for r in self.rows]
        reg[0]["prompt"]="另一套衣服"
        self.file("asset_context.json",{"assets":reg})
        with self.assertRaisesRegex(ValueError,"掌柜冬装CH.*实际送模"):
            handoff.freeze(self.args)
        self.assertFalse(self.args.output.exists())

if __name__=="__main__":
    unittest.main()
