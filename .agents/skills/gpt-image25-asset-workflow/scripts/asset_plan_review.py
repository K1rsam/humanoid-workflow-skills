"""Triage real uses before freezing the asset queue. This report never changes the queue."""
from collections import Counter, defaultdict
import hashlib
import json
import re


HANDLE = re.compile(r"@\[([^\]\n]+(?:CH|SC|PR))\]")
SPOKEN = re.compile(r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"")
SCENE = re.compile(r"^\s*(\d+[-－]\d+)\s*$")
SHOT = re.compile(r"^\s*镜头\s*\d+\s*[：:]")
FIXTURE = re.compile(r"(?:开关|插座|窗帘|门帘|挂钩|壁灯|门把手)(?:状态)?$")
# Only compare objects with the same physical function. A coat pocket, a bag of
# evidence and an ordinary shopping bag cannot stand in for each other.
FAMILIES = {
    "坐凳": "板凳 木凳 矮凳 圆凳 待客凳", "椅子": "木椅 靠背椅 餐椅",
    "饭碗": "饭碗 瓷碗", "茶碗": "茶碗 盖碗", "茶杯": "茶杯", "盖杯": "盖杯",
    "酒杯": "酒杯", "筷子": "竹筷 木筷 筷子", "水杯": "水杯 喝水杯",
    "铁锅": "铸铁锅 生铁锅 炒菜锅 炒锅 铁锅", "菜刀": "厨刀 菜刀",
    "铅笔": "铅笔", "计算器": "计算器", "茶壶": "茶壶", "水盆": "水盆 脸盆",
    "提灯": "提灯 手提灯", "手机": "手机", "购物袋": "购物袋 购物衣袋 手提购物袋",
    "手帕": "手帕 手绢", "擦布": "擦桌布 擦碗布 抹布", "空箱": "空纸箱 纸板箱",
}
HOUSE_OWNER_PREFIX = re.compile(r"^([\u4e00-\u9fff]{1,3}(?:家|宅|府|氏))")
FAMILY_BY_ENDING = {end: family for family, names in FAMILIES.items() for end in names.split()}
HOUSEHOLD = re.compile("(" + "|".join(sorted(FAMILY_BY_ENDING, key=len, reverse=True)) + ")(?:常态|状态)?$")
SCENE_DRESSING = re.compile(r"铁锅|炒锅|水盆|脸盆|板凳|靠背椅|抹布|擦桌布|空纸箱")
STATIC = re.compile(r"放着|摆着|搁着|摞在|靠墙|挂在|炉边|墙边|摆在|搁在")
PLOT = re.compile(r"接过|接稳|递给|递到|交给|塞给|转交|交还|抢走|夺走|摔碎|打碎|撕开|撕下|拎在手|当作证|证物|读出|辨认|揭开|藏进")
LEAD = re.compile(r"(?:(?:第[一二三]|双)?[男女]主(?:角|[一二三]号)?|主角|领衔|主要角色|(?:female_|male_)?lead|protagonist|principal|main)", re.I)
SUBJECT_LEAD = re.compile(r"[男女]主(?:角)?(?=[，。；、\s]|$|[一二三]号)")
AGE_BASIS = re.compile(r"岁|龄|年纪|成年|未成年|未交代|未说明|未明示|未给|不详|不明|未知|无法确定|没有明说|未写|无从核实|长辈|母亲|父亲|祖母|外婆|奶奶|爷爷|女儿|少年|少女|青年|中年|老年|幼童|年长|age|adult|unknown", re.I)
# Expressed ages and direct role descriptions are admissible only when their
# subject is identified. A job, kinship or romance by itself supplies no age.
AGE_TERM = r"(?:[零一二三四五六七八九十百两0-9]{1,4}(?:周?岁|年纪)|未成年|已成年|成年(?:人|女性|男性)?|年轻(?:女子|女性|姑娘|小伙|人)?|中年(?:人|女性|男性)?|年迈|年过半百|年近花甲|少年|少女|孩童|幼童)"
ROLE_TERM = r"(?:[男女]主(?:角|一号)?|主角|领衔)"
KIN_TERM = r"(?:母亲|父亲|师娘|祖母|外婆|奶奶|爷爷|长辈)"
SHOT_PROP_EVENT = re.compile(r"接过|接稳|递给|递到|转交|碰歪|还歪着|打碎|拎在手|滑到|掉下|掉落|摔碎|破裂|读出|读清|屏上.{0,4}(?:报价|数字)|数字.{0,4}改|拎袋下车|收稳|拉紧绳结")
DISTINCT_STATE = re.compile(r"带血|血迹|证物|编号|破损|撕裂|包租金|免提|录制|圈注|签名|题名|停用签|填日期")
JOB_TERM = r"(?:经理|主管|老板|医师|医生|掌柜|负责人|护士|主厨|教师|师傅|厂长|店长)"
DRESSING_TERM = {"铁锅": "锅", "坐凳": "凳", "椅子": "椅", "空箱": "箱", "水盆": "盆", "擦布": "布"}
VISIBLE_DESIGN = re.compile(r"衣|装|裤|鞋|裙|袖|袄|领|衫|布|围裙|衬衫|背心|腰带|围巾|发髻|短发|长发|编发|卷发|头发|眼|眉|脸|轮廓|颊|鼻|鬓|肤|纹|体形|体型|身形|肩|妆|下颌|配色|银灰|格纹|costume|sleeve|hair|coat|dress|shirt", re.I)
PROP_BASIS = re.compile(r"递|交|握|端|放|拿|接|藏|喝|碰|读|握持|同框|同时|同桌|分用|归属|主人|家用|共用|专用|套|形状|大小|尺寸|材质|纹|釉|口沿|缺口|手柄|颜色|年代|相认|辨认|特写|hand|cup|size|material", re.I)
FIXTURE_BASIS = re.compile(r"位置|方位|跨场|墙|门|窗|过道|开灯|关灯|明暗|开合|按|手边|够到|够得着|遮挡|识别|操作|景深|近景|特写|清晰|焦点|switch|wall|position", re.I)
KEEP_SINGLE = re.compile(
    r"辨|认出|识别|读|数字|文字|字样|字迹|标记|刻痕|图案|证据|物证|证物|线索|伏笔|焦点|特写|"
    r"交接|转交|递给|递到|收回|交还|物主|归属|区分|分属|同框|同桌|分别|数量|连续|连戏|跨[场集镜]|"
    r"前后|变化|状态|破损|露出|遮挡|尺寸|缺口|位置|方位|操作|开合|触发|结局|反转|后果|"
    r"read|evidence|identify|continuity|transfer|distinguish|close.up|state", re.I)


