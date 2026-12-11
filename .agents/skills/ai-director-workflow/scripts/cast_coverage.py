"""Cross-check source-grounded cast, the rendered shot, and the portable image queue."""
from __future__ import annotations

import argparse
from collections import defaultdict
from graphlib import TopologicalSorter
import hashlib
import io
import json
from pathlib import Path
import re

from apply_layout_bindings_v2_26 import source_fragments
from extract_docx_text_for_workflow import extract
from humanoid_prompt_quality import SHOT_LINE, without_literal_text
from text_batch_evidence import EP, LOCAL_SCENE, NUMBERED, number


SCHEMA = "humanoid-cast/v1"
REF = re.compile(r"[^@＠\[\]：:\r\n]+CH")
TAG = re.compile(r"(?<![@＠])@\[([^@＠\[\]\r\n]+CH)\]")
ANY_TAG = re.compile(r"[@＠]*\[[^\[\]\r\n]+\]")
HEADER = re.compile(r"([^@＠\[\]。\s]+?)是@\[([^@＠\[\]\r\n]+CH)\]([^\r\n]*)")
ROSTER = re.compile(r"^(?:在场人物|出场人物|在场角色|出场角色|人物|角色|在场)\s*[：:]\s*(.+)$")
SPEAKER = re.compile(r"^(?P<name>[\u3400-\u9fffA-Za-z·]{1,12})(?:\s*[（(][^()（）]{1,40}[）)])?\s*[：:]")
NOT_SPEAKERS = set("旁白 画外音 心声 音效 音乐 声音 广播 系统提示 字幕 旁注 注 备注 说明 标题 场景 地点 时间 时空 道具 场次 内景 外景 画面 镜头 转场 特写 系统音 原文 人物关系 本场发声 灯光 环境 镜号 景别 运镜 切至 闪回 闪出 蒙太奇".split())
PRONOUNS = set("他 她 它 他们 她们 它们 我 你 你们 我们 自己 对方 后者 前者 其".split())
EXEMPT = {"voice", "mention", "background"}
KINDS = EXEMPT | {"visible"}
ACT = r"(?:气喘吁吁|伸手|抬手|抬头|转身|推门|进门|递出|递过|接过|走进|跑进|停在|拦住|拉住|攥住|点头|摇头|开口|抢过|接住|站起|跪下|把|将)"
ACTING_ROLE = re.compile(r"(收发员|办事员|售货员|售票员|服务员|营业员|保安|门卫|司机|护士|医生|邮递员|店员|警员|警察|伙计|掌柜|跟班|保镖|乘务员|记者|路人[甲乙丙丁])(?=" + ACT + ")")
NAMED_RELATIVE = re.compile(r"(?:家的小儿子|家的大女儿|家的大儿子|家的小女儿|名叫|名为)([\u3400-\u9fff·]{2,5}?)(?=" + ACT + ")")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strings(values, label, *, empty=False):
    require(isinstance(values, list) and (empty or values) and
            all(isinstance(v, str) and v.strip() == v and v for v in values) and
            len(values) == len(set(values)), f"{label} 应为去重字符串列表")
    return values


def rows(value, label):
    require(isinstance(value, list) and all(isinstance(r, dict) for r in value), f"{label} 应为记录列表")
    return value


def indices(values, label):
    require(isinstance(values, list) and values and all(type(i) is int and i > 0 for i in values)
            and len(set(values)) == len(values), f"{label} 应为去重的正整数列表")
    return values


