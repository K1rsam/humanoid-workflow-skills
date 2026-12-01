import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_records import RecordError, validate_cast_images


class CastImageTests(unittest.TestCase):
    def setUp(self):
        self.ref = "送信员日常CH"
        self.row = {"reference": self.ref, "asset_id": "CH07", "filename": "角色-送信员日常.png",
                    "identity_id": "FACE07", "episodes": [1]}
        self.person = {"id": "ROLE07", "refs": [self.ref]}
        use = {"id": "ROLE07", "ref": self.ref}
        self.coverage = {"identities": [self.person, {"id": "旁白", "refs": []}],
                         "cards": [{"cast": [use]}, {"cast": [use]}]}
        self.binding = {"character_id": "CHAR07", "identity_id": "FACE07", "age_stage": "adult",
                        "hair_version": "short", "identity_version": "v1"}
        self.char = {"character_id": "CHAR07", "identity_id": "FACE07", "story_character_id": "ROLE07",
                     "identity_master": {"sha256": "a" * 64}}
        self.board = {"asset_id": "CH07", "canonical_name": "送信员日常", "export_name": self.row["filename"],
                      "asset_kind": "character", "stage": "five_view", "bindings": [self.binding],
                      "status": "approved"}
        self.queue = [self.row]
        self.manifest = {"assets": [self.board], "characters": [self.char]}

    def verify(self, **kwargs):
        return validate_cast_images(self.manifest, self.coverage, self.queue, **kwargs)

    def test_recurring_minor_actor_uses_one_image_and_narrator_none(self):
        self.assertEqual(self.verify()["character_refs_checked"], 1)
        self.manifest["assets"].clear()
        with self.assertRaisesRegex(RecordError, "未在采用清单登记"):
            self.verify()

    def test_pending_registered_is_not_released(self):
        self.board.update(status="queued", stage="design")
        self.assertEqual(self.verify(require_approved=False)["cast_image_status"], "REGISTERED")
        with self.assertRaisesRegex(RecordError, "缺通过实审"):
            self.verify()

    def test_do_not_substitute_another_actor_or_crowd(self):
        self.char["story_character_id"] = "ROLE08"
        with self.assertRaisesRegex(RecordError, "其他故事人物"):
            self.verify()
        self.char["story_character_id"] = "ROLE07"
        for kind, stage in (("extras", "extras"), ("prop", "prop")):
            with self.subTest(kind=kind):
                self.board.update(asset_kind=kind, stage=stage)
                with self.assertRaisesRegex(RecordError, "单人角色图"):
                    self.verify()

    def test_actual_age_matches_director_numeric_age_and_stage(self):
        self.row.update(age=13, age_stage="minor")
        for stage in ("13岁", "12–14岁", "child"):
            with self.subTest(stage=stage):
                self.binding["age_stage"] = stage
                self.assertEqual(self.verify()["character_refs_checked"], 1)
        for stage in ("16岁", "22岁", "adult", "未登记"):
            with self.subTest(stage=stage), self.assertRaisesRegex(RecordError, "年龄|age_stage"):
                self.binding["age_stage"] = stage
                self.verify()

    def test_reused_costume_must_match_the_identity_master(self):
        second = dict(self.row, reference="送信员雨衣CH", asset_id="CH08", filename="角色-送信员雨衣.png")
        self.person["refs"].append(second["reference"])
        self.coverage["cards"][1]["cast"] = [{"id": "ROLE07", "ref": second["reference"]}]
        self.queue.append(second)
        self.manifest["characters"].append(dict(self.char, character_id="ALT07"))
        self.manifest["assets"].append(dict(self.board, asset_id="CH08", canonical_name="送信员雨衣",
                                            export_name=second["filename"],
                                            bindings=[dict(self.binding, character_id="ALT07")]))
        self.assertEqual(self.verify()["character_refs_checked"], 2)
        self.manifest["characters"][-1]["identity_master"] = {"sha256": "b" * 64}
        with self.assertRaisesRegex(RecordError, "两套不同"):
            self.verify()

    def test_fixed_ensemble_checks_actual_binding_order(self):
        self.person["member"] = "左起第一人"
        self.coverage["identities"].append({"id": "ROLE08", "refs": [self.ref], "member": "左起第2人"})
        self.coverage["cards"][0]["cast"].append({"id": "ROLE08", "ref": self.ref})
        self.manifest["characters"].append(dict(self.char, character_id="CHAR08", story_character_id="ROLE08"))
        self.board.update(asset_kind="extras", stage="extras")
        self.board["bindings"].append(dict(self.binding, character_id="CHAR08"))
        self.assertEqual(self.verify()["character_refs_checked"], 1)
        self.board["bindings"].reverse()
        with self.assertRaisesRegex(RecordError, "席位"):
            self.verify()

    def test_collective_crowd_and_parent_only_identity(self):
        self.person["group"] = True
        self.board.update(asset_kind="extras", stage="extras")
        self.assertEqual(self.verify()["character_refs_checked"], 1)
        self.queue.append(dict(self.row, reference="送信员母版CH", asset_id="MASTER", episodes=[],
                               asset_kind="character", story_character_id="送信员"))
        self.row["depends_on"] = ["送信员母版CH"]
        with self.assertRaisesRegex(RecordError, "故事身份未登记"):
            self.verify()

    def test_legacy_parent_chain_without_metadata_checks_adopted_owner(self):
        self.row["depends_on"] = ["换装母版CH"]
        for ref, parent in (("换装母版CH", ["选角母版CH"]), ("选角母版CH", [])):
            self.queue.append({"reference": ref, "depends_on": parent})
            self.manifest["assets"].append(dict(self.board, asset_id=ref, canonical_name=ref[:-2],
                                                export_name="角色-" + ref[:-2] + ".png"))
        self.assertEqual(self.verify()["character_refs_checked"], 3)
        self.manifest["assets"][-1]["status"] = "queued"
        with self.assertRaisesRegex(RecordError, "选角母版CH"):
            self.verify()
        self.manifest["assets"].pop()
        with self.assertRaisesRegex(RecordError, "未在采用清单登记"):
            self.verify()

    def test_unclear_legacy_master_of_two_people_requires_identification(self):
        ref = "司机日常CH"
        self.coverage["identities"].append({"id": "ROLE09", "refs": [ref]})
        self.coverage["cards"][0]["cast"].append({"id": "ROLE09", "ref": ref})
        self.row["depends_on"] = ["旧板CH"]
        self.queue.extend([{"reference": ref, "depends_on": ["旧板CH"]},
                           {"reference": "旧板CH", "depends_on": []}])
        with self.assertRaisesRegex(RecordError, "母版归属不明确"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