def shot_context(storyboard):
    """Read physical shots, excluding card rosters, declarations, prefixes and textual blocking."""
    uses, settings, shots = defaultdict(dict), defaultdict(set), defaultdict(list)
    scene = None
    roster, bound = [], None
    for line in storyboard.splitlines():
        if match := SCENE.fullmatch(line):
            scene = match[1].replace("－", "-")
            roster, bound = [], None
        elif scene and line.startswith(("场景：", "场景:")):
            names = re.split(r"[、，,]", line[3:])
            roster = [name.strip().removeprefix("场景-").removesuffix("SC") + "SC" for name in names if name.strip()]
        elif re.fullmatch(r"片段\s*\d+", line.strip()):
            bound = None
        elif declaration := re.fullmatch(r"[^@\[\]]+是@\[([^\[\]]+SC)\]。", line.strip()):
            bound = declaration[1]
        elif scene and (shot := SHOT.match(line)):
            body = line[shot.end():]
            visible = SPOKEN.sub(lambda m: " " * len(m[0]), body)
            physical_scene = bound if bound in roster else None
            if not bound and len(roster) == 1:
                physical_scene = roster[0]  # Legacy board with a single scene and no binding row.
            for hit in HANDLE.finditer(visible):
                ref = hit[1]
                if ref.endswith("PR"):
                    # A fixture can be absorbed only into its actual shot location.
                    settings[scene, ref].add(physical_scene)
                # Limit action evidence to the target mention, excluding other tagged
                # props and roles. Preserve separate appearances within the same scene.
                start = max(visible.rfind(sep, 0, hit.start()) for sep in "，。；：") + 1
                stop = re.search(r"[，。；：]", visible[hit.end():])
                stop = hit.end() + stop.start() if stop else len(visible)
                own = HANDLE.sub("", visible[start:stop]).strip()
                if own:
                    shots[ref].append(own)
                if ref.endswith("PR") and (family := HOUSEHOLD.search(ref[:-2])):
                    # A shot may focus on an object before its later tagged mention.
                    end = family[1]
                    focus = re.search(r"(?:特写|读出|读清)(?:这[只个张把])?" + re.escape(end), visible)
                    same_family = {other for other in HANDLE.findall(visible) if other.endswith(end + "PR")}
                    if focus and same_family == {ref}:
                        shots[ref].append(focus[0])
                if scene not in uses[ref]:
                    # Keep the actual clause containing this handle; avoid another actor's action.
                    start = visible.rfind("。", 0, hit.start()) + 1
                    stop = visible.find("。", hit.end())
                    uses[ref][scene] = HANDLE.sub("", body[start:stop if stop >= 0 else None]).strip()
    return uses, settings, shots