def source_locations(lines, scope):
    """Track source lines without requiring material outside the storyboard's episode range."""
    default = next(iter(scope)) if len(scope) == 1 else None
    numbered = any(EP.fullmatch(s.strip()) or NUMBERED.fullmatch(s.strip()) for s in lines)
    ep, scene = (None if numbered else default), None
    require(numbered or default, "无集号正本须先按已核准分集提取")
    locations = {}
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if m := EP.fullmatch(s):
            ep, scene = number(m[1]), None
        elif m := NUMBERED.fullmatch(s):
            ep, scene = int(m[1]), (int(m[2]) if m[2].isdigit() else m[2])
        elif m := LOCAL_SCENE.fullmatch(s):
            scene = number(m[1])
        if ep in scope:
            locations[n] = (ep, scene)
    require(scope <= {ep for ep, _ in locations.values()}, "原稿缺少分镜所选集号")
    return locations


def source_checks(path, sha, sources, people, scope, nonperson_labels, *, legacy_docx=False):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == sha, "角色台账对应的正本已改变")
    if path.suffix.lower() == ".docx":
        text = extract(io.BytesIO(raw), legacy_docx=legacy_docx)
    else:
        require(path.suffix.lower() in {".md", ".txt"}, "用锁定的 DOCX 或 UTF-8 MD/TXT 核对出镜原行")
        text = raw.decode("utf-8-sig")
    lines = text.splitlines()
    where = source_locations(lines, scope)
    represented, on_camera = defaultdict(set), defaultdict(set)
    for (ident, n), row in sources.items():
        require(n in where and row["quote"] in lines[n-1], f"{ident} 源行 {n} 摘录与正本/范围不符")
        if not any(a in row["quote"] for a in people[ident]["aliases"]):
            earlier = row.get("antecedent")
            require(type(earlier) is int and earlier in where and earlier <= n and where[earlier] == where[n]
                    and any(a in lines[earlier-1] for a in people[ident]["aliases"]),
                    f"{ident} 原文行{n}没有本人的称谓，须追到同场先行词行号")
        represented[where[n]].update(people[ident]["aliases"])
        if row["kind"] == "visible":
            on_camera[where[n]].update(people[ident]["aliases"])
    labels = {}
    for row in rows(nonperson_labels, "nonperson_labels"):
        n, label, reason = (row.get(k) for k in ("line", "label", "reason"))
        require(type(n) is int and n in where and isinstance(label, str) and label and isinstance(reason, str) and reason.strip()
                and n not in labels, f"无效非人物格式标签 行{n}")
        labels[n] = label
    skipped = set()
    for n, loc in where.items():
        s = lines[n-1].strip().lstrip("▲△").strip()
        names = []
        if roster := ROSTER.fullmatch(s):
            # Qualifiers can contain their own separators, e.g. 姑娘（画外，电话声）.
            cleaned = re.sub(r"[（(][^（）()]*[）)]", "", roster[1])
            names = [p.strip() for p in re.split(r"[、,，；;|｜\s]+", cleaned)]
            names = [p for p in names if re.fullmatch(r"[\w·]{1,16}", p) and p not in {"无", "无人", "无人物", "无角色", "无出场人物", "等"}]
        elif match := SPEAKER.match(s):
            name = match["name"]
            # Treat explicit dialogue as a person even when the image queue and MD both omitted them.
            if labels.get(n) == name:
                skipped.add(n)
            elif name not in NOT_SPEAKERS and s[match.end():].strip():
                names = [name]
        else:
            visual = without_literal_text(s)
            names = [m[1] for rule in (ACTING_ROLE, NAMED_RELATIVE) for m in rule.finditer(visual)]
            for name in names:
                require(any(a == name or a.endswith(name) and ACTING_ROLE.match(name+"把") for a in on_camera[loc]),
                        f"原稿第{n}行的动作人物「{name}」缺本场可见身份依据")
        for name in names:
            require(name in represented[loc] or any(a.endswith(name) for a in represented[loc]) and bool(ACTING_ROLE.match(name+"把")),
                    f"原稿第{n}行的「{name}」缺本场身份/画外/群体判定")
    require(skipped == labels.keys(), "非人物格式标签行号或原名不符")
    return where


