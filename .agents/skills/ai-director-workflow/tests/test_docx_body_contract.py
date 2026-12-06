"""The author, cast ledger and scene gate read the same accepted Word body."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import extract_docx_text_for_workflow as reader
from source_asset_bindings import source_context
from source_scene_order import build_source_scene_order
from text_batch_evidence import source_index


def para(text):
    return f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def alternate(primary, fallback):
    return (f'<mc:AlternateContent><mc:Choice Requires="wps">{primary}</mc:Choice>'
            f'<mc:Fallback>{fallback}</mc:Fallback></mc:AlternateContent>')


class WordBodyContract(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "正本.docx"

    def write(self, body):
        with ZipFile(self.path, "w") as zf:
            zf.writestr("word/document.xml", f'<w:document xmlns:w="{reader.W[1:-1]}" '
                        f'xmlns:mc="{reader.MC[1:-1]}" xmlns:wps="urn:wps" xmlns:r="urn:rels" '
                        f'xmlns:wp="urn:wp"><w:body>{body}</w:body></w:document>')
        return sha256(self.path.read_bytes()).hexdigest()

    def test_ordinary_table_and_nested_control_keep_signed_paragraph_coordinates(self):
        table = ("<w:tbl><w:tr><w:tc>" + para("姓名") + "<w:tbl><w:tr><w:tc>"
                 + para("小陈") + "</w:tc></w:tr></w:tbl></w:tc><w:tc>" + para("夜班")
                 + "</w:tc></w:tr></w:tbl>")
        self.write(para("第1集") + '<w:sdt><w:sdtContent>' + para("1-1 日 内") + table
                   + '</w:sdtContent></w:sdt><w:p/><w:p><w:r><w:t>甲</w:t><w:tab/>'
                     '<w:t>乙</w:t><w:br/><w:t>丙</w:t></w:r></w:p>')
        text = reader.extract(self.path)
        self.assertEqual(text, "第1集\n1-1 日 内\n姓名\n小陈\n夜班\n\n甲\t乙\n丙\n")
        self.assertEqual(text, reader.extract(self.path, legacy_docx=True))

    def test_floating_box_once_after_anchor_and_same_lines_through_author_and_gate(self):
        box = '<w:txbxContent>' + para("△ 门把静止。") + '</w:txbxContent>'
        media = alternate('<w:drawing><wp:anchor>' + box + '</wp:anchor></w:drawing>',
                          '<w:pict>' + box + '</w:pict>')
        anchor = '<w:p><w:r><w:t>甲：等</w:t>' + media + '<w:t>一下。</w:t></w:r></w:p>'
        digest = self.write(para("第1集") + para("1-1 日 内") + anchor + para("1-2 日 外"))
        expected = ["第1集", "1-1 日 内", "甲：等一下。", "△ 门把静止。", "1-2 日 外"]
        self.assertEqual(reader.extract(self.path).splitlines(), expected)
        old = reader.extract(self.path, legacy_docx=True)
        self.assertEqual(old.count("△ 门把静止。"), 4)
        indexed = source_index(self.path, None)["episodes"][0]["scenes"]
        self.assertEqual([row["heading_line"] for row in indexed], [2, 5])
        self.assertEqual(source_context(self.path, {1}, digest)[0], expected)
        new = build_source_scene_order(self.path, digest, [1])
        historical = build_source_scene_order(self.path, digest, [1], legacy_docx=True)
        self.assertEqual(new["episodes"][0]["scenes"][-1]["line"], 5)
        self.assertEqual(historical["episodes"][0]["scenes"][-1]["line"], 6)

    def test_accepted_revisions_keep_inserted_and_moved_destination_only(self):
        deleted = '<w:del w:id="3"/>'
        row = lambda props, text: '<w:tr><w:trPr>' + props + '</w:trPr><w:tc>' + para(text) + '</w:tc></w:tr>'
        edited = ('<w:p><w:del><w:r><w:delText>改掉的话</w:delText></w:r></w:del>'
                  '<w:moveFrom><w:r><w:t>出门。</w:t></w:r></w:moveFrom>'
                  '<w:ins><w:r><w:t>甲：去吧。</w:t></w:r></w:ins></w:p>'
                  + '<w:moveTo>' + para("出门。") + '</w:moveTo>')
        table = ('<w:tbl>' + row(deleted, "已删场") + row('<w:trPrChange><w:trPr>'
                 + deleted + '</w:trPr></w:trPrChange>', "保留") + '</w:tbl>')
        self.write(edited + table)
        self.assertEqual(reader.extract(self.path), "甲：去吧。\n出门。\n保留\n")
        self.assertIn("已删场", reader.extract(self.path, legacy_docx=True))

    def test_removed_paragraph_mark_merges_in_place_within_a_cell(self):
        mark = '<w:p><w:pPr><w:rPr><w:del/></w:rPr></w:pPr><w:r><w:t>甲：</w:t></w:r></w:p>'
        table = '<w:tbl><w:tr><w:tc>' + mark + '</w:tc><w:tc>' + para("乙") + '</w:tc></w:tr></w:tbl>'
        self.write(mark + para("知道了。") + table)
        self.assertEqual(reader.extract(self.path), "甲：知道了。\n甲：\n乙\n")

        box = '<w:pict><w:txbxContent>' + para("△ 门外有脚步。") + '</w:txbxContent></w:pict>'
        self.write(mark.replace("</w:p>", box + "</w:p>") + para("知道了。"))
        self.assertEqual(reader.extract(self.path), "甲：知道了。\n△ 门外有脚步。\n")

    def test_conflicting_or_unresolved_content_is_not_reported_as_a_complete_source(self):
        self.write(alternate(para("进门"), para("出门")))
        with self.assertRaisesRegex(ValueError, "兼容分支"):
            reader.extract(self.path)
        self.write(para("前文") + '<w:altChunk r:id="rId8"/>' + para("后文"))
        target = self.path.with_suffix(".txt")
        target.write_text("原工作稿", encoding="utf-8")
        proc = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / "extract_docx_text_for_workflow.py"),
                               str(self.path), "--output", str(target)], capture_output=True, encoding="utf-8")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("altChunk rId8", proc.stderr)
        self.assertEqual(target.read_text(encoding="utf8"), "原工作稿")
        self.assertEqual(reader.extract(self.path, legacy_docx=True), "前文\n后文\n")

    def test_text_in_fallback_and_only_text_in_anchor_are_still_read(self):
        box = '<w:txbxContent>' + para("甲：谁？") + '</w:txbxContent>'
        self.write(para("第1集") + '<w:p><w:r>' + alternate("<w:pict/>", box) + '</w:r></w:p>' + para("完"))
        self.assertEqual(reader.extract(self.path), "第1集\n甲：谁？\n完\n")


if __name__ == "__main__":
    unittest.main()