def character_excerpt(row):
    prompt = row.get("prompt", "")
    subject = re.split(r"图中主体为[^。]+。", prompt, maxsplit=1)
    if len(subject) > 1:
        return subject[1].partition("。")[0].strip()
    # Historic boards put image layout before the actual casting paragraph.
    for clause in re.split(r"[。；;\n]", prompt):
        if re.search(r"\d{1,3}岁|母亲辈|中年女性|女主|男主|长者", clause) and "每格" not in clause:
            return clause.strip()
    return row.get("wardrobe_signature") or prompt.strip()


def is_lead(row):
    tier = str(row.get("role_tier") or "").strip()
    if tier:
        return bool(LEAD.fullmatch(tier))
    # Legacy design prose can explicitly call the subject a lead. Mentions such
    # as “照顾女主” or “女主的邻居” never confer that role on another identity.
    for clause in re.split(r"[，。；,;\n]", character_excerpt(row)):
        if SUBJECT_LEAD.search(clause) and not re.search(r"陪|替|与|照顾|遇到|守着|看向|看着|模仿|参照|参考|对照|避免|区别|衬托", clause):
            return True
    return False


def source_clues(cast):
    """Positive source claims about the registered subject, with a recoverable witness."""
    result, lead_proof, roles = defaultdict(list), {}, defaultdict(list)
    alias_owners = defaultdict(set)
    for person in cast.get("identities", []):
        for alias in person.get("aliases", []):
            if isinstance(alias, str) and alias:
                alias_owners[alias].add(person["id"])
    aliases = defaultdict(list)
    for name, owners in alias_owners.items():
        if len(owners) == 1:
            aliases[next(iter(owners))].append(name)
    patterns = {}
    for source in cast.get("sources", []):
        person = source.get("id")
        if not person or source.get("kind") not in {"visible", "mention"}:
            continue
        quote = source.get("quote", "")
        if len(result[person]) >= 3 and len(roles[person]) >= 2 and person in lead_proof:
            continue
        if person not in patterns:
            names = sorted(set([person, *aliases[person]]), key=len, reverse=True)
            name = "(?:" + "|".join(map(re.escape, names)) + ")"
            subject = name + r"(?:[（(，、：:\s]*(?:是(?:一[位名个])?|今年|当年|年约|已|才|只有|看上去|约莫|约)?\s*)"
            patterns[person] = (re.compile(subject + AGE_TERM),
                                re.compile(r"(?:[，。；△\s]|^)(?:一[位名个])?" + AGE_TERM + name),
                                re.compile(subject + KIN_TERM + r"(?:辈|身份|角色|[）)，。；\s]|$)"),
                                re.compile(subject + ROLE_TERM + r"(?:[）)，。；\s]|$)|" + ROLE_TERM + r"[为是：:\s]*" + name + r"(?=[，、。；：:\s）)]|$)"))
        age, preposed, kin, lead = patterns[person]
        names = [person, *aliases[person]]
        for clause in re.split(r"[。；！!]", quote):
            clause = clause.strip()
            if not clause:
                continue
            # A follow-up question in the same source line does not negate a preceding
            # explicit self-introduction. Never offer an interrogative as age evidence.
            if re.search(r"[？?]", clause):
                clause = re.sub(r"(?:^|[，,])[^，,]*[？?].*$", "", clause).strip()
            if not clause or re.search(r"[？?]|是否|如果|假如|要是|听说|装作|扮成|误认", clause):
                continue
            match = re.match(r"([^：:]{1,26})[：:]\s*(.*)", clause)
            speaker, content = (re.sub(r"[（(].*","",match[1]), match[2]) if match else ("",clause)
            # Positive self-report only. “我女儿今年十岁” and “我像中年人”
            # do not predicate an age of the speaker.
            own_report = speaker in names and re.search(
                r"(?:^|[，,])我(?:本人)?(?:今年|当年|已经|刚满|才|只有|是(?:一[名个位])?|已)?"
                + AGE_TERM + r"(?!时|那年|那会儿|的时候)", content)
            kind = None
            if lead.search(content) and (not speaker or speaker in {"人物", "角色", "演员", "角色设定", "人物小传"}):
                lead_proof.setdefault(person, dict(scene=source.get("scene"), line=source.get("line"), quote=quote))
            if re.search(r"(?:我|本人)(?:当时|那时|彼时)|岁(?:时|那年|那会儿|的时候)", content):
                continue
            if own_report or age.search(content) or preposed.search(content):
                kind = "本人年龄表述"
            # Keep occupation and relationship as context rather than treating them
            # as proof of adulthood or even as an age estimate.
            own_job = speaker in names and re.search(r"(?:^|[，,])我是[^，,。？?]{0,16}" + JOB_TERM + r"(?:$|[，,])", content)
            introduce = any(re.search(r"(?:这位是|介绍一下)[^，,]{0,22}" + JOB_TERM + r"[，,]\s*" + re.escape(n), content) for n in names)
            self_kin = any(n in {"师娘", "母亲", "妈妈", "爸爸", "父亲", "奶奶", "爷爷"} and
                           re.search(r"(?:^|[，,△])" + re.escape(n) + r"(?:让|把|将|替|在|说|伸手|拉|站)", content)
                           for n in aliases[person])
            if (own_job or introduce or self_kin or kin.search(content)) and len(roles[person]) < 2:
                example = dict(kind="本人身份或职业", source_kind=source["kind"], scene=source.get("scene"), line=source.get("line"), quote=quote)
                if example not in roles[person]:
                    roles[person].append(example)
            if kind and len(result[person]) < 3 and not any(x["quote"] == quote for x in result[person]):
                result[person].append(dict(kind=kind, source_kind=source["kind"], scene=source.get("scene"), line=source.get("line"), quote=quote))
    return result, roles, lead_proof