def identity_table(records, queue):
    available = {r.get("reference") for r in rows(queue, "生图队列")}
    people, owners = {}, defaultdict(list)
    for row in rows(records, "identities"):
        ident = row.get("id")
        require(isinstance(ident, str) and ident.strip() and ident not in people, f"角色 ID 缺失/重复 {ident}")
        aliases = strings(row.get("aliases"), f"{ident} aliases")
        require(all(a not in PRONOUNS and not re.search(r"[@＠\[\]\r\n]", a) for a in aliases), f"{ident} 用稳定称谓登记别名")
        refs = strings(row.get("refs"), f"{ident} refs", empty=True)
        for ref in refs:
            require(REF.fullmatch(ref) and not ref.startswith(("角色-", "场景-", "道具-")) and ref in available,
                    f"{ident} 缺 CH 生图任务或键名不符 {ref}")
            owners[ref].append(ident)
        require(type(row.get("group", False)) is bool and not (row.get("group") and row.get("member")),
                f"{ident} 区分整体群体和合板成员")
        if "member" in row:
            require(isinstance(row["member"], str) and re.fullmatch(r"左起第[1-9一二三四五六七八九]人", row["member"]), f"{ident} 合板缺固定席位")
        people[ident] = row
    by_alias = defaultdict(set)
    for ident, row in people.items():
        for alias in row["aliases"]:
            by_alias[alias].add(ident)
    for name, ids in by_alias.items():
        if len(ids) > 1:
            notes = [people[i].get("distinguish") for i in ids]
            require(all(isinstance(n, str) and n.strip() for n in notes) and len(set(notes)) == len(ids),
                    f"同称谓「{name}」被拆给多个身份，核对同人跨片复用；确为不同人时逐人写原文消歧依据 distinguish")
    for ref, ids in owners.items():
        if len(ids) > 1:
            seats = {people[i].get("member") for i in ids}
            require(None not in seats and len(seats) == len(ids), f"{ref} 多人共用一张图，须有不同的固定成员席位")
    return people


def source_table(records, people):
    out = {}
    for row in rows(records, "sources"):
        ident, n, kind, quote = (row.get(k) for k in ("id", "line", "kind", "quote"))
        require(isinstance(ident, str) and ident in people and type(n) is int and n > 0 and isinstance(kind, str) and kind in KINDS
                and isinstance(quote, str) and quote.strip(), f"无效原文证据 {ident} 行{n}")
        require((ident, n) not in out, f"原文人物行重复 {ident} 行{n}")
        require(kind == "visible" or isinstance(row.get("reason"), str) and row["reason"].strip(),
                f"{ident} 行{n} 缺 {kind} 判定依据")
        if kind == "visible":
            require(people[ident]["refs"], f"{ident} 行{n} 可见人物未设计正式 CH")
        out[ident, n] = row
    require({i for i, _ in out} == set(people), "存在缺原文依据的角色身份")
    return out


def storyboard_cards(text):
    lines, fragments = source_fragments(text)
    cards = {}
    catalogs = {}
    current_scene = None
    scene_occ = {}
    for raw in lines:
        line = raw.strip()
        if re.fullmatch(r"\d+-\d+[A-Za-z]?", line):
            current_scene = line
            scene_occ[current_scene] = scene_occ.get(current_scene, 0) + 1
        elif current_scene and line.startswith("人物："):
            catalogs[current_scene, scene_occ[current_scene]] = {
                name.removeprefix("角色-") for name in re.split(r"(?<!\\)、", line.removeprefix("人物："))
            }
    for f in fragments:
        ep, scene, segment = f["key"]
        occ = f.get("occurrence", 1)
        require(scene and ep and scene.split("-")[0] == str(ep), f"缺少明确集场 {f['key']}")
        k = (scene, segment) if occ == 1 else (scene, segment, occ)
        require(k not in cards, f"重复片段 {k}")
        block = "".join(lines[f["begin"]:f["end"]])
        shots = list(SHOT_LINE.finditer(block))
        require(shots and [int(s[1]) for s in shots] == list(range(1, len(shots)+1)), f"{k} 缺镜或镜号重复/跳号")
        header = block[:shots[0].start()]
        bindings = [(m[1], m[2], m[3]) for line in header.splitlines() if (m := HEADER.fullmatch(line.strip()))
                    and m[1] != "站位参考图"]
        cards[k] = bindings, [without_literal_text(s[2]) for s in shots], catalogs.get((scene, occ), set())
    return cards


