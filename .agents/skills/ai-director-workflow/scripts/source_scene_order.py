"""Compare formal MD scene headings to the physical order in the locked source."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from dialogue_direction import FORMAL_CARD
from extract_docx_text_for_workflow import extract


SCHEMA = "humanoid-source-scenes/v1"
NUM = r"[0-9零〇一二两三四五六七八九十百千]+"
EP = re.compile(rf"^(?:#{{1,6}}\s*)?第\s*({NUM})\s*集(?:[\s《（(：:—\-].*)?$")
# A suffix may be an author's actual scene ID. It must never be invented for a cut.
ID = re.compile(r"(\d+)-(\d+)([A-Za-z]?)")
FULL = re.compile(r"(?:原?场次?\s*[:：]?\s*|场景\s*)?[【\[]?\s*(\d+)\s*[-－—–.]\s*(\d+)([A-Za-z]?)(.*)")
LOCAL = re.compile(rf"(?:场景|场次|场|SCENE)\s*({NUM})|第\s*({NUM})\s*场", re.I)
TIME = re.compile(r"\d+(?:\.\d+)?\s*(?:[-－—–~～至]|到)\s*\d+(?:\.\d+)?\s*(?:秒|s\b)", re.I)
DATE = re.compile(r"(?:19|20)\d\d[-/.]\d{1,2}[-/.]\d{1,2}(?=$|[\s日T])")
TAIL = re.compile(r"(?:$|[\s:：、，,|｜【】\[\]（(《/／]|[日夜晨昏内外]|闪回|回切|转场)")
JOINED_TITLE = re.compile(r"[\u3400-\u9fff][^。！？!?：:\"“”]{0,79}$")
QUOTE = re.compile(r"(?:^|[:：]\s*)[“「『\"]")
CLOSE = {"“": "”", "「": "」", "『": "』", '"': '"'}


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


def _scope(values):
    values = list(values)
    if not values or any(type(n) is not int or n < 1 for n in values) or len(values) != len(set(values)):
        raise ValueError("场序校验需要已确认且无重复的正整数集号")
    return set(values)


def _episodes(text, *, source=False, default=None, wanted=None):
    """Keep occurrences (including genuine repeated source headings) and line numbers."""
    episodes = []
    seen = set()
    legacy_card = None
    verbatim = False
    previous_fragment = 0
    closing = None
    quoted_header = None

    def enter(ep, line):
        if (ep < 1 or ep in seen) and (wanted is None or ep in wanted):
            raise ValueError(f"第{line}行集号无效或第{ep}集重复开头")
        seen.add(ep)
        episodes.append({"episode": ep, "line": line, "scenes": []})

    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("#").strip().strip("*").strip()
        if not line:
            continue
        # Dialogue may quote a scene header on a line of its own.
        ep_heading = EP.fullmatch(line)
        if closing and ep_heading:
            if quoted_header is not None:
                raise ValueError(f"未闭合引语中的第{quoted_header}行疑似场头，需核对原文")
            closing = None
        if closing:
            if closing in line:
                closing = None
                quoted_header = None
            elif (m := FULL.fullmatch(line)) and not TIME.match(line) and (wanted is None or int(m[1]) in wanted):
                quoted_header = n
            continue
        if match := QUOTE.search(line):
            end = CLOSE[line[match.end() - 1]]
            if end not in line[match.end():]:
                closing = end
        if not source and (m := FORMAL_CARD.fullmatch(line)):
            ep, ident = int(m[1]), m[2]
            fragment = int(m[4] or 0)
            for c in m[3] or "":
                fragment = fragment * 26 + ord(c) - ord("A") + 1
            if int(ident.split("-")[0]) != ep:
                raise ValueError(f"分镜第{n}行片段所属集与场号不符：{line}")
            if legacy_card is None and episodes and episodes[-1]["scenes"]:
                raise ValueError(f"分镜第{n}行普通场头与复合片段头混排，须核对场序")
            if not episodes or episodes[-1]["episode"] != ep:
                enter(ep, n)
            scenes = episodes[-1]["scenes"]
            if not scenes or scenes[-1]["id"] != ident or fragment <= previous_fragment:
                scenes.append({"id": ident, "line": n})
            legacy_card = ident + (m[3] or "")
            previous_fragment = fragment
            verbatim = False
            continue
        if legacy_card is not None:
            if line.startswith("【剧本核对区"):
                verbatim = True
            elif line.startswith("【Seedance直接执行区"):
                verbatim = False
            elif not verbatim and line != legacy_card and (ep_heading or
                    FULL.fullmatch(line) and not (TIME.match(line) or DATE.match(line))):
                raise ValueError(f"分镜第{n}行复合片段外出现独立场头，须核对场序：{line[:60]}")
            continue
        if ep_heading:
            enter(number(ep_heading[1]), n)
            continue
        if TIME.match(line) or DATE.match(line):
            continue
        if m := FULL.fullmatch(line):
            if not (TAIL.match(m[4]) or JOINED_TITLE.fullmatch(m[4])):
                # Numeric-looking prose is not silently treated as a new scene.
                if re.match(r"[-－—–.]\d", m[4]) and (wanted is None or int(m[1]) in wanted):
                    raise ValueError(f"第{n}行疑似多级场号，需核定原场头：{line[:60]}")
                continue
            ep = int(m[1])
            ident = f"{m[1]}-{m[2]}{m[3]}"
            if not episodes or episodes[-1]["episode"] != ep:
                enter(ep, n)
        elif (m := LOCAL.match(line)) and TAIL.match(line[m.end():]):
            if not episodes:
                if default is None:
                    raise ValueError(f"第{n}行局部场号没有所属集，核对正本或指定单集范围")
                enter(default, 1)
            ep = episodes[-1]["episode"]
            ident = f"{ep}-{number(m[1] or m[2])}"
        else:
            continue
        episodes[-1]["scenes"].append({"id": ident, "line": n})
    if quoted_header is not None:
        raise ValueError(f"未闭合引语中的第{quoted_header}行疑似场头，需核对原文")
    if not episodes:
        if default is None or default < 1 or not text.strip():
            raise ValueError("没有可识别的集场头，裸稿须指定唯一已核准集号 --default-episode N")
        enter(default, 1)
    return episodes


def source_heading_rows(text, default_episode=None, *, wanted=None):
    """One source grammar for the writer's scene index and the delivery witness."""
    return _episodes(text, source=True, default=default_episode, wanted=wanted)