GENERIC_DESIGN_TERMS = {"服装", "衣装", "着装", "衣服", "衣着", "妆发", "发型", "眼睛", "脸部", "面容",
                        "皮肤", "肤色", "轮廓", "身形", "体形", "体型", "体态", "上衣", "裤子", "鞋子", "style"}


def refers_to_design(reason, item):
    """Bind the justification to a real physical or wardrobe detail in this person's design."""
    design = " ".join(item["design_evidence"])
    for match in VISIBLE_DESIGN.finditer(reason):
        start, end = match.span()
        for left, right in ((start, end), (start - 1, end), (start, end + 1)):
            if left >= 0 and right <= len(reason):
                token = reason[left:right]
                if len(token) >= 2 and token.isalnum() and token not in GENERIC_DESIGN_TERMS and token in design:
                    return True
    return False


def review_singletons(queue, storyboard, cast, protected, reuse_candidates):
    """Supersede the V11 family-only comparison with shot-level decisions."""
    from prop_economy import prop_economy

    inventory = prop_economy(queue, storyboard, cast)
    rows = {r["reference"]: r for r in queue}
    mapped = {item["reference"]: item for item in inventory["items"]}
    # Existing non-PR review and legacy schemas are independent of this pass.
    # Preserve V11 same-scene sharing leads for recurring cups, seats, etc.
    # They can share an existing PR even when a physical image is necessary.
    protected[:] = [p for p in protected if p["reference"] not in mapped]
    reuse_candidates[:] = [p for p in reuse_candidates
                           if mapped[p["reference"]]["shots"] > 1 and not mapped[p["reference"]]["dependencies"]]
    recurring = {item["reference"] for item in reuse_candidates}
    for ref, item in mapped.items():
        row = rows[ref]
        if ref in recurring:
            continue
        if item["action"] == "independent":
            protected.append(dict(reference=ref, reason=item["reason"], episodes=row.get("episodes"),
                                  required_for_episodes=row.get("required_for_episodes"), scenes=item["scenes"]))
        elif item["singleton"]:
            # Bind retained exceptions to the actual shot, choice and design.
            raw = json.dumps([item, row.get("prompt")], sort_keys=True, ensure_ascii=False)
            revision = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
            reuse_candidates.append({
                "id": f"prop_necessity/{ref}/{revision}", "reference": ref, "code": "prop_necessity",
                "scenes": item["scenes"], "coordinates": item["coordinates"], "alternatives": item["alternatives"],
                "recommendation": item["action"], "reason": item["reason"], "evidence": item["evidence"],
            })
    return inventory


