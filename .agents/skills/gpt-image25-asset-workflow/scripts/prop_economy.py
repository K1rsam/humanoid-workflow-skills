"""Advisory prop inventory for V12. Never remove an asset or alter shot text here."""
from collections import Counter, defaultdict
import re


_SCENE = re.compile(r"(\d+[-－]\d+[A-Za-z]?)")
_SEGMENT = re.compile(r"片段\s*(\d+)")
_SHOT = re.compile(r"镜头\s*(\d+)\s*[：:](.*)")
_DECLARATION = re.compile(r"[^@\[\]]+是@\[([^\[\]]+SC)\][。.]?")
_HANDLE = re.compile(r"@\[([^@\[\]\n]+(?:CH|SC|PR))\]")
_QUOTED = re.compile(r'“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|"[^"\n]*"|【[^】\n]*】')
_CLAUSE = re.compile(r"[，,。；;！!？?：:]")

# A positive hit protects a shot, while a miss only means that the director
# should read it. These are deliberately open sets, never an allowlist to delete.
_TEXT_PROP = re.compile(
    r"证物|物证|证件|工作证|记者证|合同|地契|借据|凭据|收据|印章|公章|票据|"
    r"账[本册簿]|台账|清单|单据|名册|登记簿|登记表|记录簿|报告单|回执|批文|告示|"
    r"标语|木牌|挂牌|信函|举报信|地图|地形图|示意图|题字|字样|编号|签字页|照片|刻痕|刻度|"
    r"章程|排班单|报表|公文$|交接|残片|破损|血迹|封条|纸条$|印记|"
    r"双喜|囍|喜字|寿字|铭文|题款|刻名|刻字|落款|家徽|校徽|识别标|专属图案")
_MATERIAL = re.compile(
    r"辨认|认出|核对|读[出清到完]|可读|看清|逐字|原字|字样|签名|盖印|盖章|刻度|"
    r"证[物据]|读数|显示|数值|号码|屏幕|特写|破裂|断裂|砸碎|打碎|摔碎|摔破|撕[裂碎开下]|"
    r"裂开|滑落|掉落|划破|碰歪|滑倒|绊倒|撞倒|砸到|引燃|烧毁|打翻|洒出|揭开|露出|藏[入进好]|"
    r"写有|写着|显字|交[给接还]|转交|递(?!进式)|接[稳过住下]|交付|塞[给回]|抢[走过]|夺[回走过]")
_WEAR = re.compile(r"(?:眼镜|老花镜|围巾|发夹|发卡|发簪|发绳|头绳|发箍|耳饰|胸针|腕表|手表|围裙|套袖|手套|(?<!笔)帽子?|头巾|口罩)$")
_REMOVAL = re.compile(r"摘|脱|换上|取下|拿下|解下|拔下|挂下|抓起|戴[上妥]|掉|拎|捡|展开|取出|掏出|分给|落地|解开")
_FIXTURE = re.compile(
    r"(?:门帘|窗帘|门闩|门销|开关|门把手|灯绳|拉绳|插座|墙钉|灯笼|壁灯|"
    r"窗台|水池|水缸|灶台|围栏|书桌|餐桌|办公桌|方桌|茶几|座椅|木椅|靠背椅|板凳|长凳|衣柜)$")
_STATIC = re.compile(r"摆着|摆在|搁着|放着|靠墙|墙上|摞在|挂在|立在|固定在|置于|炉上|炉边|墙边|窗边|桌角")
_MOVED = re.compile(r"抬|移动|拿|递|取|捧|搬|拖|折|提|扯|扔|敲|举|翻过|压[住推]|掀|推倒|踢|端|剪|采|挪|拎|拉.+到|扫|抽|停稳")
_SMALL = re.compile(
    r"(茶杯|搪瓷杯|水杯|饭碗|茶碗|瓷碗|搪瓷碗|酒盅|茶缸|暖水瓶|白瓷碟|茶壶|水壶|"
    r"竹筷|筷子|木筷|抹布|擦桌布|擦碗布|毛巾|手绢|纸巾|手帕|铅笔|圆珠笔|钢笔|"
    r"笔帽|蒲扇|饭盒|汤勺|木勺|铁勺|水瓢|水盆|脸盆|竹篮|空纸箱|扫帚|笤帚|板凳|木凳|马扎)$")


