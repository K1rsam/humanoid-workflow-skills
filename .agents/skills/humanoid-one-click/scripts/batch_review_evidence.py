"""Trace each V12 episode (or legacy batch) to the source and the actual execution text."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import re
import unicodedata

from apply_layout_bindings_v2_26 import source_fragments
from direction_review import evidence_text
from extract_docx_text_for_workflow import extract
from humanoid_prompt_quality import SHOT_LINE, TIMED_SHOT_PAIR
from source_scene_order import EP, ID, source_heading_rows
from text_batch_evidence import META, TIME_SPACE, episode_review_hashes
from episode_read import first_read_note, cards_by_episode
from episode_dispatch import validate_lanes, validate_issues


# A model family or version alone cannot distinguish two assignments. IDs such
# as "gemini/job-31" are fine; the supervisor can trace them in the work log.
MODEL_ONLY = re.compile(
    r"(?:gpt|chatgpt|codex|claude|gemini|astra|fable|carbon|opus|sonnet|haiku|o[134])"
    r"(?:[\s._:/-]*(?:[0-9]|gpt|codex|astra|fable|carbon|sol|terra|luna|opus|sonnet|haiku|"
    r"pro|flash|lite|mini|nano|code|cli|low|medium|high|xhigh|max|ultra|preview|o))*"
)
EMPTY_JUDGMENT = re.compile(
    r"(?:pass|ok|审核|核对|检查|校验|已|均|全部|通过|原文|分镜|与|和|一致|无误|合格|"
    r"无问题|没问题|没有问题|同意|保留|很好|挺好|非常好|很清楚|看得很清楚|看得清楚)+"
)


class AwaitingIndependentReview(ValueError):
    """The working draft is available, but this reviewer cannot adopt it."""


def original_quotes(path, expected_sha, scope, wanted_lines, *, occurrences=False):
    """Read the same physical lines and scene headers as the director, including unnumbered material."""
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected_sha:
        raise ValueError("独审摘句对应的原剧本已变化")
    text = extract(BytesIO(raw)) if path.suffix.lower() == ".docx" else raw.decode("utf-8-sig")
    lines = text.splitlines()
    default = next(iter(scope)) if len(scope) == 1 else None
    episodes = source_heading_rows(text, default, wanted=scope)
    located = {}
    for i, row in enumerate(episodes):
        ep = row["episode"]
        if ep not in scope:
            continue
        begin = row["line"]
        end = episodes[i + 1]["line"] if i + 1 < len(episodes) else len(lines) + 1
        headings = {s["line"]: s["id"] for s in row["scenes"]}
        # As in the director's source index, text before the first numbered
        # heading belongs to that first source scene. A bare episode has none.
        scene = next(iter(headings.values()), None)
        seen = Counter()
        for n in range(begin, end):
            if n in headings:
                scene = headings[n]
                seen[scene] += 1
                continue
            if n not in wanted_lines:
                continue
            line = lines[n - 1].strip()
            label = line.strip("#* ").strip()
            if (not label or line.startswith("#") or re.match(r"^(?:剧名|片名|集名|标题)[：:]", label)
                    or label == "【标准化剧本】" or EP.fullmatch(label) or META.match(label) or TIME_SPACE.fullmatch(label)):
                continue
            located[n] = (ep, scene, line, seen[scene] or 1) if occurrences else (ep, scene, line)
    return located


def rendered_shots(storyboard, *, occurrences=False):
    """Keep the physical order, times and exact shot text; ignore mutable binding/format lines."""
    from shot_authoring import find_placeholder

    lines, fragments = source_fragments(storyboard)
    shots = {}
    for frag in fragments:
        episode, scene, segment = frag["key"]
        block = "".join(lines[frag["begin"]:frag["end"]])
        pairs = list(TIMED_SHOT_PAIR.finditer(block))
        if not pairs or len(pairs) != len(SHOT_LINE.findall(block)):
            raise ValueError(f"{scene} 片段{segment}的独审镜文缺少逐镜时窗")
        for m in pairs:
            number = int(m[3])
            key = (episode, scene, segment, number)
            if occurrences:
                key += (frag["occurrence"],)
            if key in shots:
                raise ValueError(f"独审镜号重复 {key}")
            if cue := find_placeholder(m[4]):
                raise ValueError(f"{scene} 片段{segment} 镜头{number} 含待写内容「{cue}」，交原作者按该镜改写")
            shots[key] = m[1], m[2], m[4]
    return shots


def text_field(record, key):
    v = record.get(key)
    if not isinstance(v, str) or not v.strip() or len(v.splitlines()) != 1:
        raise ValueError(f"独审缺少有效的 {key}")
    return v.strip()


def role_ids(row):
    people = row.get("participants")
    if not isinstance(people, dict):
        raise ValueError("独审缺 participants，登记本批实际主创、整编和独审的执行主体")
    roles = {k: text_field(people, k) for k in ("author", "finisher", "reviewer")}
    for name in roles.values():
        actor = identity(name)
        if actor in ("author", "finisher", "reviewer", "director", "agent", "主创", "整编", "独审", "导演") or MODEL_ONLY.fullmatch(actor):
            raise ValueError(f"独审岗位「{name}」须登记实际执行主体标识")
    return roles


def identity(value):
    return unicodedata.normalize("NFKC", value).casefold()


def _per_episode(records, signed, participants, storyboard, queue):
    hashes = episode_review_hashes(storyboard, queue)
    lanes, rows, targets, roles = [], [], [], []
    seen_notes = set()
    for record, batch, people in zip(records, signed, participants, strict=True):
        if identity(people["finisher"]) != identity(people["author"]):
            raise ValueError("V12 整编和返修须由原作者负责")
        batch["participants"] = people
        reviews = record.get("episode_reviews")
        if not isinstance(reviews, list) or not all(isinstance(r, dict) for r in reviews):
            raise ValueError("缺少逐集单读与独审 episode_reviews")
        if [r.get("episode") for r in reviews] != batch["episodes"]:
            raise ValueError("逐集独审未按本批集序逐集覆盖")
        batch["episode_reviews"] = []
        for row in reviews:
            ep = row["episode"]
            if type(ep) is not int or ep not in hashes or row.get("body_sha256") != hashes[ep]:
                raise ValueError(f"第{ep}集正文或引用设计变化，重读该集并检查接缝")
            first = first_read_note(row)
            key = re.sub(r"[\W_]", "", identity(first))
            if key in seen_notes:
                raise ValueError(f"第{ep}集 first_read 与其他集重复，核对各集独立观察")
            seen_notes.add(key)
            issues = validate_issues(row.get("issues"), closed=True)
            target = dict(episode=ep, body_sha256=hashes[ep], first_read=first,
                          issues=[{k:i[k] for k in ("id", "finding", "fix", "resolution")} for i in issues])
            batch["episode_reviews"].append(target)
            lanes.append((ep, people["author"]))
            rows.append(row)
            targets.append(target)
            roles.append(people)
    validate_lanes(lanes)
    return rows, targets, roles


def attach_cut_evidence(records, signed, storyboard, source_sha, *, original, issuing, v12=False, queue=None):
    """During issue verify the source quote, then retain only its short witness in the signed record."""
    participants = [role_ids(row) for row in records]
    writers = {identity(people["author"]) for people in participants}
    for people in participants:
        reviewer = identity(people["reviewer"])
        if reviewer in writers or reviewer == identity(people["finisher"]):
            raise AwaitingIndependentReview("同一执行主体写过本轮主创或整编了本批，当前自检稿只可保留为候选，须由独立人员审阅")

    shots = rendered_shots(storyboard, occurrences=v12)
    scope = {ep for row in signed for ep in row["episodes"]}
    if v12:
        records, signed, participants = _per_episode(records, signed, participants, storyboard, queue)
    notes = [row.get("cut_evidence") for row in records]
    if any(not isinstance(note, dict) for note in notes):
        raise ValueError("独审缺 cut_evidence，请摘本批具体原文与实际镜文，并说明观众在该拍看见或听懂什么")
    for note in notes:
        if any(type(note.get(k)) is not int or note[k] < 1 for k in ("segment", "shot", "source_line")):
            raise ValueError("独审的片、镜与正本行号须是正整数")
    lines = original_quotes(original, source_sha, scope, {n["source_line"] for n in notes},
                            occurrences=v12) if original else None
    if issuing and lines is None:
        raise ValueError("签发文字包须用原剧本实核独审摘句")

    for target, people, note in zip(signed, participants, notes):
        scene = text_field(note, "scene")
        m = ID.fullmatch(scene)
        if not m or int(m[1]) not in ([target["episode"]] if v12 else target["episodes"]):
            raise ValueError(f"独审镜头 {scene} 超出本批签收集数")
        ep = int(m[1])
        segment, shot, n = (note[k] for k in ("segment", "shot", "source_line"))
        src = text_field(note, "source_quote")
        quote = text_field(note, "shot_quote")
        judgment = text_field(note, "judgment")
        if not any(c.isalnum() for c in src) or not any(c.isalnum() for c in evidence_text(quote)):
            raise ValueError("独审摘句须含原文和镜文的实际动作、台词或声音")
        address = (ep, scene, segment, shot)
        if v12:
            occurrence = note.get("occurrence", 1)
            if type(occurrence) is not int or occurrence < 1:
                raise ValueError("独审 occurrence 必须为正整数")
            address += (occurrence,)
        body = shots.get(address)
        if body is None or evidence_text(quote) not in evidence_text(body[2]):
            raise ValueError(f"独审镜文摘句不在 {scene} 片段{segment} 镜头{shot} 正文")
        if lines is not None:
            position = lines.get(n)
            if not position or position[0] != ep or position[1] not in (None, scene) or src not in position[2]:
                raise ValueError(f"独审原文摘句无法定位到 {scene} 正本第{n}行的剧情或对白")
            if v12 and position[1] and position[3] != occurrence:
                raise ValueError(f"第{n}行与 {scene} 第{occurrence}次出现的位置不符")
        summary = re.sub(r"[\W_]", "", judgment).casefold()
        if not summary or judgment in (src, quote) or EMPTY_JUDGMENT.fullmatch(summary):
            raise ValueError("独审 judgment 需说明摘录里哪一拍让观众辨认了什么")
        # The manifest receipt binds this small extract. With the original
        # available we can independently re-read it; offline we can replay the shot.
        anchor = [source_sha, scene, n, src]
        if v12:
            anchor.extend([occurrence, segment, shot, quote, judgment, people, target])
        proof = sha256(json.dumps(anchor, ensure_ascii=False, sort_keys=v12, separators=(",", ":")).encode()).hexdigest()
        if not issuing and note.get("source_anchor_sha256") != proof:
            raise ValueError("独审原文摘句和签发时的场号、原行或剧本指纹不符")
        if not v12:
            target["participants"] = people
        target["cut_evidence"] = dict(scene=scene, segment=segment, shot=shot, source_line=n, source_quote=src,
                                      shot_quote=quote, judgment=judgment, source_anchor_sha256=proof)
        if v12:
            target["cut_evidence"]["occurrence"] = occurrence


def check_rendered_episodes(source, markdown, native_md, *, frozen_plan=None, source_bytes=None):
    """Allow only the signed layout substitution, catalog display and fixed opening projection."""
    expected = source
    if frozen_plan is not None and frozen_plan.is_file():
        from apply_layout_bindings_v2_26 import render
        plan = json.loads(frozen_plan.read_text(encoding="utf-8-sig"))
        raw = source_bytes if source_bytes is not None else source.encode("utf-8")
        if raw.decode("utf-8-sig") != source:
            raise ValueError("站位投影与冻结正文来源不符")
        expected, _ = render(raw, plan, frozen_plan.parent, "pending", allow_repeated_scenes=True)
    if cards_by_episode(expected, project=False) != cards_by_episode(native_md, project=False):
        raise ValueError("站位引用、图名或片段与冻结的按需站位计划不符")
    if cards_by_episode(expected) != cards_by_episode(markdown, project=False):
        raise ValueError("最终渲染改变了独审签收的声画前缀、站位、执行正文、镜序或时窗")
