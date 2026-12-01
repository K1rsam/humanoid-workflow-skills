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


def candidates(lines, where):
    found = {}
    for n in where:
        pictured = action_text(lines[n-1])
        wanted = {}
        for clause in re.split(r"[，,。；;！？!?]", pictured):
            if HAND.search(clause):
                wanted.update((m[0], "PR") for m in OBJECT.finditer(clause))
            wanted.update((m[0], "CH") for m in WITNESS.finditer(clause))
        if wanted or HAND.search(pictured):
            found[n] = wanted
    return found


def scene_assets(storyboard):
    catalogs = defaultdict(dict)
    scene = None
    for text in storyboard.splitlines():
        text = text.strip()
        if re.fullmatch(r"\d+-\d+", text):
            scene = text
        elif scene:
            for suffix, label in LABELS.items():
                if text.startswith(label+"："):
                    names = text.split("：", 1)[1].split("、")
                    catalogs[scene][suffix] = {n.removeprefix({"CH":"角色-", "SC":"场景-", "PR":"道具-"}[suffix])+suffix for n in names}
    return catalogs


def shot_scenes(storyboard, catalogs):
    lines, fragments = source_fragments(storyboard)
    result, previous_scene, current = {}, None, set()
    for fragment in fragments:
        _, scene, segment = fragment["key"]
        block = "".join(lines[fragment["begin"]:fragment["end"]])
        shots = list(SHOT_LINE.finditer(block))
        head = block[:shots[0].start()]
        declared = {m[1] for line in head.splitlines() if (m := SC_HEADER.fullmatch(line.strip()))}
        if declared:
            current = declared
        elif scene != previous_scene:
            current = catalogs[scene].get("SC", set())
        for shot in shots:
            body = without_literal_text(shot[2])
            explicit = set(SC_TAG.findall(body))
            if explicit:
                current = explicit
            result[scene, segment, int(shot[1])] = current
        previous_scene = scene
    return result


def check_visible(row, key, rendered, catalogs, tasks, expected_kind, locations):
    ref = row.get("ref")
    require(isinstance(ref, str) and ref in tasks, f"{key} 对应的三库逻辑键缺失 {ref}")
    kind = ref[-2:]
    require(kind in LABELS and (not expected_kind or expected_kind == kind), f"{key} 需要独立{expected_kind or '资产'}引用 {ref}")
    if expected_kind == "PR" and OBJECT.fullmatch(row["term"]):
        expected_class = OBJECT_FAMILY.get(row["term"], row["term"])
        classes = {OBJECT_FAMILY.get(word, word) for word in OBJECT.findall(ref[:-2])}
        require(not classes or expected_class in classes, f"{key} 源物件与所选图明确属于不同类别 {ref}")
    require(row["episode"] in tasks[ref].get("episodes", []), f"{key} 队列与集数索引漏登 {ref}")
    targets = row.get("shots")
    require(isinstance(targets, list) and targets, f"{key} 缺少实际集场、片段及镜号")
    seen = set()
    for item in targets:
        require(isinstance(item, dict), f"{key} 镜头证据格式不符")
        scene, seg, shot = item.get("scene"), item.get("segment"), item.get("shot")
        require(isinstance(scene,str) and re.fullmatch(r"\d+-\d+",scene) and int(scene.split("-")[0])==row["episode"]
                and type(seg) is int and type(shot) is int and (scene,seg) in rendered, f"{key} 指向了其他集或不存在的片段")
        idx = scene,seg,shot
        require(idx not in seen, f"{key} 镜头重复 {idx}")
        seen.add(idx)
        if row.get("source_scene") and row["source_scene"] != scene:
            require(isinstance(item.get("relocation_reason"),str) and item["relocation_reason"].strip(),
                    f"{key} 分场重组需要原场到执行场的依据 {idx}")
        _, shots, _ = rendered[scene,seg]
        require(1 <= shot <= len(shots), f"{key} 镜号越界 {idx}")
        require(ref in catalogs[scene].get(kind,set()), f"{key} {idx} 场头{LABELS[kind]}清单漏列 {ref}")
        surface, beat = item.get("surface"), item.get("beat")
        require(all(isinstance(v,str) and v.strip() and not TAGS.search(v) for v in (surface,beat)), f"{key} {idx} 缺实际画面中的对象称呼与动作/反应词")
        handle = surface+"@["+ref+"]"
        body = shots[shot-1]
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