def check_card(card, rendered, people, evidence, aliases, pattern, source_locations_by_line):
    scene, segment = card["scene"], card["segment"]
    prefix = f"{scene} 片段{segment}"
    ep = int(scene.split("-")[0])
    headers, shots, catalog = rendered
    require(type(card.get("shot_count")) is int and len(shots) == card["shot_count"], f"{prefix} 实际镜数与出镜计划不符")
    expected = defaultdict(dict)
    used, header_pairs, exempt = set(), set(), defaultdict(set)
    solo_members = set()
    for entry in rows(card.get("cast"), f"{prefix} cast"):
        ident, ref = entry.get("id"), entry.get("ref")
        require(isinstance(ident, str) and ident in people and ref in people[ident]["refs"], f"{prefix} {ident} 状态键未登记 {ref}")
        names = people[ident]["aliases"]
        seat = people[ident].get("member")
        require(ref[:-2] in catalog, f"{prefix} 场头人物清单缺「角色-{ref[:-2]}」")
        require(any((h in names or seat) and tag == ref for h, tag, _ in headers),
                f"{prefix} 段首缺「{'/'.join(names)}是@[{ref}]」或合板席位")
        header_pairs.update((h, tag) for h, tag, _ in headers if tag == ref and (h in names or seat))
        for n in indices(entry.get("lines"), f"{prefix} {ident} lines"):
            require(evidence.get((ident, n), {}).get("kind") == "visible", f"{prefix} {ident} 缺可见原文依据 行{n}")
            if source_locations_by_line is not None:
                src_ep, src_scene = source_locations_by_line[n]
                require(src_ep == ep, f"{prefix} {ident} 使用了他集的原文行{n}")
                if src_scene is not None and f"{ep}-{src_scene}" != scene:
                    reloc = evidence[ident, n].get("storyboard_scenes")
                    require(isinstance(reloc, list) and scene in reloc and isinstance(evidence[ident, n].get("relocation_reason"), str)
                            and evidence[ident, n]["relocation_reason"].strip(), f"{prefix} {ident} 跨源场引用须注明获准重组的实际场号和依据，行{n}")
            used.add((ident, n))
        for n in indices(entry.get("shots"), f"{prefix} {ident} shots"):
            require(n <= len(shots) and (ident, ref) not in expected[n], f"{prefix} {ident} 镜号越界/重复 {n}")
            expected[n][ident, ref] = names
    for entry in rows(card.get("nonvisual", []), f"{prefix} nonvisual"):
        ident, kind, why = (entry.get(k) for k in ("id", "kind", "reason"))
        require(isinstance(ident, str) and ident in people and kind in EXEMPT and isinstance(why,str) and why.strip(), f"{prefix} 无效的非出镜证据")
        for n in indices(entry.get("shots"), f"{prefix} {ident} nonvisual.shots"):
            require(n <= len(shots) and not any(i == ident for i, _ in expected[n]), f"{prefix} 镜{n} 同一人同时记为可见和豁免")
            exempt[n].add(ident)
    require(all((h, r) in header_pairs for h, r, _ in headers), f"{prefix} 段首绑定了未在镜内出场的人")
    for n, body in enumerate(shots, 1):
        key = f"{prefix} 镜{n}"
        refs = {r for _, r in expected[n]}
        actual = set(TAG.findall(body))
        require(actual == refs, f"{key} 镜内 CH 不符，缺{sorted(refs-actual)} 多{sorted(actual-refs)}")
        for (ident, ref), names in expected[n].items():
            seat = people[ident].get("member")
            if seat:
                group_handles = [h+"@["+ref+"]" for h, tag, _ in headers if tag == ref]
                require(any(any(handle in clause for handle in group_handles) and seat in clause
                            and any(alias in ANY_TAG.sub("", clause) for alias in names)
                            for clause in re.split(r"[；;。！？]", body)), f"{key} {ident} 缺合板引用、成员称谓或固定席位 {seat}")
                if sum(r == ref for _, r in expected[n]) == 1:
                    solo_members.add(ident)
            else:
                require(any(f"{name}@[{ref}]" in body for name in names), f"{key} {ident} 缺紧贴自身称谓的 @[{ref}]")
        if pattern:
            # Strip handles before matching names (e.g. a parent's name inside another person's CH).
            prose = ANY_TAG.sub("", body)
            visible = {ident for ident, _ in expected[n]}
            for m in pattern.finditer(prose):
                candidates = aliases[m[0]]
                if candidates.intersection(visible | exempt[n]):
                    continue
                require(False, f"{key}「{m[0]}」缺出镜绑定或本镜明确的非出镜依据")
    return used, solo_members