def build_source_scene_order(source: Path, source_hash: str, scope=None, *, legacy_docx=False) -> dict:
    wanted = _scope(scope) if scope is not None else None
    source = Path(source)
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != source_hash:
        raise ValueError("场序证据与已锁定正本 SHA-256 不符")
    try:
        if source.suffix.lower() == ".docx":
            text = extract(BytesIO(raw), legacy_docx=legacy_docx)
        elif source.suffix.lower() in {".txt", ".md"}:
            text = raw.decode("utf-8-sig")
        else:
            raise ValueError("场序核对支持 DOCX、UTF-8 TXT/MD，其他格式请使用已核准的提取文本")
    except (UnicodeError, BadZipFile, KeyError, ParseError) as exc:
        raise ValueError(f"无法读取锁定正本的场序：{exc}") from exc
    episodes = source_heading_rows(text, next(iter(wanted)) if wanted and len(wanted) == 1 else None,
                                   wanted=wanted)
    selected = [r for r in episodes if wanted is None or r["episode"] in wanted]
    missing = (wanted or set()) - {r["episode"] for r in selected}
    if missing:
        raise ValueError(f"原稿缺少已选集号 {sorted(missing)}")
    return {"schema": SCHEMA, "source_sha256": source_hash, "episodes": selected}


def storyboard_scene_order(storyboard: str) -> list:
    return [(r["episode"], [s["id"] for s in r["scenes"]]) for r in _episodes(storyboard)]