def review_asset_plan(queue, config, storyboard, *, cast=None, v240: bool = True, v260: bool = False):
    """For freeze/verify, queue_rows already validated direct episodes and transitive requirements."""
    from check_base_image_prompts import age_bounds, is_single_character

    uses, scene_assets, local_actions = shot_context(storyboard)
    parents = {dep for row in queue for dep in row.get("depends_on", [])}
    rows = {r["reference"]: r for r in queue}
    actions = defaultdict(list)
    for action in (cast or {}).get("action_bindings", []):
        if action.get("kind") == "visible" and action.get("ref") in rows:
            actions[action["ref"]].extend(s["beat"] for s in action.get("shots", []) if s.get("beat"))
    source_examples, role_examples, source_leads = source_clues(cast or {})
    cast_roles = {p["id"]: p.get("role_tier") for p in (cast or {}).get("identities", [])}
    frequencies, shot_counts = Counter(), Counter()
    kind_counts = Counter()
    reasons, identities, household = defaultdict(set), defaultdict(list), defaultdict(list)
    for ref, row in rows.items():
        kind = ref[-2:]
        kind_counts[kind] += 1
        shot_episodes = {s.split("-")[0] for s in uses.get(ref, {})}
        shot_counts["shot_bound_le1"] += len(shot_episodes) <= 1
        shot_counts["shot_bound_zero"] += not shot_episodes
        if kind == "PR" and (family := HOUSEHOLD.search(ref[:-2])):
            if not DISTINCT_STATE.search(ref[:-2]):
                fam_key = FAMILY_BY_ENDING[family[1]]
                if not v240 and fam_key == "盖杯":
                    fam_key = "茶杯"
                household[fam_key].append(ref)
        if (kind == "CH" and row.get("sub_type") not in {"group", "extras", "animal"} and
                is_single_character(ref, kind=row.get("asset_kind"), board_layout=row.get("board_layout"))):
            person = row.get("story_character_id") or row.get("identity_id") or ref
            identity = row.get("identity_id") or person
            identities[(person, identity)].append(row)
            reason = str(row.get("figure_profile_reason") or "").strip()
            if reason:
                reasons[reason].add(person)

    protected, reuse_candidates = [], []
    for ref, row in rows.items():
        direct = row.get("episodes")
        required = row.get("required_for_episodes")
        # Old/partial batches can lack either field. Unknown frequency is never a singleton.
        if isinstance(direct, list):
            frequencies["direct_le1"] += len(direct) <= 1
            frequencies["direct_zero"] += not direct
        else:
            frequencies["direct_unknown"] += 1
        if not isinstance(required, list):
            frequencies["required_unknown"] += 1
            continue
        frequencies["required_le1"] += len(required) <= 1
        if not isinstance(direct, list) or len(direct) > 1:
            continue
        locations = sorted(uses.get(ref, {}))
        evidence = list(dict.fromkeys(actions[ref] + list(uses.get(ref, {}).values())))
        protection = None
        if ref in parents:
            protection = "母版或其他资产的直接依赖"
        elif len(required) > 1:
            protection = "依赖闭包覆盖多集"
        elif len(locations) > 1:
            protection = "同一资产的镜内绑定跨场"
        elif ref.endswith("PR") and DISTINCT_STATE.search(ref[:-2]):
            protection = "名称指定剧情用途或专属可视状态"
        elif any(PLOT.search(x) or SHOT_PROP_EVENT.search(x) for x in actions[ref] + local_actions[ref]):
            protection = "同物动作涉及交接、读数或连续状态"
        elif ref.endswith("PR") and (family := HOUSEHOLD.search(ref[:-2])):
            family_name = family[1]
            if any(re.search(r"(?:特写|读清|读出)(?:镜头[里中]|画面里)?(?:这[只个张把])?"
                             + re.escape(family_name), line) for line in local_actions[ref]):
                protection = "本场明确特写或读取这个物件"
        if protection:
            protected.append({"reference": ref, "reason": protection, "episodes": direct,
                              "required_for_episodes": required, "scenes": locations})
            continue
        if ref[-2:] != "PR" or len(locations) != 1 or not evidence:
            continue
        stem = ref[:-2]
        scene = locations[0]
        settings = scene_assets[scene, ref]
        physical_scene = next(iter(settings)) if len(settings) == 1 else None
        if FIXTURE.search(stem):
            code = "scene_fixture"
            alternatives = [physical_scene] if physical_scene in rows else []
        elif family := HOUSEHOLD.search(stem):
            code = "existing_prop"
            fam_key = FAMILY_BY_ENDING[family[1]]
            if not v240 and fam_key == "盖杯":
                fam_key = "茶杯"
            own_house = HOUSE_OWNER_PREFIX.match(stem) if v240 else None
            alternatives = [
                r for r in household[fam_key]
                if r != ref and not (
                    own_house and (other_house := HOUSE_OWNER_PREFIX.match(r[:-2]))
                    and own_house[1] != other_house[1]
                )
            ]
            if not alternatives and SCENE_DRESSING.search(family[1]) and any(
                    STATIC.search(x) for x in list(uses[ref].values()) + actions[ref]):
                term = DRESSING_TERM[FAMILY_BY_ENDING[family[1]]]
                alternatives = ([physical_scene] if physical_scene in rows and
                                term in rows[physical_scene].get("prompt", "") else [])
                code = "scene_fixture"
        else:
            continue
        if alternatives:
            reuse_candidates.append({"id": code + "/" + ref, "reference": ref, "code": code,
                                    "scenes": locations, "alternatives": sorted(alternatives),
                                    "evidence": evidence})

    casting = []
    unknown_count = 0
    scope = config.get("episodes") or []
    first = min(scope) if scope else min((n for r in rows.values() for n in r.get("episodes", [])), default=None)
    first_scene_prefix = f"{first}-"
    has_storyboard = bool(storyboard and not storyboard.isspace())
    for (person, identity), states in identities.items():
        first_states = [r for r in states if first is not None and first in r.get("episodes", [])
                        and (not has_storyboard or any(s.startswith(first_scene_prefix) for s in uses.get(r["reference"], {})))]
        lead_states = [r for r in states if is_lead(r)]
        source_lead = source_leads.get(person)
        registered_lead = LEAD.fullmatch(str(cast_roles.get(person) or "").strip()) is not None
        appearance_episodes = {int(scene.split("-")[0]) for r in states for scene in uses[r["reference"]]}
        recurring = len(appearance_episodes) >= max(3, (len(scope) + 4) // 5)
        shared = [r for r in states if len(reasons.get(str(r.get("figure_profile_reason", "")).strip(), ())) > 1]
        # Numerous costumes with exactly the same rationale across different people can hide an
        # unreviewed recurring character even in older projects with no lead metadata.
        unknown = [r for r in states if not age_bounds(r.get("age")) and
                   str(r.get("age_stage") or "unknown").strip().lower() in {"unknown", "未知", "不详"}]
        unknown_count += len(unknown)
        if not (first_states or lead_states or source_lead or registered_lead or recurring or (len(states) >= 3 and shared)):
            continue
        missing = [r for r in states if not str(r.get("figure_profile_reason") or "").strip()]
        if not (unknown or missing or shared):
            continue
        focus = lead_states or first_states or states
        state_refs = {s["reference"] for s in states}
        master = next((r for r in [*focus, *states] if state_refs.isdisjoint(r.get("depends_on", []))), focus[0])
        ref = master["reference"]
        design = list(dict.fromkeys(text for r in (master, *states)
                                    for text in (character_excerpt(r), r.get("wardrobe_signature")) if text))
        template_reasons = {str(r.get("figure_profile_reason", "")).strip() for r in shared
                            if len(reasons[str(r.get("figure_profile_reason", "")).strip()]) >= 3}
        casting.append({"id": "casting/" + ref, "reference": ref, "code": "casting", "person": person,
                        "identity": identity, "state_count": len(states), "opening_cast": bool(first_states),
                        "declared_lead": bool(lead_states or registered_lead or source_lead),
                        "source_lead": source_lead, "visible_episodes": len(appearance_episodes),
                        "recurring_focus": recurring, "unknown_age_states": len(unknown),
                        "shared_reason_states": len(shared), "missing_reason_states": len(missing),
                        "source_examples": source_examples[person], "role_examples": role_examples[person],
                        "repeated_design_reasons": sorted(template_reasons),
                        "design_evidence": design, "evidence": list(dict.fromkeys(
                            design + list(uses.get(ref, {}).values())[:2] + [s["quote"] for s in source_examples[person] + role_examples[person]]))})
    extra = {}
    if v260:
        extra["prop_economy"] = review_singletons(queue, storyboard, cast, protected, reuse_candidates)
    return {**extra, "frequency": {"planned": len(rows), "by_kind": dict(sorted(kind_counts.items())),
                          **shot_counts,
                          "single_character_states": sum(map(len, identities.values())),
                          "unknown_age_states": unknown_count,
                          "story_identities": len({p for p, _ in identities}),
                          "casting_masters": len(identities),
                          **{k: frequencies[k] for k in ("direct_le1", "required_le1", "direct_zero",
                                                         "direct_unknown", "required_unknown")},
                          "actual_generations": None, "actual_credits": None},
            "protected": protected, "reuse_candidates": reuse_candidates, "casting_reviews": casting}


def validate_asset_plan_review(plan, decisions):
    """Validate targeted editorial sign-off; queues actually changed are reviewed after rebuilding."""
    pending = {r["id"]: r for r in plan["reuse_candidates"] + plan["casting_reviews"]}
    if not isinstance(decisions, list):
        raise ValueError("asset_plan_review 应为选角与资产预审的观察列表")
    templates = defaultdict(set)
    for item in plan["casting_reviews"]:
        for reason in item.get("repeated_design_reasons", []):
            templates[reason].add(item["person"])
    for people in templates.values():
        if len(people) >= 3:
            raise ValueError(f"三个以上重点人物的批次造型理由相同，先修改导演登记与批次，再核各自的实际选角：{sorted(people)}")
    signed_cast_reasons = defaultdict(set)
    retained_reasons = set()
    for row in decisions:
        if not isinstance(row, dict):
            raise ValueError("资产预审记录须含 ids、witness、excerpt、reason")
        ids = row.get("ids")
        if (not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i in pending for i in ids)
                or len(set(ids)) != len(ids) or len({pending[i]["code"] for i in ids}) != 1):
            raise ValueError(f"资产预审存在过期、重复或不同类别的选项 {ids}")
        witness, excerpt, reason = row.get("witness"), row.get("excerpt"), row.get("reason")
        if witness not in ids or not isinstance(excerpt, str) or not excerpt.strip():
            raise ValueError("资产预审须指向当项，摘录可见动作或当前人物的实际造型")
        item = pending[witness]
        if item["code"] == "casting" and len(ids) != 1:
            raise ValueError("重点选角逐身份母版说明，同一人的衣装状态已自动汇总")
        if item["code"] != "casting" and any(
                (pending[key]["scenes"], pending[key]["alternatives"]) != (item["scenes"], item["alternatives"])
                for key in ids):
            raise ValueError("道具仅可将同场且有相同备选的物件合并审看")
        min_chars = 1 if item["code"] == "prop_necessity" and not any(
            sum(c.isalnum() for c in e) >= 2 for e in item["evidence"]) else 2
        if not any(excerpt.strip() in e for e in item["evidence"]) or sum(c.isalnum() for c in excerpt) < min_chars:
            raise ValueError(f"摘句不属于这项的真实镜头、动作或造型 {witness}")
        if not isinstance(reason, str) or reason.strip() == excerpt.strip():
            raise ValueError(f"对着摘句说明本项的取舍 {witness}")
        if item["code"] == "casting":
            if not AGE_BASIS.search(reason) or not refers_to_design(reason, item):
                raise ValueError(f"说明本人可证年龄阶段或不详边界，结合身份说明实际造型选择 {witness}")
            key = re.sub(r"[\W_]+", "", reason).casefold()
            signed_cast_reasons[key].add(item["person"])
            if len(signed_cast_reasons[key]) >= 3:
                raise ValueError(f"三个不同人物共用同一句选角签收，逐人说明本人的实际造型与来源 {witness}")
        elif item["code"] == "prop_necessity":
            signature = re.sub(r"[\W_]+", "", reason).casefold()
            if len(ids) != 1 or not KEEP_SINGLE.search(reason) or reason.strip() == item["reason"]:
                raise ValueError(f"单镜独立道具逐件说明观众须辨认的细节、操作或剧情后果，拟合并项先改镜文与队列 {witness}")
            if signature in retained_reasons:
                raise ValueError(f"单镜独立道具复用了同一句理由，请对照每个镜头分别核实 {witness}")
            retained_reasons.add(signature)
        elif not (FIXTURE_BASIS if item["code"] == "scene_fixture" else PROP_BASIS).search(reason):
            raise ValueError(f"说明本场固定位置、操作、物件归属、可辨差异或实际取景的取舍 {witness}")
        for key in ids:
            del pending[key]
    if pending:
        raise ValueError(f"尚有待复核的资产与选角观察 {list(pending)[:8]}，预览现行队列后登记独审观察")
    return decisions