def _occurrences(storyboard):
    """One coordinate per physical shot. Declarations are context only."""
    seen = Counter()
    scene, segment = None, 0
    roster, active, declared = set(), set(), set()
    for raw in storyboard.splitlines():
        line = raw.strip()
        if hit := _SCENE.fullmatch(line):
            scene = hit[1].replace("－", "-")
            seen[scene] += 1
            segment = 0
            roster, active, declared = set(), set(), set()
        elif not scene:
            continue
        elif line.startswith(("场景：", "场景:")):
            names = re.split(r"(?<!\\)[、，,]", line[3:])
            roster = {name.strip().removeprefix("场景-").removesuffix("SC") + "SC"
                      for name in names if name.strip() not in ("", "无")}
        elif hit := _SEGMENT.fullmatch(line):
            segment, declared = int(hit[1]), set()
        elif hit := _DECLARATION.fullmatch(line):
            declared.add(hit[1])
        elif hit := _SHOT.fullmatch(line):
            body = _QUOTED.sub(" ", hit[2])
            references = set(_HANDLE.findall(body))
            active = {r for r in references if r.endswith("SC")} or declared or active or roster
            declared = set()
            location = next(iter(active)) if len(active) == 1 and active <= roster else None
            coordinate = dict(scene=scene, occurrence=seen[scene], segment=segment, shot=int(hit[1]))
            props = {r for r in references if r.endswith("PR")}
            if props:
                clauses = _CLAUSE.split(body)
                for prop in sorted(props):
                    local = [c for c in clauses if "@[" + prop + "]" in c]
                    yield prop, coordinate, location, props, local, body


def _unique(values):
    return list(dict.fromkeys(values))


def _owners(cast):
    # A partial name cannot establish identity. Only full aliases with unique
    # owners can veto conflicting same-setting reuse suggestions.
    owners = defaultdict(set)
    for person in (cast or {}).get("identities", []):
        if person.get("id"):
            for name in [person["id"], *person.get("aliases", [])]:
                if isinstance(name, str) and len(name) >= 2:
                    owners[name].add(person["id"])
    return {name: next(iter(ids)) for name, ids in owners.items() if len(ids) == 1}


def _compatible(a, b, owners):
    # Keep model, colour, count and condition decisions with the human reader.
    def holder(ref):
        alias = max((name for name in owners if ref.startswith(name)), key=len, default=None)
        return owners.get(alias)

    first, second = holder(a), holder(b)
    return not first or not second or first == second


