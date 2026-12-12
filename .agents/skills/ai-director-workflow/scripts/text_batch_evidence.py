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
from episode_read import episode_read_view, episode_review_hashes, open_context
from humanoid_prompt_quality import SHOT_LINE, TIMED_SHOT_PAIR, episode_scope
from source_scene_order import EP, NUM, number, source_heading_rows


NUMBERED = re.compile(
    r"^(?:#{1,6}\s*)?(\d+)\s*[-－—.]\s*(\d+[A-Za-z]?)(?!\s*[-－—/.]\d)(?!\s*(?:秒|s\b))"
    r"(?=$|[\s:：、，,｜|【】\[\]（(《/／]|[日夜晨昏内外]|闪回|回切|转场).*$",
    re.I,
)
LOCAL_SCENE = re.compile(rf"^(?:#{{1,6}}\s*)?(?:场景|场次|SCENE)\s*({NUM})(?:[\s:：、，,｜|].*)?$", re.I)
META = re.compile(r"^(?:(?:场景|地点|时间|人物|在场人物|出场人物|角色|出场角色|场地|时空|场次信息)\s*[:：]|(?:在场|本场发声)[　 \t:：])")
TIME_SPACE = re.compile(r"^(?:日|夜|晨|昏|白天|清晨|黄昏|傍晚|凌晨|当晚)\s*[/／·、 \t]\s*(?:内|外|内外)(?:景)?$")
CARD = re.compile(r"(?m)^片段\s*(\d+)[ \t]*$")
END_ANCHOR = re.compile(r"(?m)^\[末态锚点\][ \t　]*(.+)$")
CURRENT_SCHEMA = 1


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_source(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    if path.suffix.lower() == ".docx":
        body = extract(io.BytesIO(raw))
    elif path.suffix.lower() in (".md", ".txt"):
        body = raw.decode("utf-8-sig")
    else:
        raise ValueError("正本支持 DOCX、UTF-8 TXT/MD；其他格式使用已核准的提取文本")
    if not body.strip():
        raise ValueError("正本正文为空")
    return body, digest(raw)


def source_index(path: Path, default_episode: int | None) -> dict:
    body, source_sha = read_source(path)
    lines = body.splitlines()
    episodes = source_heading_rows(body, default_episode)
    result = []
    for i, episode in enumerate(episodes):
        ident, start = episode["episode"], episode["line"]
        if i and ident <= episodes[i - 1]["episode"]:
            raise ValueError(f"第{start}行集号倒序或重复，核对正本")
        explicit = bool(EP.fullmatch(lines[start - 1].strip().lstrip("#").strip().strip("*").strip()))
        end = episodes[i + 1]["line"] - 1 if i + 1 < len(episodes) else len(lines)
        body_start = start + int(explicit)
        ids_by_line = {s["line"]: s["id"] for s in episode["scenes"]}
        marks = list(ids_by_line) or [None]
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
                           "heading_line": head_line, "heading": lines[head_line-1] if head_line else None,
                           "source_scene_id": ids_by_line.get(head_line), "metadata": meta,
                           "first_content_line": first_content, "first_content": lines[first_content - 1] if first_content else None})
        result.append({"episode": ident, "line": start, "explicit": explicit, "scenes": scenes})
    return {"schema": CURRENT_SCHEMA, "source_sha256": source_sha, "line_count": len(lines),
            "before_first_episode_lines": episodes[0]["line"] - 1, "episodes": result}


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


def batch_material(source: Path, scope: range, assets: Path | None, previous_md: Path | None,
                   expected_sha: str | None = None) -> dict:
    """Hand the three roles the actual excerpt and exact usable keys, once per batch."""
    body, sha = read_source(source)
    if expected_sha is not None and sha != expected_sha:
        raise ValueError("本批正本与已锁指纹不一致")
    rows = source_heading_rows(body, scope.start if len(scope) == 1 else None, wanted=set(scope))
    lines = body.splitlines()
    excerpts = []
    preceding = None
    for index, row in enumerate(rows):
        ep = row["episode"]
        if ep not in scope:
            continue
        if not excerpts and index:
            preceding = rows[index - 1]["episode"]
        start = row["line"]
        end = rows[index + 1]["line"] - 1 if index + 1 < len(rows) else len(lines)
        excerpts.append({"episode": ep, "start_line": start, "end_line": end,
                         "source_text": "\n".join(lines[start-1:end])})
    if [item["episode"] for item in excerpts] != list(scope):
        raise ValueError("正本实际集序与本批范围不符")
    result = {"source_sha256": sha, "episodes": excerpts}
    if assets is not None:
        raw = assets.read_bytes()
        batch = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(batch, list):
            raise ValueError("--assets 需要导演的 base_image_prompt_batch.json")
        keys = []
        for row in batch:
            ref, episodes = row["reference"], row["episodes"]
            if not isinstance(episodes, list) or any(type(n) is not int for n in episodes):
                raise ValueError(f"{ref} 的直接使用集数无效")
            used = [n for n in scope if n in episodes]
            if used:
                keys.append({"reference": ref, "episodes": used})
        result.update(asset_batch_sha256=digest(raw), assets=keys)
    if previous_md is not None:
        if preceding is None:
            raise ValueError("本批在正本中没有上一集，不能接入上批末镜")
        raw = previous_md.read_bytes()
        text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        matches = list(re.finditer(r"(?m)^第[ \t]*(\d+)[ \t]*集[ \t]*$", text))
        hits = [i for i, m in enumerate(matches) if int(m[1]) == preceding]
        if len(hits) != 1:
            raise ValueError(f"提供的稿件中无法唯一找到相邻的第{preceding}集")
        i = hits[0]
        part = text[matches[i].start():matches[i+1].start() if i+1 < len(matches) else len(text)]
        result["previous"] = {"episode": preceding, "md_sha256": digest(raw),
                              "last_shot": assemble_boundary(preceding, part, last=True)}
    return result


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