def _witness_rows(witness, source_hash, wanted):
    if (not isinstance(witness, dict) or witness.get("schema") != SCHEMA
            or not isinstance(source_hash, str) or not re.fullmatch("[0-9a-f]{64}", source_hash)
            or witness.get("source_sha256") != source_hash or not isinstance(witness.get("episodes"), list)):
        raise ValueError("场序证据格式或锁定正本 SHA-256 不符")
    selected, seen = [], set()
    previous = 0
    for row in witness["episodes"]:
        if not isinstance(row, dict):
            raise ValueError("原场序证据缺少集记录")
        ep, line, scenes = (row.get(k) for k in ("episode", "line", "scenes"))
        if (type(ep) is not int or ep < 1 or ep in seen or type(line) is not int
                or line <= previous or not isinstance(scenes, list)):
            raise ValueError("原场序证据集号或源行顺序无效")
        seen.add(ep)
        previous = line - 1
        for scene in scenes:
            if not isinstance(scene, dict):
                raise ValueError("原场序证据缺少场头记录")
            ident, n = scene.get("id"), scene.get("line")
            if (not isinstance(ident, str) or not (m := ID.fullmatch(ident)) or int(m[1]) != ep
                    or type(n) is not int or n <= previous):
                raise ValueError(f"第{ep}集原场序证据场号或源行顺序无效")
            previous = n
        previous = max(previous, line)
        if ep in wanted:
            selected.append(row)
    if wanted - seen:
        raise ValueError(f"场序证据缺少已选集号 {sorted(wanted - seen)}")
    return selected


def _where(scenes):
    return " → ".join(f"{s['id']}(行{s['line']})" for s in scenes) or "无"


def check_source_scene_order(witness: dict, storyboard: str, source_hash: str, scope) -> list[str]:
    try:
        wanted = _scope(scope)
        expected = _witness_rows(witness, source_hash, wanted)
        actual = [r for r in _episodes(storyboard, wanted=wanted) if r["episode"] in wanted]
    except ValueError as exc:
        return [str(exc)]
    errors = []
    by_episode = {r["episode"]: r["scenes"] for r in actual}
    if list(by_episode) != [r["episode"] for r in expected]:
        errors.append(f"分镜集顺序与已选原稿不同：原稿 {[r['episode'] for r in expected]}，分镜 {list(by_episode)}")
    for row in expected:
        ep, scenes = row["episode"], row["scenes"]
        if ep not in by_episode:
            continue
        current = by_episode[ep]
        found = [s["id"] for s in current]
        if not scenes:
            # Without source numbers only the director's local numbering can be checked.
            keys = [(int(m[2]), m[3]) for k in found if (m := ID.fullmatch(k))]
            if not keys or any(a >= b for a, b in zip(keys, keys[1:])):
                errors.append(f"第{ep}集正本未标场号，导演执行场号缺失、重复或倒序：{_where(current)}")
            continue
        required = [s["id"] for s in scenes]
        if required != found:
            rc, fc = Counter(required), Counter(found)
            issues = []
            for ident in dict.fromkeys(found):
                if ident not in rc:
                    issues.append(f"新增 {ident}")
                elif fc[ident] > rc[ident]:
                    issues.append(f"重复 {ident}")
            for ident in dict.fromkeys(required):
                if rc[ident] > fc[ident]:
                    issues.append(f"缺少 {ident}")
            errors.append(f"第{ep}集场头{'、'.join(issues) or '错序'}：原稿 {_where(scenes)}，分镜 {_where(current)}")
    return errors


def check_against_source(source: Path, storyboard: str, scope=None) -> list[str]:
    """Standalone Stage 18 requires the complete selected range, with no extra episodes."""
    try:
        source = Path(source)
        digest = sha256(source.read_bytes()).hexdigest()
        witness = build_source_scene_order(source, digest, scope)
        wanted = {r["episode"] for r in witness["episodes"]}
        extra = {ep for ep, _ in storyboard_scene_order(storyboard)} - wanted
        errors = check_source_scene_order(witness, storyboard, digest, wanted)
        if extra:
            errors.append(f"分镜含正本核准范围以外的集号 {sorted(extra)}")
        return errors
    except (OSError, ValueError) as exc:
        return [str(exc)]