def _triage(ref, dependencies, hits, beats, rows):
    """Return action, reason and compatible local anchors only."""
    if dependencies:
        return "independent", "已有上游或下游图片依赖，先核对完整母图链", []
    if not hits:
        return "review", "未在实际镜文发现引用，核对场头、片段、索引与队列", []
    if len(hits) > 1:
        return "independent", "多镜引用，核对持有人及前后状态后续用同图", []

    _, location, props, clauses, body = hits[0]
    stem = ref[:-2]
    if _TEXT_PROP.search(stem) or rows[ref].get("sub_type") in {"system-panel", "document"}:
        return "independent", "涉及读字、辨认、读数或证据，保留可核对细节", []
    local = [_HANDLE.sub("", c) for c in clauses]
    if any(_MATERIAL.search(c) for c in local + beats):
        return "independent", "本物件附近有交接、关键状态、读字、特写或动作结果", []
    family = _SMALL.search(stem)
    if family and sum(p[:-2].endswith(family[1]) for p in props) == 1 and re.search(
            r"(?:特写|读清|辨认)(?:这[只把个张])?" + re.escape(family[1]), _HANDLE.sub("", body)):
        return "independent", "该镜另有分句明确聚焦本物件", []
    # Follow a short untagged continuation, but never assign a neighbouring
    # item's reading or handoff to this item only because it shares the shot.
    for clause in clauses:
        tail = body.partition(clause)[2]
        continuation = _CLAUSE.split(tail[1:], maxsplit=1)[0]
        if (tail and tail[0] in "，,：:" and not _HANDLE.search(continuation)
                and _MATERIAL.search(continuation)):
            # Attribute a direct untagged continuation only to the last prop.
            if [h for h in _HANDLE.findall(clause) if h.endswith("PR")][-1] == ref:
                return "independent", "相邻分句有续写的关键细节或状态，复核实际对象", []
    if _WEAR.search(stem):
        if any(_REMOVAL.search(c) for c in local + beats):
            return "review", "穿戴物涉及单独取放，核对是否需要独立状态", []
        actors = {a for c in clauses for a in _HANDLE.findall(c) if a.endswith("CH") and a in rows}
        if len(actors) == 1:
            return "wardrobe", "随身配饰可并入同镜人物造型，核对本人和出场状态", sorted(actors)
        return "review", "穿戴归属待核对，勿凭名称并入人物", []
    if (_FIXTURE.search(stem) or any(_STATIC.search(c) for c in local)) and not any(
            _MOVED.search(c) for c in local + beats):
        if location in rows:
            return "scene", "固定陈设可并入实际场景，先核位置与首次出现时机", [location]
        return "review", "固定陈设的实际场景不明确，核对空间与时序", []
    if _SMALL.search(stem):
        return "inline", "普通物件可随镜写清动作和去向，复核是否承担后续剧情", []
    return "review", "核对最需看清的镜头、前后状态及已有可用图", []


def prop_economy(queue, storyboard, cast=None):
    """Index every PR. Cost and deletion decisions cannot be inferred from this report."""
    rows = {row["reference"]: row for row in queue}
    parents = {p for row in queue for p in row.get("depends_on", [])}
    usages, beats = defaultdict(list), defaultdict(list)
    for ref, *hit in _occurrences(storyboard):
        usages[ref].append(hit)
    for action in (cast or {}).get("action_bindings", []):
        if action.get("kind") == "visible":
            beats[action.get("ref")].extend(s["beat"] for s in action.get("shots", []) if s.get("beat"))

    items = []
    for ref, row in rows.items():
        if not ref.endswith("PR"):
            continue
        hits = usages[ref]
        dependencies = ref in parents or bool(row.get("depends_on"))
        action, reason, alternatives = _triage(ref, dependencies, hits, beats[ref], rows)
        coords = [h[0] for h in hits]
        evidence = _unique(_HANDLE.sub("", c).strip() for hit in hits for c in hit[3])
        items.append(dict(reference=ref, shots=len(hits), dependencies=dependencies,
                          singleton=len(hits) == 1 and not dependencies, action=action, reason=reason,
                          evidence=_unique(evidence + beats[ref]), alternatives=alternatives,
                          scenes=_unique(c["scene"] for c in coords), coordinates=coords))

    # Only offer reuse of a distinct, recurring asset with the very same
    # household name and setting. Never merge two objects visible at once.
    recurring, owners = defaultdict(list), _owners(cast)
    for item in items:
        ref = item["reference"]
        if item["shots"] > 1 and not item["dependencies"] and (m := _SMALL.search(ref[:-2])):
            for location in {hit[1] for hit in usages[ref] if hit[1] in rows}:
                recurring[location, m[1]].append(ref)
    for item in items:
        if item["action"] == "inline":
            ref = item["reference"]
            _, location, props, _, _ = usages[ref][0]
            matches = sorted(r for r in recurring[location, _SMALL.search(ref[:-2])[1]]
                             if r not in props and _compatible(ref, r, owners))
            if matches:
                item.update(action="reuse", reason="同场景已有同类图，确认物主与外观一致后复用，否则随镜描述",
                            alternatives=matches)
    singles = [i for i in items if i["singleton"]]
    summary = dict(total=len(items), direct=sum(bool(i["shots"]) for i in items),
                   one_shot=sum(i["shots"] == 1 for i in items), singleton=len(singles),
                   by_action=dict(Counter(i["action"] for i in items)),
                   singleton_by_action=dict(Counter(i["action"] for i in singles)))
    return {"summary": summary, "items": items}
