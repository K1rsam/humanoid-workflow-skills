#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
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


def normalized(text: str) -> str:
    return re.sub(r"\s+", "", text).replace("\u3000", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--output")
    ap.add_argument("--compare")
    args = ap.parse_args()
    docx = Path(args.docx)
    text = extract(docx)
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
