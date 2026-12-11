"""Regression cases for dropped identity metadata, partial requests and false i2i receipts."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_base_image_prompts import dependency_issues
import submission_checks as checks
from validate_records import RecordError, file_digest


class ParentInputs(unittest.TestCase):
    def test_alias_fallback_does_not_join_different_ages_people_or_group_boards(self):
        root = dict(reference="林老师工作CH", originalName="林 老师", age=26,
                    story_character_id="teacher", identity_id="teacher26", depends_on=[])
        child = dict(reference="林老师休假CH", originalName="林老师", age=26, depends_on=[])
        self.assertEqual("SAME_PERSON_MISSING_PARENT_REFERENCE", dependency_issues([root, child])[0]["code"])
        mixed = dict(child, age_stage="成年")
        mixed.pop("age")
        self.assertEqual("SAME_PERSON_MISSING_PARENT_REFERENCE", dependency_issues([root, mixed])[0]["code"])
        child["depends_on"] = [root["reference"]]
        self.assertFalse(dependency_issues([child, root]))
        peers = [dict(root, reference="林老师少年CH", age=14, identity_id="teacher14"),
                 dict(root, reference="另一个林老师CH", story_character_id="other", identity_id="other26"),
                 dict(root, reference="师生合板CH", asset_kind="group")]
        self.assertFalse(dependency_issues([root, *peers]))
        peers[1]["depends_on"] = [root["reference"]]
        self.assertEqual("FOREIGN_CHARACTER_PARENT", dependency_issues([root, *peers])[0]["code"])

    def test_full_queue_checked_even_when_only_one_child_is_submitted(self):
        root = dict(reference="林老师工作CH", originalName="林老师", depends_on=[])
        child = dict(root, reference="林老师晚宴CH", identity_split_reason="随意填一条理由")
        request = [{"key": child["reference"], "imagegenArgs": {"prompt": "晚宴"}}]
        with self.assertRaisesRegex(RecordError, "SAME_PERSON_MISSING_PARENT_REFERENCE"):
            checks.check_submissions([root, child], None, None, "project", submissions=request)
        root["depends_on"] = [child["reference"]]
        child["depends_on"] = [root["reference"]]
        with self.assertRaisesRegex(RecordError, "CYCLIC_PARENT_DEPENDENCY"):
            checks.check_submissions([root, child], None, None, "project", submissions=request)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.manifest = self.folder / "manifest.json"
        self.key = "夜市夜景SC"
        self.queue = [dict(reference="夜市日景SC", asset_id="A", depends_on=[]),
                      dict(reference="店招PR", asset_id="B", depends_on=[]),
                      dict(reference=self.key, asset_id="C", depends_on=["夜市日景SC", "店招PR"])]
        self.assets = []
        self.paths = []
        for name, colour in (("A", "blue"), ("B", "green")):
            path = self.folder / f"{name}.png"
            self.paths.append(path)
            Image.new("RGB", (12, 8), colour).save(path)
            self.assets.append(dict(asset_id=name, status="approved",
                                    final_image=dict(path=path.name, sha256=file_digest(path))))
        self.manifest.write_text(json.dumps({"assets": self.assets}), encoding="utf-8")

    def test_every_parent_must_be_approved_and_included(self):
        self.assertEqual(self.paths, checks.approved_parent_paths(self.queue, self.key, self.manifest))
        args = {"prompt": "同一街市，石桥向左延伸，月光照亮店招。", "image": [str(p) for p in self.paths]}
        request = [{"key": self.key, "imagegenArgs": args}]
        def submit():
            return checks.check_submissions(self.queue, None, self.manifest, "project", submissions=request)
        result = submit()
        self.assertEqual("PASS", result["status"])
        self.assertEqual({"夜市日景SC", "店招PR"}, set(result["parent_sha256s_by_key"][self.key]))
        request[0]["textOnlyFromParentReason"] = "提示词已写明"
        with self.assertRaisesRegex(RecordError, "PARENT_REFERENCE_BYPASS_FORBIDDEN"):
            submit()
        del request[0]["textOnlyFromParentReason"]
        args["image"].pop()
        with self.assertRaisesRegex(RecordError, "店招PR"):
            submit()
        self.paths[1].write_bytes(self.paths[0].read_bytes())
        with self.assertRaisesRegex(RecordError, "hash mismatch"):
            checks.approved_parent_paths(self.queue, self.key, self.manifest)
        self.assets[1]["status"] = "reviewed"
        self.manifest.write_text(json.dumps({"assets": self.assets}), encoding="utf-8")
        with self.assertRaisesRegex(RecordError, "缺少已采用"):
            checks.approved_parent_paths(self.queue, self.key, self.manifest)

    def test_receipt_must_cover_adopted_parent_hashes(self):
        receipt = self.folder / "receipt.json"
        hashes = [file_digest(path) for path in self.paths]
        data = dict(key=self.key, status="completed", mode="i2i", reference_sha256s=hashes,
                    parent_sha256s=dict(zip(self.queue[-1]["depends_on"], hashes)))
        def verify():
            receipt.write_text(json.dumps(data), encoding="utf-8")
            return checks.verify_execution_receipts(self.queue, receipt, manifest_path=self.manifest)
        self.assertEqual(1, verify()["derived_receipts_verified"])
        data["mode"] = "unverified"
        with self.assertRaisesRegex(RecordError, "MODE_UNVERIFIED"):
            verify()
        data["mode"] = "i2i"
        data["status"] = "dry_run"
        with self.assertRaisesRegex(RecordError, "NOT_COMPLETED"):
            verify()
        data["status"] = "completed"
        hashes.pop()
        with self.assertRaisesRegex(RecordError, "HASH_MISMATCH"):
            verify()
        data["parent_sha256s"]["店招PR"] = hashes[0]
        with self.assertRaisesRegex(RecordError, "HASH_MISMATCH"):
            verify()

    def test_ordinary_character_cannot_substitute_an_unrelated_reference(self):
        parent = dict(reference="齐宁CH", identity_id="face", asset_id="A", depends_on=[])
        child = dict(reference="齐宁春装CH", identity_id="face", asset_id="B", depends_on=["齐宁CH"])
        with self.assertRaisesRegex(RecordError, "母版整图"):
            checks.validate_parent_inputs([parent, child], child["reference"], [self.paths[1]],
                                          manifest_path=self.manifest)