def validate_parent_identities(people, queue, cards, *, strict_parents=False):
    """Cross-check identities against the cast ledger, including masters absent from the shots."""
    batch = {r["reference"]: r for r in rows(queue, "生图队列") if isinstance(r.get("reference"), str)}
    by_id = {r.get("asset_id", ref): ref for ref, r in batch.items()}
    if strict_parents:
        require(len(batch) == len(queue), "生图队列存在重复或缺失的资产键")
        require(len(by_id) == len(batch), "生图队列存在重复的 asset_id，无法定位身份母版")
    uses = {}
    for card in rows(cards, "cards"):
        for use in rows(card.get("cast", []), "card.cast"):
            uses.setdefault(use["ref"], set()).add(use["id"])
    declared = defaultdict(set)
    for person, identity in people.items():
        for ref in identity["refs"]:
            declared[ref].add(person)
    parents = {}
    for ref, row in batch.items():
        deps = row.get("depends_on", [])
        parent_id = row.get("parent_asset_id")
        if strict_parents:
            strings(deps, f"{ref} depends_on", empty=True)
            require(not parent_id or parent_id in by_id, f"{ref} 的 parent_asset_id 缺少对应母版 {parent_id}")
            missing = set(deps) - batch.keys()
            require(not missing, f"{ref} 缺少父图任务 {sorted(missing)}")
        deps = set(deps or [])
        if parent_id in by_id:
            deps.add(by_id[parent_id])
        parents[ref] = deps & batch.keys()
    needed_as_parent = {p for deps in parents.values() for p in deps}
    inferred = defaultdict(set)
    for ref in reversed(tuple(TopologicalSorter(parents).static_order())):
        if not ref.endswith("CH"):
            continue
        row = batch[ref]
        owners = set(uses.get(ref, ()))
        named = row.get("story_character_id")
        registered = declared.get(ref, set())
        if strict_parents and named and registered and row.get("asset_kind") not in {"group", "extras"}:
            require(named in registered, f"{ref} 的 story_character_id 与出镜台账冲突 {named} / {sorted(registered)}")
        if ref not in uses and ref in needed_as_parent:
            owners = set(registered)
            if named and not owners:
                require(named in people, f"母版的故事身份未在 cast_coverage.identities 登记 {ref} / {named}")
                owners = {named}
            if not owners and row.get("asset_kind") not in {"animal", "layout", "opening_reference"}:
                children = inferred.get(ref, set())
                group_parent = row.get("asset_kind") in {"group", "extras"}
                if children and group_parent and all(people[i].get("group") or people[i].get("member") for i in children):
                    owners = children
                elif len(children) == 1 and not group_parent:
                    owners = children
                else:
                    require(group_parent, f"母版归属不明确；请在 cast_coverage.identities 合并或补登记该父图的唯一身份 {ref}（当前关联子身份：{sorted(children)}）")
        for parent in parents[ref]:
            if parent.endswith("CH"):
                if strict_parents and parent in (row.get("same_age_as"), by_id.get(row.get("parent_asset_id"))):
                    parent_owner = declared.get(parent) or {batch[parent].get("story_character_id")} - {None, ""}
                    require(not owners or not parent_owner or owners & parent_owner,
                            f"{ref} 的身份母版 {parent} 属于其他故事人物")
                inferred[parent].update(owners)