def validate_action_bindings(ledger, storyboard, queue, *, source_path=None, source_sha256=None):
    records = ledger.get("action_bindings")
    require(isinstance(records,list), "缺少 action_bindings：先按正本动作辨认当镜人物、关键物件，再核三库和集数")
    rendered = storyboard_cards(storyboard)
    scope = {int(scene.split("-")[0]) for scene,_ in rendered}
    catalogs, tasks = scene_assets(storyboard), {row["reference"]:row for row in queue}
    locations = shot_scenes(storyboard,catalogs)
    original = source_context(Path(source_path),scope,source_sha256) if source_path is not None else None
    required = candidates(original[0],original[1]) if original else {}
    identity_refs = {r["id"]: set(r["refs"]) for r in ledger.get("identities", [])}
    cast_by_line = defaultdict(set)
    for r in ledger.get("sources", []):
        if r["kind"] == "visible":
            cast_by_line[r["line"]].update(identity_refs.get(r["id"], set()))
    checked = defaultdict(set)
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
        require(recorded in {"CH","PR","detail"} and (not expected or recorded==expected),f"{key} 动作主体/物件类型不符")
        if mode == "visible":
            check_visible(row,key,rendered,catalogs,tasks,None if recorded=="detail" else recorded,locations)
            if row["ref"].endswith("CH"):
                require(row["ref"] in cast_by_line[n], f"{key} 该动作行没有此人物的可见身份依据 {row['ref']}")
        else:
            require(mode in {"offscreen","mention"} and isinstance(row.get("reason"),str) and row["reason"].strip()
                    and not row.get("ref") and not row.get("shots"), f"{key} 非可见项需标清画外/提及及其源依据")
            require(source_exemption(quote, term, mode), f"{key} 画外/提及依据须限定本对象，其他人的声源不能豁免")
            if original and expected:
                require(source_exemption(action_text(original[0][n-1]), term, mode),
                        f"{key} 完整源动作包含实际接触，仅截取局部不能豁免")
        checked[n].add(term)
    if original:
        gaps=[]
        for n, wanted in required.items():
            missing=set(wanted)-checked[n]
            if missing or n not in checked:
                gaps.append(f"{n} {','.join(sorted(missing)) or '交接/取放/指认动作'}")
        require(not gaps, f"源动作尚未判定 {len(gaps)} 行：{'；'.join(gaps[:12])}")
    return {"source_rows":len(checked),"bindings":len(records)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="mode",required=True)
    scan=subs.add_parser("candidates",help="从正本独立列举优先复核的动作")
    scan.add_argument("--episodes",required=True,help="如 1-150 或 3")
    check=subs.add_parser("check",help="检查已审的源事实、实际分镜、队列与集数")
    for p in (scan,check):
        p.add_argument("--source",required=True,type=Path)
    for name in ("ledger","storyboard","queue"):
        check.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    try:
        if args.mode=="candidates":
            parts=args.episodes.split("-")
            require(len(parts) in (1,2) and all(p.isdecimal() for p in parts) and 0<int(parts[0])<=int(parts[-1]),"集数格式无效")
            lines,where,digest=source_context(args.source,set(range(int(parts[0]),int(parts[-1])+1)))
            result={"source_sha256":digest,"candidates":[{"episode":where[n][0],"scene":where[n][1],"line":n,
                "text":lines[n-1],"terms":items} for n,items in candidates(lines,where).items()]}
        else:
            ledger=json.loads(args.ledger.read_text("utf-8-sig"))
            result=validate_action_bindings(ledger,args.storyboard.read_text("utf-8-sig"),
                json.loads(args.queue.read_text("utf-8-sig")),source_path=args.source,source_sha256=ledger["source_sha256"])
    except (OSError,ValueError,KeyError) as exc:
        parser.exit(1,f"SOURCE_ASSET_BINDINGS_FAILED: {exc}\n")
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    main()
