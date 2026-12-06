#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import BinaryIO
from xml.etree import ElementTree as ET


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
STRICT_W = "{http://purl.oclc.org/ooxml/wordprocessingml/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
MATH_TEXT = {"{http://schemas.openxmlformats.org/officeDocument/2006/math}t",
             "{http://purl.oclc.org/ooxml/officeDocument/math}t"}


def _legacy_body(root: ET.Element) -> str:
    """Exact text and line coordinates used by signed V1–V8 handoffs."""
    paragraphs = []
    for p in root.iter(W + "p"):
        chunks = []
        for node in p.iter():
            if node.tag == W + "t" and node.text:
                chunks.append(node.text)
            elif node.tag == W + "tab":
                chunks.append("\t")
            elif node.tag in {W + "br", W + "cr"}:
                chunks.append("\n")
        paragraphs.append("".join(chunks).rstrip())
    return "\n".join(paragraphs).strip() + "\n"


def _accepted_body(root: ET.Element) -> str:
    ns = next((ns for ns in (W, STRICT_W) if root.tag == ns + "document"), None)
    body = root.find(ns + "body") if ns else None
    if body is None:
        raise ValueError("DOCX 缺少可读取的 Word 正文 w:body")

    text_tags = MATH_TEXT | {ns + "t"}
    separators = {ns + "tab": "\t", ns + "br": "\n", ns + "cr": "\n",
                  ns + "noBreakHyphen": "\u2011", ns + "softHyphen": "\u00ad"}
    ignored = {ns + key for key in ("del", "moveFrom", "sdtPr", "sdtEndPr", "pPr", "rPr",
                                    "trPr", "tcPr", "tblPr", "sectPr", "customXmlPr")}

    def visible_children(node):
        for item in node:
            if item.tag in ignored:
                continue
            if (item.tag == ns + "tr" and item.find(f"{ns}trPr/{ns}del") is not None
                    or item.tag == ns + "tc" and item.find(f"{ns}tcPr/{ns}cellDel") is not None):
                continue
            if item.tag in {ns + "altChunk", ns + "subDoc", ns + "contentPart"}:
                ident = next((val for key, val in item.attrib.items() if key.endswith("}id")), "")
                raise ValueError(f"Word 正文含外部内容 {item.tag.split('}')[-1]} {ident}；"
                                 "需从包含该部分的可见正文导出完整 DOCX 或 UTF-8 文本再锁源")
            if item.tag == MC + "AlternateContent":
                # Different renderers can encode the very same words in different runs.
                # Inspect their accepted text before choosing one representation.
                variants = [v for v in item if v.tag in {MC + "Choice", MC + "Fallback"}]
                texts = ["".join(display_text(v)).strip() for v in variants]
                distinct = {t for t in texts if t}
                if len(distinct) > 1:
                    preview = " / ".join(dict.fromkeys(t[:32] for t in texts if t))
                    raise ValueError(f"Word 兼容分支有不同正文（{preview}），请核对显示版本后锁源")
                if variants:
                    selected = next((v for v, value in zip(variants, texts) if value), variants[0])
                    yield from visible_children(selected)
            else:
                yield item

    def display_text(node):
        for child in visible_children(node):
            if child.tag in text_tags:
                yield child.text or ""
            elif child.tag in separators:
                yield separators[child.tag]
            else:
                yield from display_text(child)
                if child.tag == ns + "p":
                    yield "\n"

    def read_paragraph(p):
        chunks, boxes = [], []

        def visit(node):
            for child in visible_children(node):
                if child.tag in text_tags:
                    chunks.append(child.text or "")
                elif child.tag in separators:
                    chunks.append(separators[child.tag])
                elif child.tag == ns + "txbxContent":
                    boxes.extend(body_lines(child))
                else:
                    visit(child)

        visit(p)
        line = "".join(chunks)
        merged = p.find(f"{ns}pPr/{ns}rPr/{ns}del") is not None
        # A textbox is a separate story. Read it once, at its anchoring paragraph.
        # Its words must never become part of the surrounding speaker's dialogue.
        return (line if line.strip() or not boxes else None), merged, boxes

    def paragraphs(block):
        for child in visible_children(block):
            if child.tag == ns + "p":
                yield read_paragraph(child)
            elif child.tag in {ns + "tbl", ns + "tc"}:
                yield None, False, ()  # A removed paragraph mark cannot cross a cell boundary.
                yield from paragraphs(child)
                yield None, False, ()
            else:
                yield from paragraphs(child)

    def body_lines(block):
        pending, anchored = None, []
        for line, merge_next, boxes in paragraphs(block):
            if line is not None:
                pending = (pending or "") + line
            anchored.extend(boxes)
            if not merge_next:
                if pending is not None:
                    yield pending.rstrip()
                    pending = None
                yield from anchored
                anchored.clear()
        if pending is not None:
            yield pending.rstrip()
        yield from anchored

    return "\n".join(body_lines(body)).strip() + "\n"


def extract(path: Path | BinaryIO, *, legacy_docx: bool = False) -> str:
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
    return _legacy_body(root) if legacy_docx else _accepted_body(root)


def normalized(text: str) -> str:
    return re.sub(r"\s+", "", text).replace("\u3000", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--output")
    ap.add_argument("--compare")
    args = ap.parse_args()
    docx = Path(args.docx)
    try:
        text = extract(docx)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError) as exc:
        ap.exit(1, f"DOCX 读取失败：{exc}\n")
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    payload = {
        "docx_sha256": hashlib.sha256(docx.read_bytes()).hexdigest(),
        "paragraphs": len(text.splitlines()),
        "characters": len(text),
    }
    if args.compare:
        other = Path(args.compare).read_text(encoding="utf-8")
        a, b = normalized(text), normalized(other)
        payload.update({
            "normalized_equal": a == b,
            "normalized_docx_chars": len(a),
            "normalized_compare_chars": len(b),
            "common_prefix_chars": next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))),
        })
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
