"""Check source action subjects and handled objects against physical shots and episode usage."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import re

from apply_layout_bindings_v2_26 import source_fragments
from cast_coverage import source_locations, require, storyboard_cards
from extract_docx_text_for_workflow import extract
from humanoid_prompt_quality import SHOT_LINE, without_literal_text
from text_batch_evidence import EP, NUMBERED, LOCAL_SCENE, META

# Common independently handled props are found without consulting the storyboard or queue.
# The open-set action fallback also requires a source decision for unfamiliar objects.
OBJECT = re.compile(
    r"手机|名片|地契|房契|合同|证书|工作证|证件|支票|账本|钥匙|信封|收据|发票|"
    r"身份证|房卡|银行卡|存折|录音笔|对讲机|借条|印章|协议书|通知书|账簿|票据")
# Reject *explicitly incompatible* prop classes; unknown names and equivalent terms
# remain reviewable through the source and the signed choice.
OBJECT_FAMILY = {word: family for family, names in (
    ("契据","地契 房契"), ("合同","合同 协议书"), ("身份证明","证件 身份证 工作证 证书"),
    ("单据","收据 发票 票据 支票"), ("记账","账本 账簿")) for word in names.split()}
SC_TAG = re.compile(r"(?<![@＠])@\[([^@\[\]\r\n]+SC)\]")
SC_HEADER = re.compile(r"^.+?是@\[([^@\[\]\r\n]+SC)\][。.]?$")
HAND = re.compile(
    r"拿[出起来]|掏出|摸出|取[出来下回]|抽[走出回]|亮出|出示|展示|指着|指向|示意|递[出给过去]|接[过稳住]|"
    r"交[给还]|塞[进给回]|揣[进回]|攥[住紧]|捏着|翻[开放]|摊[开在]|抄起|拾起|"
    r"签[下字署]|揪住|交接|手[中里上持握]|掌[心中]|手举|按亮|拨通|扫过|收好|举起")
WITNESS = re.compile(
    r"(?:走在(?:前|后)(?:头|面|排)的[人那位]|(?:前|后)(?:头|面|排)的(?:同伴|村民|同行)|"
    r"同伴|村民|同行那人|路人[甲乙丙丁]?|围观者|旁观者|店员|门卫|司机|伙计|服务员|护士)"
    r"(?=[^，。；！？]{0,5}(?:回头|回望|看向|叫走|示意|伸手|接过|拦住|拉住|转身|点头|摇头|望向|掰着))")
DIALOGUE = re.compile(r"^[\w·]{1,18}(?:\s*[（(][^()（）]{1,50}[）)])?\s*[：:]")
ACTION_LABEL = re.compile(r"^(?:[▲△]+|(?:动作|画面|特写|切至)[：:])\s*")
OFFSCREEN = re.compile(r"画外|镜外|未入画|不入画|不见其人|无人出镜|看不见|只听|只闻|只传来|传来.{0,8}声")
MENTION = re.compile(r"谈起|说起|提[到及]|据说|听说|想起|打算|没(?:有)?(?:拿|递|接|掏|带)|并未|尚未|未曾|没有|还没|假如|要是")
SENTENCE = re.compile(r"[。；;！？!?]")
TAGS = re.compile(r"@\[[^\[\]\n]+\]")
LABELS = {"CH": "人物", "PR": "道具", "SC": "场景"}
ORDINARY = re.compile(
    r"竹筷|木筷|筷子|茶杯|杯盖|水杯|酒杯|茶碗|饭碗|抹布|手帕|眼镜|围巾|发夹|发卡|"
    r"窗帘|桌布|茶壶|报纸|门把手|墙上开关|台灯|铅笔|木凳|板凳")
HAND_OTHER = re.compile(
    r"拿着|收[起走回]|扶|推了推|放[下回到]|挪|敲|擦|端|捧|压|拧|拨|挂|系|"
    r"上移|拉上|拉开|展开|拍在|摔|读|辨认|特写|戴[上着]|摘下|递|交[到回]|摁")
PROP_TAG = re.compile(r"@\[([^\[\]\n]+PR)\]")
CLAUSE = re.compile(r"[，,。；;！？!?\n]")
CRITICAL_BEFORE = re.compile(
    r"(?:(?:递[给出过到回还]|交[给还接到]|转交|接[过稳住]|塞给|抢走|夺走|撕[开碎]|打碎|摔碎|"
    r"认出|读[出清取]|辨认|核对|看清|证物|物证|签字|签署|编号|刻痕|血迹|双喜|囍|刻名)"
    r"[^，,。；;！？!?\n]{0,8}|特写(?:镜头)?[：:]?(?:这|那|该|一|只|个|张|份|本|把|副|件|块|旧|新|桌上|手中|的)*)$")
CRITICAL_AFTER = re.compile(
    r"^(?:的|上|上面|里|背面|边缘|被|给|又|再|已|仍|当场|清楚|完整|正面|底部|面上|这时)*"
    r"(?:递[给出过到回还]|交[给还到]|转交|接[过稳住]|塞给|破裂|碎裂|裂[开纹]|打碎|摔碎|"
    r"写[着有]|刻[有着痕]|特写|证物|物证|署名|签名|读数|数字|字[样迹]|编号|印章|"
    r"标记|血迹|缺口|印着|显出|显示|露出|落款|题名|原文|标题|头版|屏幕[上里]?(?:显示|写|亮出))")
NOT_VISIBLE = re.compile(r"画外|(?<!眼)镜外|未入画|只听|只闻|听说|提到|说起|谈起|假如|打算|准备|正要|还没|并未|没有|未曾|没能")
SPECIFIC_OBJECT = re.compile(r"刻痕|读数|编号|物证|证物|题字|字样|双喜|囍|刻名|签名|签字页|印记")


def source_context(path, scope, expected=None):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(expected is None or digest == expected, "动作资产证据与正本哈希不符")
    if path.suffix.lower() == ".docx":
        text = extract(io.BytesIO(raw))
    else:
        require(path.suffix.lower() in {".txt", ".md"}, "动作资产核对支持锁定的 DOCX、TXT、MD")
        text = raw.decode("utf-8-sig")
    lines = text.splitlines()
    return lines, source_locations(lines, scope), digest


def action_text(raw):
    text = raw.strip()
    marker = ACTION_LABEL.match(text)
    if marker:
        return without_literal_text(text[marker.end():])
    if DIALOGUE.match(text) and not META.match(text):
        # Parenthesised stage directions can accompany a spoken line; the line itself
        # does not establish physical presence of anything the speaker mentions.
        directions = re.findall(r"[（(]([^()（）]+)[）)]", without_literal_text(text))
        return "。".join(directions)
    if any(p.match(text) for p in (EP, NUMBERED, LOCAL_SCENE, META)):
        return ""
    return without_literal_text(text)


def candidates(lines, where, *, v260=False):
    found = {}
    for n in where:
        pictured = action_text(lines[n-1])
        wanted = {}
        for clause in re.split(r"[，,。；;！？!?]", pictured):
            if HAND.search(clause):
                wanted.update((m[0], "PR") for m in OBJECT.finditer(clause))
            if v260 and (HAND.search(clause) or HAND_OTHER.search(clause)):
                # PR is the source object class, not an instruction to generate.
                wanted.update((m[0], "PR") for m in ORDINARY.finditer(clause))
            wanted.update((m[0], "CH") for m in WITNESS.finditer(clause))
        if wanted or HAND.search(pictured):
            found[n] = wanted
    return found


def scene_assets(storyboard, *, v260=False):
    catalogs, occurrences = defaultdict(dict), defaultdict(int)
    scene = None
    for text in storyboard.splitlines():
        text = text.strip()
        if re.fullmatch(r"\d+-\d+[A-Za-z]?" if v260 else r"\d+-\d+", text):
            occurrences[text] += 1
            scene = (text, occurrences[text]) if v260 else text
        elif scene:
            for suffix, label in LABELS.items():
                if text.startswith(label+"："):
                    names = re.split(r"(?<!\\)、", text.split("：", 1)[1]) if v260 else text.split("：", 1)[1].split("、")
                    if v260:
                        if names == ["无"]:
                            names = []
                        require(suffix not in catalogs[scene] and len(set(names)) == len(names),
                                f"{scene} 场头{label}重复")
                    catalogs[scene][suffix] = {n.removeprefix({"CH":"角色-", "SC":"场景-", "PR":"道具-"}[suffix])+suffix for n in names}
    return catalogs


def shot_scenes(storyboard, catalogs, *, v260=False, context_refs=None):
    lines, fragments = source_fragments(storyboard)
    result, previous_scene, current = {}, None, set()
    for fragment in fragments:
        _, scene, segment = fragment["key"]
        occurrence = fragment.get("occurrence", 1)
        section = (scene, occurrence) if v260 else scene
        block = "".join(lines[fragment["begin"]:fragment["end"]])
        shots = list(SHOT_LINE.finditer(block))
        head = block[:shots[0].start()]
        if context_refs is not None:
            for line in head.splitlines():
                if line.startswith(("站位锁定：","前缀：")) or "是@[" in line:
                    context_refs[section].update(PROP_TAG.findall(without_literal_text(line)))
        declared = {m[1] for line in head.splitlines() if (m := SC_HEADER.fullmatch(line.strip()))}
        if declared:
            current = declared
        elif section != previous_scene:
            current = catalogs[section].get("SC", set())
        for shot in shots:
            body = without_literal_text(shot[2])
            explicit = set(SC_TAG.findall(body))
            if explicit:
                current = explicit
            result[section, segment, int(shot[1])] = current
        previous_scene = section
    return result


def target_shots(row, key, rendered, v260):
    targets = row.get("shots")
    require(isinstance(targets, list) and targets, f"{key} 缺少实际集场、片段及镜号")
    seen = set()
    for item in targets:
        require(isinstance(item, dict), f"{key} 镜头证据格式不符")
        scene, seg, shot = item.get("scene"), item.get("segment"), item.get("shot")
        occurrence = item.get("occurrence", 1) if v260 else 1
        require(type(occurrence) is int and occurrence > 0, f"{key} 原场出现序无效")
        card = (scene, seg) if occurrence == 1 else (scene, seg, occurrence)
        require(isinstance(scene,str) and re.fullmatch(r"\d+-\d+[A-Za-z]?" if v260 else r"\d+-\d+",scene)
                and int(scene.split("-")[0])==row["episode"] and type(seg) is int and type(shot) is int
                and card in rendered, f"{key} 指向了其他集或不存在的片段")
        idx = ((scene, occurrence) if v260 else scene),seg,shot
        require(idx not in seen, f"{key} 镜头重复 {idx}")
        seen.add(idx)
        if row.get("source_scene") and row["source_scene"] != scene:
            require(isinstance(item.get("relocation_reason"),str) and item["relocation_reason"].strip(),
                    f"{key} 分场重组需要原场到执行场的依据 {idx}")
        _, shots, _ = rendered[card]
        require(1 <= shot <= len(shots), f"{key} 镜号越界 {idx}")
        surface, beat = item.get("surface"), item.get("beat")
        require(all(isinstance(v,str) and v.strip() and not TAGS.search(v) for v in (surface,beat)), f"{key} {idx} 缺实际画面中的对象称呼与动作/反应词")
        yield idx, shots[shot-1], surface, beat


def check_visible(row, key, rendered, catalogs, tasks, expected_kind, locations, *, v260=False):
    ref = row.get("ref")
    require(isinstance(ref, str) and ref in tasks, f"{key} 对应的三库逻辑键缺失 {ref}")
    kind = ref[-2:]
    require(kind in LABELS and (not expected_kind or expected_kind == kind), f"{key} 需要独立{expected_kind or '资产'}引用 {ref}")
    if expected_kind == "PR" and OBJECT.fullmatch(row["term"]):
        expected_class = OBJECT_FAMILY.get(row["term"], row["term"])
        classes = {OBJECT_FAMILY.get(word, word) for word in OBJECT.findall(ref[:-2])}
        require(not classes or expected_class in classes, f"{key} 源物件与所选图明确属于不同类别 {ref}")
    require(row["episode"] in tasks[ref].get("episodes", []), f"{key} 队列与集数索引漏登 {ref}")
    for idx, body, surface, beat in target_shots(row, key, rendered, v260):
        require(ref in catalogs[idx[0]].get(kind,set()), f"{key} {idx} 场头{LABELS[kind]}清单漏列 {ref}")
        handle = surface+"@["+ref+"]"
        if kind == "SC":
            active = locations[idx]
            tied = any("@["+ref+"]" in clause and surface in TAGS.sub("",clause) and beat in TAGS.sub("",clause)
                       for clause in SENTENCE.split(body))
            require(active == {ref} or ref in active and tied, f"{key} {idx} 本镜实际场景与该固定细节的 SC 不符或不明确 {ref}")
            require(surface in TAGS.sub("",body) and beat in TAGS.sub("",body), f"{key} {idx} 场内细节没有在实镜拍出")
        else:
            require(any(handle in clause and beat in TAGS.sub("",clause) for clause in SENTENCE.split(body)),
                    f"{key} {idx} 镜内动作旁缺 {handle} 或动作“{beat}”")
        if kind == "CH" and expected_kind == "CH":
            before = body.partition(handle)[0]
            if re.search(r"(?:纯净单人|单人面部|眼平面部)近景",before) and "过肩" not in before:
                require(not re.search(r"@\[[^\]]+CH\]",before), f"{key} {idx} 单人脸部机位先对准了另一个人，核实际视点")


def scene_prop_usage(rendered, catalogs, tasks, context_refs):
    """Verify the edited scene, its roster and the direct PR episode index together."""
    sections, actual, episodes = defaultdict(list), defaultdict(set), defaultdict(set)
    for card, (_, shots, _) in rendered.items():
        scene, seg = card[:2]
        section = scene, card[2] if len(card) > 2 else 1
        for number, body in enumerate(shots, 1):
            idx = section, seg, number
            sections[section].append((idx, body))
            for ref in PROP_TAG.findall(body):
                actual[section].add(ref)
                episodes[ref].add(int(scene.split("-")[0]))
    for section in sections:
        listed = catalogs[section].get("PR", set())
        # A vehicle or fixed anchor may legitimately be cited only in the
        # staging line. Count it for inventory, never as evidence of a beat.
        used = actual[section] | context_refs[section]
        for ref in context_refs[section]:
            episodes[ref].add(int(section[0].split("-")[0]))
        require(used == listed, f"{section} 场头道具与实际绑定不同，漏列 {sorted(used-listed)}，多列 {sorted(listed-used)}")
    for ref in episodes.keys() | {r for r in tasks if r.endswith("PR")}:
        require(ref in tasks and sorted(episodes[ref]) == sorted(tasks[ref].get("episodes", [])),
                f"{ref} 实镜与独立道具直接集数不符，清理遗留标记或补齐队列")
    return sections


def pivotal(text, noun):
    """Only an explicit cue next to *this* noun warrants automatic promotion."""
    if SPECIFIC_OBJECT.search(noun):
        return True
    for part in CLAUSE.split(TAGS.sub("",text)):
        if noun not in part or NOT_VISIBLE.search(part):
            continue
        for hit in re.finditer(re.escape(noun), part):
            left, right = part[:hit.start()], part[hit.end():]
            before = CRITICAL_BEFORE.search(left)
            # A cup pressing down a document must not inherit the document's
            # readable title, nor a nearby actor's independent close-up.
            if before and not re.search(r"用|拿起|放下|扶|压住|顺手|随后|并把", before[0]):
                return True
            if CRITICAL_AFTER.search(right):
                return True
    return False


def check_attached(row, key, rendered, catalogs, tasks, locations, sections, source):
    """Keep an acted object in the shot without inventing a standalone image."""
    term, ref = row["term"], row.get("ref")
    inline = row["kind"] == "inline"
    if inline:
        require(row["source_kind"] == "PR" and not ref and isinstance(row.get("reason"),str)
                and row["reason"].strip(), f"{key} 随镜只用于物件，需注明缘由且不设 ref")
    else:
        require(isinstance(ref,str) and ref in tasks and ref.endswith(("CH","SC")),
                f"{key} detail 只并入 CH 或 SC，独立道具请绑定 PR")
        require(row["episode"] in tasks[ref].get("episodes", []), f"{key} 队列与集数索引漏登 {ref}")
    require(term in source, f"{key} 原文动作缺少本物件")
    require(not pivotal(source, term), f"{key} 原文有辨读、交接、特写或状态依据，复核并升级 PR")
    for idx, body, surface, beat in target_shots(row, key, rendered, True):
        section = idx[0]
        require(term in surface or surface in term or
                (isinstance(row.get("alias_reason"),str) and row["alias_reason"].strip()),
                f"{key} {idx} 改称“{surface}”需说明同物依据 alias_reason")
        require(beat != surface and beat not in surface, f"{key} {idx} 物名不能充当动作")
        witnesses = []
        for clause in CLAUSE.split(body):
            plain = TAGS.sub("",clause)
            if surface not in plain or beat not in plain:
                continue
            if NOT_VISIBLE.search(plain[:plain.index(beat)]) or re.search(r"(?:没|未|不)$",plain[:plain.index(beat)]):
                continue
            witnesses.append(clause)
        require(witnesses, f"{key} {idx} 同一画面分句缺可见物件“{surface}”与动作“{beat}”")
        if not inline:
            kind = ref[-2:]
            require(ref in catalogs[section].get(kind,set()), f"{key} {idx} 场头{LABELS[kind]}清单漏列 {ref}")
            tied = any("@["+ref+"]" in clause for clause in witnesses)
            if kind == "SC":
                active = locations[idx]
                require(active == {ref} or (ref in active and tied), f"{key} {idx} 实际场景与固定细节不符 {ref}")
            else:
                require(tied, f"{key} {idx} 穿戴细节需在所属人物动作旁绑定 {ref}")
            design = tasks[ref].get("prompt", "")
            require(term in design or surface in design,
                    f"{key} {idx} {ref} 设计遗漏该细节，补入实际提示词或改为随镜")
        # Revisit the full assembly, including later fragments not quoted in this record.
        for pos, other in sections[section]:
            for name in dict.fromkeys((term, surface)):
                if name not in other:
                    continue
                observed = other
                if pos != idx:
                    # Suppress only the other copy, not a second mention of
                    # this one later in the same physical shot.
                    observed = re.sub(r"(?:另一|另外一|别的|第二)[^，。；]{0,4}?" + re.escape(name), "", observed)
                if re.search(re.escape(name) + r"@\[([^\[\]\n]+PR)\]", observed):
                    raise ValueError(f"{key} {pos} 同物已绑定 PR，核对物主并统一镜内引用")
                require(not pivotal(observed, name), f"{key} {pos} 整编后出现辨读、交接、特写或变化，升级 PR 并同步三库")


def source_exemption(text, term, mode):
    marker = OFFSCREEN if mode == "offscreen" else MENTION
    matching = [clause for clause in re.split(r"[。；;！？!?，,]", text) if term in clause]
    if not matching:
        return False
    for clause in matching:
        qualifier = marker.search(clause)
        acted = HAND.search(clause)
        if not qualifier:
            return False
        if acted and acted.start() < qualifier.start():
            # A later voice/negation cannot cancel an object already picked up on screen.
            if mode != "offscreen" or not re.search(re.escape(term)+r"(?:始终|一直|本镜)?(?:未入画|不入画|在镜外|在画外)", clause):
                return False
    return True


def validate_action_bindings(ledger, storyboard, queue, *, source_path=None, source_sha256=None, v260=False):
    records = ledger.get("action_bindings")
    require(isinstance(records,list), "缺少 action_bindings：先按正本动作辨认当镜人物、关键物件，再核三库和集数")
    rendered = storyboard_cards(storyboard)
    scope = {int(card[0].split("-")[0]) for card in rendered}
    catalogs, tasks = scene_assets(storyboard, v260=v260), {row["reference"]:row for row in queue}
    context_refs = defaultdict(set) if v260 else None
    locations = shot_scenes(storyboard,catalogs,v260=v260,context_refs=context_refs)
    sections = scene_prop_usage(rendered, catalogs, tasks, context_refs) if v260 else {}
    original = source_context(Path(source_path),scope,source_sha256) if source_path is not None else None
    required = candidates(original[0],original[1],v260=v260) if original else {}
    identity_refs = {r["id"]: set(r["refs"]) for r in ledger.get("identities", [])}
    cast_by_line = defaultdict(set)
    for r in ledger.get("sources", []):
        if r["kind"] == "visible":
            cast_by_line[r["line"]].update(identity_refs.get(r["id"], set()))
    checked = defaultdict(set)
    object_routes = defaultdict(set)
    for row in records:
        require(isinstance(row,dict),"action_bindings 需要对象记录")
        ep,n,term,quote = (row.get(k) for k in ("episode","line","term","quote"))
        require(type(ep) is int and ep in scope and type(n) is int and n>0
                and isinstance(term,str) and term.strip() and isinstance(quote,str) and term in quote, f"动作证据集、原句、词或源行号错误 {n}")
        key = f"第{ep}集 原行{n}「{term}」"
        if original:
            lines, where, _ = original
            loc = where.get(n)
            require(loc and loc[0]==ep and quote in lines[n-1],f"{key} 与锁定正本不符")
            actual_scene = f"{ep}-{loc[1]}" if loc[1] is not None else None
            require(row.get("source_scene")==actual_scene, f"{key} source_scene 与原场不符 {actual_scene}")
        mode=row.get("kind")
        expected=required.get(n,{}).get(term)
        # Preserve the original cue type on the receiving computer as well.
        recorded=row.get("source_kind")
        attached = v260 and recorded == "detail" and mode == "visible"
        require(recorded in {"CH","PR","detail"} and (not expected or recorded==expected or
                (attached and expected == "PR" and ORDINARY.fullmatch(term))),f"{key} 动作主体/物件类型不符")
        if v260 and (mode == "inline" or attached):
            source = action_text(original[0][n-1]) if original else without_literal_text(quote)
            check_attached(row,key,rendered,catalogs,tasks,locations,sections,source)
            if attached and row["ref"].endswith("CH"):
                require(row["ref"] in cast_by_line[n], f"{key} 该动作行没有此人物的可见身份依据 {row['ref']}")
        elif mode == "visible":
            check_visible(row,key,rendered,catalogs,tasks,None if recorded=="detail" else recorded,locations,v260=v260)
            if row["ref"].endswith("CH"):
                require(row["ref"] in cast_by_line[n], f"{key} 该动作行没有此人物的可见身份依据 {row['ref']}")
        else:
            require(mode in {"offscreen","mention"} and isinstance(row.get("reason"),str) and row["reason"].strip()
                    and not row.get("ref") and not row.get("shots"), f"{key} 非可见项需标清画外/提及及其源依据")
            require(source_exemption(quote, term, mode), f"{key} 画外/提及依据须限定本对象，其他人的声源不能豁免")
            if original and expected:
                require(source_exemption(action_text(original[0][n-1]), term, mode),
                        f"{key} 完整源动作包含实际接触，仅截取局部不能豁免")
        if v260 and "object_id" in row and mode in {"visible", "inline"}:
            ident = row["object_id"]
            require(isinstance(ident,str) and ident.strip() and recorded != "CH", f"{key} 无效物件连续性键 object_id")
            routes = object_routes[ident]
            routes.add("inline" if mode == "inline" else row["ref"][-2:])
            require(len(routes) == 1, f"{key} 同一物件 {ident} 跨场出现不同建图方式，核实后统一升级或复用")
        checked[n].add(term)
    if original:
        gaps=[]
        for n, wanted in required.items():
            missing=set(wanted)-checked[n]
            if missing or n not in checked:
                gaps.append(f"{n} {','.join(sorted(missing)) or '交接/取放/指认动作'}")
        require(not gaps, f"源动作尚未判定 {len(gaps)} 行：{'；'.join(gaps[:12])}")
    summary = {"source_rows":len(checked),"bindings":len(records)}
    if v260:
        summary.update(inline=sum(r["kind"]=="inline" for r in records),
                       attached=sum(r["kind"]=="visible" and r["source_kind"]=="detail" for r in records))
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="mode",required=True)
    scan=subs.add_parser("candidates",help="从正本独立列举优先复核的动作")
    scan.add_argument("--episodes",required=True,help="如 1-150 或 3")
    check=subs.add_parser("check",help="检查已审的源事实、实际分镜、队列与集数")
    for p in (scan,check):
        p.add_argument("--source",required=True,type=Path)
        p.add_argument("--legacy",action="store_true",help="只读复验 V4–V11 旧动作合同")
    for name in ("ledger","storyboard","queue"):
        check.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    try:
        if args.mode=="candidates":
            parts=args.episodes.split("-")
            require(len(parts) in (1,2) and all(p.isdecimal() for p in parts) and 0<int(parts[0])<=int(parts[-1]),"集数格式无效")
            lines,where,digest=source_context(args.source,set(range(int(parts[0]),int(parts[-1])+1)))
            result={"source_sha256":digest,"candidates":[{"episode":where[n][0],"scene":where[n][1],"line":n,
                "text":lines[n-1],"terms":items} for n,items in candidates(lines,where,v260=not args.legacy).items()]}
        else:
            ledger=json.loads(args.ledger.read_text("utf-8-sig"))
            result=validate_action_bindings(ledger,args.storyboard.read_text("utf-8-sig"),
                json.loads(args.queue.read_text("utf-8-sig")),source_path=args.source,source_sha256=ledger["source_sha256"],
                v260=not args.legacy)
    except (OSError,ValueError,KeyError) as exc:
        parser.exit(1,f"SOURCE_ASSET_BINDINGS_FAILED: {exc}\n")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    main()
