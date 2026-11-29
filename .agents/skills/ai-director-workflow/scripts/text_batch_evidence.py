"""Read source scene evidence and reuse reviewed interfaces between Humanoid text batches."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from zipfile import BadZipFile

from extract_docx_text_for_workflow import extract
from humanoid_prompt_quality import SHOT_LINE, TIMED_SHOT_PAIR


NUM = r"[0-9零〇一二两三四五六七八九十百千]+"
EP = re.compile(rf"^(?:#{{1,6}}\s*)?第\s*({NUM})\s*集(?:[\s《（(：:—\-].*)?$")
NUMBERED = re.compile(r"^(?:#{1,6}\s*)?(\d+)\s*[-－—.]\s*(\d+)(?=$|[\s:：、，,｜|]).*$")
LOCAL_SCENE = re.compile(rf"^(?:#{{1,6}}\s*)?(?:场景|场次|SCENE)\s*({NUM})(?:[\s:：、，,｜|].*)?$", re.I)
META = re.compile(r"^(?:(?:场景|地点|时间|人物|在场人物|出场人物|角色|出场角色|场地|时空|场次信息)\s*[:：]|(?:在场|本场发声)[　 \t:：])")
TIME_SPACE = re.compile(r"^(?:日|夜|晨|昏|白天|清晨|黄昏|傍晚|凌晨|当晚)\s*[/／·、 \t]\s*(?:内|外|内外)(?:景)?$")
CARD = re.compile(r"(?m)^片段\s*(\d+)[ \t]*$")
END_ANCHOR = re.compile(r"(?m)^\[末态锚点\][ \t　]*(.+)$")
CURRENT_SCHEMA = 1


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def number(token: str) -> int:
    if token.isdigit():
        return int(token)
    digits = dict(zip("零一二三四五六七八九〇两", (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 2)))
    total = current = 0
    for char in token:
        if char in digits:
            current = current * 10 + digits[char]
        elif char in "十百千":
            total += (current or 1) * {"十": 10, "百": 100, "千": 1000}[char]
            current = 0
        else:
            raise ValueError(f"集场号混用数制 {token}")
    return total + current


def source_index(path: Path, default_episode: int | None) -> dict:
    raw = path.read_bytes()
    if path.suffix.lower() == ".docx":
        body = extract(io.BytesIO(raw))
    elif path.suffix.lower() in (".md", ".txt"):
        body = raw.decode("utf-8-sig")
    else:
        raise ValueError("正本支持 DOCX、UTF-8 TXT/MD；其他格式使用已核准的提取文本")
    if not body.strip():
        raise ValueError("正本正文为空")
    lines = body.splitlines()
    headings, episodes = {}, []
    active = None
    for line_no, line in enumerate(lines, 1):
        s = line.strip()
        ep, scene, local = EP.fullmatch(s), NUMBERED.fullmatch(s), LOCAL_SCENE.fullmatch(s)
        if ep:
            ident = number(ep[1])
        elif scene:
            ident = int(scene[1])
        else:
            if local:
                headings[line_no] = s
            continue
        if ident != active or ep:
            if episodes and ident <= episodes[-1][0]:
                raise ValueError(f"第{line_no}行集号倒序或重复 {s}，核对正本")
            episodes.append((ident, line_no, bool(ep)))
            active = ident
        if scene:
            headings[line_no] = line
    if not episodes:
        if default_episode is None or default_episode < 1:
            raise ValueError("正本没有集号或集-场编号，请使用已确认范围的 --default-episode N")
        episodes.append((default_episode, 1, False))

    result = []
    for i, (ident, start, explicit) in enumerate(episodes):
        end = episodes[i + 1][1] - 1 if i + 1 < len(episodes) else len(lines)
        body_start = start + int(explicit)
        marks = [n for n in range(body_start, end + 1) if n in headings] or [None]
        scenes = []
        for j, head_line in enumerate(marks):
            # Material before an explicit first scene still belongs to this source range.
            first = body_start if j == 0 else head_line
            last = marks[j + 1] - 1 if j + 1 < len(marks) else end
            meta = []
            for n in range(head_line + 1 if head_line else first, last + 1):
                s = lines[n - 1].strip()
                if not s:
                    continue
                if META.match(s) or TIME_SPACE.fullmatch(s):
                    meta.append({"line": n, "text": lines[n - 1]})
                else:
                    break
            exclude = {e["line"] for e in meta} | {head_line}
            first_content = next((n for n in range(first, last + 1) if n not in exclude and lines[n - 1].strip()), None)
            scenes.append({"ordinal": j + 1, "start": first, "end": last,
                           "heading_line": head_line, "heading": headings.get(head_line), "metadata": meta,
                           "first_content_line": first_content, "first_content": lines[first_content - 1] if first_content else None})
        result.append({"episode": ident, "line": start, "explicit": explicit, "scenes": scenes})
    return {"schema": CURRENT_SCHEMA, "source_sha256": digest(raw), "line_count": len(lines),
            "before_first_episode_lines": episodes[0][1] - 1, "episodes": result}


def assemble_boundary(episode: int, text: str, last: bool) -> str:
    cards = list(CARD.finditer(text))
    if not cards:
        raise ValueError(f"第{episode}集没有标准片段")
    card = cards[-1] if last else cards[0]
    stop = len(text) if last or len(cards) == 1 else cards[1].start()
    block = text[card.end():stop]
    shots = list(TIMED_SHOT_PAIR.finditer(block))
    if not shots or len(shots) != len(SHOT_LINE.findall(block)):
        raise ValueError(f"第{episode}集片段{card[1]}首末镜缺少对应时间或镜头正文")
    shot = shots[-1] if last else shots[0]
    if not shot[4].strip():
        raise ValueError(f"第{episode}集片段{card[1]}边界镜头为空")
    scenes = [l.strip() for l in text[:card.start()].splitlines() if NUMBERED.fullmatch(l.strip())]
    if not scenes:
        raise ValueError(f"第{episode}集片段{card[1]}缺场号")
    # Scope is this card: include its actual cast / location mappings, opening anchor and sound.
    headers = [line.strip() for line in block[:shots[0].start()].splitlines()
               if line.strip() and not line.startswith(("时长：", "时长:", "片段正文：", "片段正文:"))]
    if not any(s.startswith(("站位锁定：", "站位锁定:", "站位参考图是@[")) for s in headers):
        raise ValueError(f"第{episode}集片段{card[1]}缺开镜文字锚点或已绑定站位图")
    anchor = END_ANCHOR.search(block[shot.end():]) if last else None
    parts = [f"第{episode}集", scenes[-1], card[0], *headers, shot[0]]
    if anchor:
        parts.append("[末态锚点] " + anchor[1].strip())
    return "\n".join(parts)


def reviewed_edges(ledger: Path) -> dict:
    if not ledger.exists():
        return {}
    with closing(sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='seams'").fetchone():
            raise ValueError(f"接缝台账格式错误 {ledger}")
        return {key: (sha, note) for key, sha, note in db.execute("SELECT boundary, sha256, note FROM seams")}


def seam_report(path: Path, ledger: Path, batch_ends: str | None) -> dict:
    text = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    starts = list(re.finditer(r"(?m)^第[ \t]*(\d+)[ \t]*集[ \t]*$", text))
    eps = [int(m[1]) for m in starts]
    if not eps or any(b <= a for a, b in zip(eps, eps[1:])):
        raise ValueError("分镜缺少第N集或集号重复/倒序")
    ends = {int(s.strip()) for s in batch_ends.split(",")} if batch_ends else set(eps)
    if ends - set(eps):
        raise ValueError(f"输入缺少指定批尾集 {sorted(ends - set(eps))}")
    claimed = reviewed_edges(ledger)
    episodes, pending = {}, []
    checked = 0
    previous_tail = None
    for i, (ep, mark) in enumerate(zip(eps, starts)):
        part = text[mark.start():starts[i + 1].start() if i + 1 < len(starts) else len(text)].strip()
        episodes[str(ep)] = digest(part.encode())
        if previous_tail is not None:
            head = assemble_boundary(ep, part, last=False)
            boundary = f"{eps[i - 1]}->{ep}"
            proof = digest(json.dumps([previous_tail, head], ensure_ascii=False, separators=(",", ":")).encode())
            if claimed.get(boundary, (None,))[0] != proof:
                pending.append({"boundary": boundary, "sha256": proof,
                                "upstream_tail": previous_tail, "downstream_head": head, "note": ""})
            checked += 1
        previous_tail = assemble_boundary(ep, part, last=True) if ep in ends and i + 1 < len(starts) else None
    return {"schema": CURRENT_SCHEMA, "episode_sha256": episodes, "boundaries": checked,
            "reviewed": checked - len(pending), "pending": pending}


def approve(path: Path, ledger: Path, batch_ends: str | None, reviews: dict) -> int:
    rows = reviews.get("pending")
    if reviews.get("schema") != CURRENT_SCHEMA or not isinstance(rows, list) or not rows:
        raise ValueError("请提供 seams 返回的待审表，逐条填写 note")
    current = seam_report(path, ledger, batch_ends)
    pending = {r["boundary"]: r for r in current["pending"]}
    if len(rows) != len(pending):
        raise ValueError("待审项数量已变化，请重新读取接缝")
    seen = set()
    inserts = []
    for row in rows:
        key = row["boundary"]
        expected = pending.get(key)
        note = row.get("note")
        if (not expected or key in seen or row.get("sha256") != expected["sha256"] or
                row.get("upstream_tail") != expected["upstream_tail"] or row.get("downstream_head") != expected["downstream_head"] or
                not isinstance(note, str) or not note.strip() or note.strip().casefold() in {"pass", "ok", "通过", "待审", "todo"}):
            raise ValueError(f"接缝 {key} 回执缺真实意见、已重复或与当前边界不符")
        seen.add(key)
        inserts.append((key, expected["sha256"], note.strip()))
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(ledger)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS seams (boundary TEXT PRIMARY KEY, sha256 TEXT NOT NULL, note TEXT NOT NULL)")
        db.executemany("INSERT OR REPLACE INTO seams VALUES (?, ?, ?)", inserts)
    return len(inserts)


def write_json(data: dict, target: Path | None, inputs: tuple[Path, ...]) -> None:
    content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if target is None:
        print(content, end="")
        return
    if any(target.resolve() == p.resolve() or (target.exists() and p.exists() and target.samefile(p)) for p in inputs):
        raise ValueError("报告路径与输入重合")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(json.dumps({"path": str(target), "episodes": len(data.get("episodes", data.get("episode_sha256", {}))),
                      "pending": len(data.get("pending", []))}, ensure_ascii=False))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    src = sub.add_parser("source")
    src.add_argument("source", type=Path)
    src.add_argument("--default-episode", type=int)
    src.add_argument("--output", type=Path)
    for name in ("seams", "approve"):
        p = sub.add_parser(name)
        p.add_argument("storyboard", type=Path)
        p.add_argument("--ledger", required=True, type=Path)
        p.add_argument("--batch-ends", help="已组装批稿实际结束的集号，以逗号分隔。省略时逐对检查本稿相邻集。")
        if name == "seams":
            p.add_argument("--output", type=Path)
            p.add_argument("--require-reviewed", action="store_true")
        else:
            p.add_argument("--reviews", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.mode == "source":
            write_json(source_index(args.source, args.default_episode), args.output, (args.source,))
        elif args.mode == "seams":
            data = seam_report(args.storyboard, args.ledger, args.batch_ends)
            write_json(data, args.output, (args.storyboard, args.ledger))
            if args.require_reviewed and data["pending"]:
                return 1
        else:
            rows = json.loads(args.reviews.read_text(encoding="utf-8-sig"))
            print(json.dumps({"accepted": approve(args.storyboard, args.ledger, args.batch_ends, rows)}))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error, BadZipFile) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