def read_pass(args):
    board = args.storyboard.read_text(encoding="utf-8-sig")
    queue = json.loads(args.assets.read_text(encoding="utf-8-sig"))
    inputs = [args.storyboard, args.assets]
    if args.registry or args.cast_coverage:
        # When the raw project queue omits inherited state, sign exactly the same
        # projection as the companion text handoff. A standalone editor can also
        # supply the already merged portable queue and omit these two switches.
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "humanoid-one-click/scripts"))
        from text_handoff import queue_rows, episode_parts, collect_usage
        def load(path):
            if not path:
                return None
            inputs.append(path)
            return json.loads(path.read_text(encoding="utf-8-sig"))
        queue = queue_rows(queue, load(args.registry), collect_usage(episode_parts(board)), cast=load(args.cast_coverage))
    view = episode_read_view(board, queue, args.episodes)
    if args.mode == "context":
        first = json.loads(args.first_read.read_text(encoding="utf-8-sig"))
        data = open_context(first, view)
        inputs.extend(p for p in (args.source, args.first_read, args.previous_md) if p)
        data.update(batch_material(args.source, args.episodes, None, args.previous_md, args.expect_source_sha256))
        refs = {ref for row in view["episodes"] for card in row["segments"] for ref in card["references"]}
        data["direct_assets"] = [row for row in queue if row["reference"] in refs]
        view = data
    write_json(view, args.output, tuple(inputs))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    src = sub.add_parser("source")
    src.add_argument("source", type=Path)
    src.add_argument("--default-episode", type=int)
    src.add_argument("--output", type=Path)
    brief = sub.add_parser("brief", help="提取本批完整原文、当集用图与可选的相邻末镜")
    brief.add_argument("source", type=Path)
    brief.add_argument("--episodes", required=True, type=episode_scope)
    brief.add_argument("--assets", type=Path, help="已登记的 base_image_prompt_batch.json")
    brief.add_argument("--previous-md", type=Path, help="已选用的相邻上批分镜")
    brief.add_argument("--expect-source-sha256", help="与开工正本指纹比对")
    brief.add_argument("--output", type=Path)
    for name, help_text in (("first-read", "逐集仅取可见的执行正文、时窗及用图键"),
                            ("context", "验证单读版次后展开原文、相邻末镜与定位提示")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("storyboard", type=Path)
        p.add_argument("--episodes", required=True, type=episode_scope)
        p.add_argument("--assets", required=True, type=Path)
        p.add_argument("--registry", type=Path)
        p.add_argument("--cast-coverage", type=Path)
        p.add_argument("--output", type=Path)
        if name == "context":
            p.add_argument("--first-read", required=True, type=Path)
            p.add_argument("--source", required=True, type=Path)
            p.add_argument("--previous-md", type=Path)
            p.add_argument("--expect-source-sha256")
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
        elif args.mode == "brief":
            data = batch_material(args.source, args.episodes, args.assets, args.previous_md, args.expect_source_sha256)
            inputs = tuple(p for p in (args.source, args.assets, args.previous_md) if p is not None)
            write_json(data, args.output, inputs)
        elif args.mode in ("first-read", "context"):
            read_pass(args)
        elif args.mode == "seams":
            data = seam_report(args.storyboard, args.ledger, args.batch_ends)
            write_json(data, args.output, (args.storyboard, args.ledger))
            if args.require_reviewed and data["pending"]:
                return 1
        else:
            rows = json.loads(args.reviews.read_text(encoding="utf-8-sig"))
            print(json.dumps({"accepted": approve(args.storyboard, args.ledger, args.batch_ends, rows)}))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError, sqlite3.Error, BadZipFile) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