def validate_cast_coverage(ledger, storyboard, queue, source_sha256, *, source_path=None, legacy_docx=False,
                           check_parent_identities=False, strict_parents=False):
    """Validate the reviewed portable ledger; verify quotes against the actual original at freeze."""
    require(isinstance(ledger, dict) and ledger.get("schema") == SCHEMA, "缺 humanoid-cast/v1 角色证据")
    require(isinstance(source_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", source_sha256)
            and ledger.get("source_sha256") == source_sha256, "角色证据的正本哈希不符")
    people = identity_table(ledger.get("identities"), queue)
    evidence = source_table(ledger.get("sources"), people)
    rendered = storyboard_cards(storyboard)
    scope = {int(key[0].split("-")[0]) for key in rendered}
    where = source_checks(Path(source_path), source_sha256, evidence, people, scope,
                          ledger.get("nonperson_labels", []), legacy_docx=legacy_docx) if source_path is not None else None
    aliases = defaultdict(set)
    for ident, person in people.items():
        for name in person["aliases"]:
            aliases[name].add(ident)
    pattern = re.compile("|".join(map(re.escape, sorted(aliases, key=len, reverse=True)))) if aliases else None
    covered, used, solo = set(), set(), defaultdict(set)
    for card in rows(ledger.get("cards"), "cards"):
        scene, segment = card.get("scene"), card.get("segment")
        occ = card.get("occurrence", 1)
        require(isinstance(scene, str) and type(segment) is int and segment > 0
                and type(occ) is int and occ > 0, "无效出镜计划集场/片段")
        k = (scene, segment) if occ == 1 else (scene, segment, occ)
        require(k in rendered and k not in covered, f"出镜计划出现未知或重复片段 {k}")
        appeared, solo_members = check_card(card, rendered[k], people, evidence, aliases, pattern, where)
        used.update(appeared)
        for ident in solo_members:
            solo[ident].add(k)
        covered.add(k)
    require(covered == rendered.keys(), f"缺少出镜计划的片段 {sorted(rendered.keys()-covered)[:8]}")
    missing = {pair for pair, row in evidence.items() if row["kind"] == "visible"} - used
    require(not missing, f"原文可见人物未落到实际镜头 {sorted(missing)[:10]}")
    require(not (multiple := [i for i, keys in solo.items() if len(keys) > 1]), f"跨片反复独立出镜的成员须设计单人 CH {multiple}")
    if check_parent_identities or strict_parents:
        validate_parent_identities(people, queue, ledger.get("cards"), strict_parents=strict_parents)
    return {"identities": len(people), "source_appearances": len(evidence), "fragments": len(covered),
            "shots": sum(len(shots) for _, shots, _ in rendered.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("source", "ledger", "storyboard", "queue"):
        parser.add_argument("--"+flag, type=Path, required=True)
    args = parser.parse_args()
    try:
        ledger, queue = (json.loads(p.read_text(encoding="utf-8-sig")) for p in (args.ledger, args.queue))
        stats = validate_cast_coverage(ledger, args.storyboard.read_text(encoding="utf-8-sig"), queue,
                                       hashlib.sha256(args.source.read_bytes()).hexdigest(), source_path=args.source,
                                       strict_parents=True)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"CAST_COVERAGE_FAILED: {exc}\n")
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
