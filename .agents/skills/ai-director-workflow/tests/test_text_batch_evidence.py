from __future__ import annotations

from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import text_batch_evidence as evidence


def episode(n: int) -> str:
    return (f"第{n}集\n{n}-1\n场景：场景-病房\n人物：角色-陈峰\n道具：无\n片段1\n"
            "时长：8秒\n夜 内\n片段正文：\n陈峰是@[陈峰常服状态CH]。\n病房是@[病房夜间状态SC]。\n"
            "前缀：全程无BGM，无字幕。窗外有雨声。\n站位锁定：陈峰在画左门边面向病床。\n"
            f"0-4秒：\n镜头1：陈峰@[陈峰常服状态CH]伸手触门，第{n}集开镜。\n"
            f"4-8秒：\n镜头2：陈峰@[陈峰常服状态CH]握住门把，第{n}集收镜。\n")


class BatchEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.file = self.root / 'source.txt'
        self.md = self.root / 'script.md'
        self.ledger = self.root / 'reviews.sqlite'
        self.base = ''.join(episode(i) for i in range(1, 7))
        self.md.write_text(self.base, encoding='utf-8')

    def test_brief_cli_returns_selected_source_direct_assets_and_real_neighbor(self):
        self.file.write_text("第1集\n1-1 室内\n此前的话。\n第2集\n2-1 夜 内\n甲：看清了吗？\n\n乙：清楚。\n第3集\n3-1\n后来才揭晓。", encoding="utf8")
        self.md.write_text(self.base, encoding="utf8")
        queue = self.root / "assets.json"
        queue.write_text(json.dumps([
            {"reference": "木盒PR", "episodes": [1, 2], "prompt": "绘图细节"},
            {"reference": "母版CH", "episodes": [], "required_for_episodes": [2]},
        ]), encoding="utf8")
        argv = [sys.executable, "-B", "-X", "utf8", evidence.__file__, "brief", str(self.file),
                "--episodes", "2", "--assets", str(queue), "--previous-md", str(self.md)]
        result = json.loads(subprocess.check_output(argv))
        self.assertEqual(result["episodes"], [{"episode": 2, "start_line": 4, "end_line": 8,
                          "source_text": "第2集\n2-1 夜 内\n甲：看清了吗？\n\n乙：清楚。"}])
        self.assertEqual(result["assets"], [{"reference": "木盒PR", "episodes": [2]}])
        self.assertEqual(result["previous"]["md_sha256"], evidence.digest(self.md.read_bytes()))
        self.assertIn("第1集收镜", result["previous"]["last_shot"])
        self.assertNotIn("第1集开镜", result["previous"]["last_shot"])
        self.assertNotIn("绘图细节", str(result))

    def test_brief_fails_on_wrong_source_missing_scope_or_missing_neighbor(self):
        self.file.write_text("第2集\n2-1\n甲进门。\n第4集\n4-1\n乙离开。", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "指纹"):
            evidence.batch_material(self.file, range(2, 3), None, None, "0"*64)
        with self.assertRaisesRegex(ValueError, "范围"):
            evidence.batch_material(self.file, range(2, 5), None, None)
        self.md.write_text(episode(3), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "相邻的第2集"):
            evidence.batch_material(self.file, range(4, 5), None, self.md)

    def test_inferred_first_and_metadata(self):
        self.file.write_text("剧名\n1-1 夜 内 病房\n人物：陈峰\n△桌角有钥匙。\n第2集 门\n场景：走廊\n时间：夜／内\n人物：小陆\n小陆：我来取。\n", encoding='utf-8')
        result = evidence.source_index(self.file, None)
        a,b = result['episodes']
        self.assertEqual([(x['episode'],x['explicit']) for x in [a,b]], [(1,False),(2,True)])
        self.assertEqual(a['scenes'][0]['first_content'], '△桌角有钥匙。')
        self.assertEqual(b['scenes'][0]['first_content_line'], 9)
        self.assertEqual(len(b['scenes'][0]['metadata']), 3)
        self.assertIsNone(b['scenes'][0]['heading_line'])

    def test_real_later_episodes_do_not_create_one(self):
        self.file.write_text("书名\n第十二集\n甲：回家。\n第十三集\n乙：好。", encoding='utf-8')
        self.assertEqual([x['episode'] for x in evidence.source_index(self.file, None)['episodes']], [12,13])
        self.file.write_text("甲：回家。", encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'default-episode'):
            evidence.source_index(self.file, None)
        self.assertEqual(evidence.source_index(self.file, 7)['episodes'][0]['scenes'][0]['first_content'],'甲：回家。')

    def test_body_before_first_explicit_scene_and_docx(self):
        docx = self.root/'plain.docx'
        lines = ['第2集','甲：别走。','2-1 日 内','地点：学校','乙：我没有走。']
        ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        with ZipFile(docx,'w') as z:
            z.writestr('word/document.xml',f'<w:document xmlns:w="{ns}"><w:body>'+''.join(f'<w:p><w:r><w:t>{s}</w:t></w:r></w:p>' for s in lines)+'</w:body></w:document>')
        scene=evidence.source_index(docx, None)['episodes'][0]['scenes'][0]
        self.assertEqual(scene['first_content'],'甲：别走。')
        self.assertEqual(scene['metadata'], [{'line':4,'text':'地点：学校'}])

    def seams(self):
        return evidence.seam_report(self.md,self.ledger,'2,4,6')

    def review(self):
        data=self.seams()
        for row in data['pending']:
            row['note']='前镜握门，下一集对应门侧的朝向，换景后由第一镜重新交代人物。'
        return data

    def test_batch_atomic_and_reject_stale(self):
        review=self.review()
        review['pending'][-1]['note']=''
        with self.assertRaisesRegex(ValueError,'接缝'):
            evidence.approve(self.md,self.ledger,'2,4,6',review)
        self.assertFalse(self.ledger.exists())
        review=self.review()
        self.md.write_text(self.base.replace('第3集开镜','第三集换到窗前'), encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'接缝'):
            evidence.approve(self.md,self.ledger,'2,4,6',review)
        self.assertFalse(self.ledger.exists())

    def test_review_middle_head_tail(self):
        review=self.review()
        self.assertEqual(evidence.approve(self.md,self.ledger,'2,4,6',review),2)
        self.assertEqual(self.seams()['pending'],[])
        self.md.write_text(self.base.replace('第3集收镜','第三集改中间'),encoding='utf-8')
        newer=self.seams()
        self.assertNotEqual(review['episode_sha256']['3'],newer['episode_sha256']['3'])
        self.assertEqual(newer['pending'],[])
        for original,new,expected in [('第3集开镜','第三集换到窗前','2->3'),('第4集收镜','第四集放开门把手','4->5')]:
            self.md.write_text(self.base.replace(original,new), encoding='utf-8')
            self.assertEqual([r['boundary'] for r in self.seams()['pending']],[expected])

    def test_station_and_shot_timing_participate(self):
        evidence.approve(self.md,self.ledger,'2,4,6',self.review())
        for before,after in [('画左门边','画右门边'),('0-4秒','0-3秒')]:
            self.md.write_text(self.base.replace(episode(3),episode(3).replace(before,after)),encoding='utf-8')
            self.assertEqual([r['boundary'] for r in self.seams()['pending']],['2->3'])

    def test_output_refuses_source_alias(self):
        with self.assertRaisesRegex(ValueError,'重合'):
            evidence.write_json({},self.md,(self.md,))
        self.assertEqual(self.md.read_text(encoding='utf-8'),self.base)

    def test_first_read_and_context_cli(self):
        self.file.write_text("第1集\n1-1 日 内\n隔壁传来落物声。\n", encoding="utf-8")
        self.md.write_text(episode(1).replace("伸手触门", "看见门外又起回响"), encoding="utf-8")
        queue = self.root / "jobs.json"
        jobs = [dict(reference="陈峰常服状态CH", prompt="立领衬衣", depends_on=["陈峰母图CH"]),
                dict(reference="陈峰母图CH", prompt="方脸短发", depends_on=[]),
                dict(reference="病房夜间状态SC", prompt="病床在门对面", depends_on=[])]
        queue.write_text(json.dumps(jobs), encoding="utf-8")
        first = self.root / "read.json"
        cmd = [sys.executable, "-B", "-X", "utf8", evidence.__file__]
        shared = [str(self.md), "--episodes", "1", "--assets", str(queue)]
        data = json.loads(subprocess.check_output(cmd + ["first-read"] + shared))
        self.assertIn("看见门外又起回响", str(data))
        self.assertNotIn("隔壁传来落物声", str(data))
        self.assertNotIn("advisory", str(data))
        self.assertNotIn("方脸短发", str(data))
        later = cmd + ["context"] + shared + ["--source", str(self.file), "--first-read", str(first)]
        first.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(subprocess.run(later, capture_output=True).returncode, 2)
        data["episodes"][0]["first_read"] = "只听得见回声，看不清指的是什么。"
        first.write_text(json.dumps(data), encoding="utf-8")
        opened = json.loads(subprocess.check_output(later))
        self.assertIn("隔壁传来落物声", str(opened))
        self.assertEqual(opened["advisory"][0]["shot"], 1)
        self.assertEqual(len(opened["direct_assets"]), 2)
        jobs[1]["prompt"] += "戴眼镜"
        queue.write_text(json.dumps(jobs), encoding="utf-8")
        self.assertEqual(subprocess.run(later, capture_output=True).returncode, 2)

    def test_advice_ignores_literal_taste_and_quoted_line(self):
        sample = episode(1).replace("伸手触门", "用舌尖尝一口，说：“看见隔壁响起脚步声。”")
        jobs = [dict(reference=name, prompt="绘图", depends_on=[]) for name in ("陈峰常服状态CH", "病房夜间状态SC")]
        data = evidence.episode_read_view(sample, jobs)
        data["episodes"][0]["first_read"] = "人物先尝味后开口。"
        self.assertEqual(evidence.open_context(data, data)["advisory"], [])

    def test_unchanged_episode_and_unrelated_assets_keep_version(self):
        jobs = [dict(reference=name, prompt="绘图", depends_on=[]) for name in ("陈峰常服状态CH", "病房夜间状态SC")]
        first = evidence.episode_review_hashes(self.base, jobs)
        jobs.append(dict(reference="甲CH", prompt="侧脸", depends_on=[]))
        second = evidence.episode_review_hashes(self.base.replace("第4集开镜", "第四集先停一下"), jobs)
        self.assertEqual([e for e in first if first[e] != second[e]], [4])

    def test_context_prompts_for_threshold_and_multiple_destinations(self):
        sample = episode(1).replace("在画左门边", "站在门外").replace("伸手触门", "推过门槛")
        sample = sample.replace("握住门把", "将纸条递到甲、乙手中")
        jobs = [dict(reference=name, prompt="绘图", depends_on=[]) for name in ("陈峰常服状态CH", "病房夜间状态SC")]
        data = evidence.episode_read_view(sample, jobs)
        data["episodes"][0]["first_read"] = "门外的人向里探身。"
        flags = evidence.open_context(data, data)["advisory"]
        self.assertEqual([row["shot"] for row in flags], [1, 2])

    def test_empty_source_and_status_only_receipt(self):
        self.file.write_text('  \n',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'正文为空'):
            evidence.source_index(self.file,1)
        review=self.review()
        review['pending'][0]['note']='PASS'
        with self.assertRaisesRegex(ValueError,'真实意见'):
            evidence.approve(self.md,self.ledger,'2,4,6',review)
        self.assertFalse(self.ledger.exists())


if __name__ == '__main__':
    unittest.main()
