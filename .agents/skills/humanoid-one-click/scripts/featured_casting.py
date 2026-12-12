"""Reconcile preproduction casting choices with the states actually sent for image generation."""
import re
from collections import defaultdict
from functools import lru_cache

from check_base_image_prompts import PROTECTED_PROFILES, PROTECTED_STAGES, SELECTED, age_bounds, is_single_character, subject_evidence

FEMALE_ROLE = re.compile(r"女主|女一号|女二号|女配|女性|女子|姑娘|女士|female", re.I)
FEMALE_LEAD = re.compile(r"^(?:(?:双|第[一二三])?女主(?:角)?|女[一二三]号|female_lead)$", re.I)
UNINFORMATIVE = {"无", "没有", "无适用", "通过", "默认", "自然", "生活写实", "写实", "自然体态", "general", "project"}
AGE_NUM = r"(?:\d{1,3}|[一二三四五六七八九零〇十两]{1,4})"
DIRECT_AGE = re.compile(r"^(?:[（(，,:：、\s]*(?:(?:女一号|女主角?|男主角?|[男女]性?)[，,、：:\s]+)?(?:是(?:一位|一名)?|已是|今年|现年|当年|年约|约|才|已)?\s*)"
                        + rf"(?:(?P<lo>{AGE_NUM})(?:\s*岁?\s*[-～~–—至到]\s*(?P<hi>{AGE_NUM}))?\s*(?:周岁|岁)|(?P<adult>已经成年|已成年|成年人|成年女性|成年女子|成年))")


def require(test, message):
    if not test:
        raise ValueError(message)


def age_number(token):
    if token.isdecimal():
        return int(token)
    digits = "零一二三四五六七八九"
    token = token.replace("两", "二").replace("〇", "零")
    if token.count("十") == 1:
        left, right = token.split("十", 1)
        if (not left or len(left) == 1 and left in digits) and (not right or len(right) == 1 and right in digits):
            return (digits.index(left) if left else 1) * 10 + (digits.index(right) if right else 0)
    if all(c in digits for c in token):
        return int("".join(str(digits.index(c)) for c in token))
    return None


def age_witness(quote, aliases):
    """Read role-age assertions about this subject only, including a plain self-report."""
    names = "|".join(re.escape(n) for n in sorted(aliases, key=len, reverse=True) if n)
    if not names:
        return None
    for clause in re.split(r"[。；！\n]", quote):
        if re.search(r"[？?]|如果|假如|误认|装作|扮成", clause):
            continue
        speaker = re.match(r"^[△\s]*(" + names + r")(?:[（(][^）)]*[）)])?\s*[：:]\s*", clause)
        if speaker:
            speech = clause[speaker.end():]
            tails = [speech[m.end():] for m in re.finditer(r"(?:^|[，,])\s*(?:我|本人)", speech)]
            tails.append(speech)  # character card written as “姓名：26岁，……”
        else:
            preposed = re.search(rf"(?P<num>{AGE_NUM})岁(?:的)?(?:成年)?(?:女主角?|女性|女子)?(?:{names})", clause)
            if preposed and not re.search(r"那年|当年|回忆|那时|当时", clause[:preposed.start()]):
                number = age_number(preposed["num"])
                if number is not None:
                    return number, number
            tails = [clause[m.end():] for m in re.finditer(names, clause)]
        for tail in tails:
            hit = DIRECT_AGE.match(tail)
            if not hit or re.match(r"时|那年|以前|的(?:妹妹|姐姐|弟弟|哥哥|女儿|儿子|顾客)|[？?]", tail[hit.end():]):
                continue
            if hit["adult"]:
                return "adult"
            low, high = age_number(hit["lo"]), age_number(hit["hi"] or hit["lo"])
            if low is not None and high is not None:
                return low, high
    return None


def substantive(text):
    return isinstance(text, str) and text.strip().rstrip("。").lower() not in UNINFORMATIVE | {""}


def generic_choice(reason):
    if not substantive(reason):
        return True
    # Removing the stock house style must leave a reason about this role.
    residue = re.sub(r"(?:本次|本项目|本剧|全剧|所有|全体|全部|统一|一律|均|全员|角色|人物|该|无适用人选|"
                     r"未选中|一概|生活写实|当代乡村|年代写实|乡村|写实|审美|风格|所以|因此|故|选择|"
                     r"按照?|采用|保留|自然(?:身形|体态|造型|比例)?|造型|年龄取原文可证阶段|[\W_])+",
                     "", reason)
    return not residue


def source_cast_labels(quote, aliases):
    """Recognise subject labels from cast cards, without classifying the speaker by a person mentioned."""
    label = rf"(?:女主角?|女[一二三]号|女配角?|女性|女子|女青年|[男女]|{AGE_NUM}岁|成年女性|成年)"
    names = "|".join(map(re.escape, sorted(aliases, key=len, reverse=True)))
    if not names:
        return ""
    after = re.search(rf"(?:{names})(?:是)?(?P<labels>(?:[\s，,：（(、]*{label})+)(?=[\s，,。；：:、）)]|$)", quote)
    if after:
        return after["labels"]
    before = re.search(rf"(?:^|[△\s，,（(：:])(?P<labels>女主角?|女[一二三]号|成年女性|女性|女子|女青年)(?:是|为|[：:\s])*?(?:{names})(?=[\s，,。；：:、）)]|$)", quote)
    return before["labels"] if before else ""


def check_all_identity_masters(queue):
    """At freeze time, require every multi-state single character (not only adult_glamour_female)
    at the same age/identity to converge via depends_on to one common identity master CH."""
    singles = {
        r["reference"]: r for r in queue
        if isinstance(r, dict) and isinstance(r.get("reference"), str) and r["reference"].endswith("CH")
        and is_single_character(r["reference"], kind=r.get("asset_kind"), board_layout=r.get("board_layout"))
    }
    groups = defaultdict(list)
    for ref, row in singles.items():
        if row.get("identity_split_reason"):
            continue
        person = row.get("story_character_id") or row.get("identity_id")
        identity = row.get("identity_id") or person
        if isinstance(person, str) and person.strip():
            groups[person.strip(), str(identity).strip()].append(ref)

    for (person, identity), refs in groups.items():
        if len(refs) < 2:
            continue
        bounds = {ref: age_bounds(singles[ref].get("age")) for ref in refs}
        stages = {ref: str(singles[ref].get("age_stage") or "").strip().lower() for ref in refs}

        def compatible_age(a, b):
            if bounds[a] and bounds[b]:
                return bounds[a][0] <= bounds[b][1] and bounds[b][0] <= bounds[a][1]
            if bounds[a] or bounds[b]:
                return False
            return not (stages[a] and stages[b] and stages[a] != stages[b])

        @lru_cache(maxsize=None)
        def roots(ref):
            parents = [p for p in (singles[ref].get("depends_on") or []) if p in bounds and compatible_age(ref, p)]
            return frozenset().union(*(roots(p) for p in parents)) if parents else frozenset([ref])

        for i, ref in enumerate(refs):
            root = roots(ref)
            require(
                len(root) == 1 and all(root == roots(other) for other in refs[:i] if compatible_age(ref, other)),
                f"{ref} 同一人物身份（{person}/{identity}）同龄的多个状态缺少共同锁脸母版 depends_on；"
                "请保留唯一根母版并在其余换装状态填 depends_on 指向该母版，防止换装变脸",
            )


def check_body_masters(singles, decisions_by_ref):
    # Scene/prop, a different age and another person's face do not convey this body.
    groups = defaultdict(list)
    for ref, profile in decisions_by_ref.items():
        if profile == SELECTED:
            row = singles[ref]
            groups[row["story_character_id"], row["identity_id"]].append(ref)
    for refs in groups.values():
        bounds = {ref: age_bounds(singles[ref]["age"]) for ref in refs}

        def same_age(a, b):
            return bounds[a][0] <= bounds[b][1] and bounds[b][0] <= bounds[a][1]

        @lru_cache(maxsize=None)
        def roots(ref):
            # queue_rows has already validated the dependency DAG.
            parents = [p for p in singles[ref].get("depends_on", []) if p in bounds and same_age(ref, p)]
            return frozenset().union(*(roots(p) for p in parents)) if parents else frozenset([ref])

        for i, ref in enumerate(refs):
            root = roots(ref)
            require(len(root) == 1 and all(root == roots(other) for other in refs[:i] if same_age(ref, other)),
                    f"{ref} 同一人同龄的多个选定造型必须通过 depends_on 追到共同的已选身形母版")


def validate_featured_casting(config, queue, cast):
    if config["asset_medium"] != "live_action":
        return
    plan = config.get("featured_casting")
    require(isinstance(plan, dict) and isinstance(plan.get("decisions"), list),
            "从导演开工预审补入 featured_casting。生活写实与年代偶像风均须逐人确定重点选角。")
    decisions = plan["decisions"]
    if not decisions:
        require(not generic_choice(plan.get("empty_reason")), "本范围无重点女性选角时，注明实际登场人物或剧情依据 empty_reason。")
    singles = {r["reference"]: r for r in queue if r["reference"].endswith("CH") and
               is_single_character(r["reference"], kind=r.get("asset_kind"), board_layout=r.get("board_layout"))}
    identities = {p["id"]: p for p in cast["identities"]}
    sources = {(row["id"], row["line"]): row for row in cast["sources"]}
    decisions_by_ref = {}
    selected_ids = defaultdict(set)
    for item in decisions:
        refs = item.get("references") if isinstance(item, dict) else None
        require(isinstance(refs, list) and refs and all(isinstance(ref, str) and ref in singles for ref in refs),
                "预审 references 须列本次三库中确切的单人 CH 状态")
        require(len(set(refs)) == len(refs) and not decisions_by_ref.keys() & set(refs), "预审重复登记 CH 状态")
        profile = item.get("figure_profile")
        require(profile in ("general", SELECTED) and not generic_choice(item.get("reason")),
                f"{refs[0]} 缺少导演明确的逐人造型选择及剧情/场合理由")
        owners = {singles[ref].get("story_character_id") for ref in refs}
        require(len(owners) == 1 and next(iter(owners)) in identities, f"{refs[0]} 预审行须对应同一位有原场登记的人物")
        person = next(iter(owners))
        for ref in refs:
            row = singles[ref]
            actual = row.get("figure_profile") or "general"
            matches = actual == SELECTED if profile == SELECTED else actual != SELECTED
            require(matches, f"{ref} 预审选型 {profile} 与三库实际状态 {actual} 冲突")
            decisions_by_ref[ref] = profile
        if profile != SELECTED:
            continue
        line = item.get("source_line")
        source = sources.get((person, line)) if type(line) is int else None
        require(source is not None, f"{refs[0]} 须引用本人原文台账中的 source_line")
        origin = item.get("age_origin")
        require(origin in ("script", "casting"), f"{refs[0]} 注明 age_origin 为原作 script 或已定选角 casting")
        mentioned = age_witness(source["quote"], identities[person]["aliases"])
        confirmed = item.get("adult_role_confirmation")
        explicit_role = (isinstance(confirmed, str) and
                         any(name in confirmed for name in identities[person]["aliases"]) and
                         re.search(r"(?:角色|剧情|故事|人物)[^。；]{0,24}(?<!未)成年", confirmed) and
                         not re.search(r"未成年|未确认|不确定|假设|可能|演员", confirmed))
        if isinstance(mentioned, tuple):
            require(mentioned[0] >= 18, f"{refs[0]} 引用的角色年龄未成年")
        else:
            require(origin == "casting" and (mentioned == "adult" or explicit_role),
                    f"{refs[0]} 先确认故事角色成年。职业、恋爱或演员年龄不能代替本人依据；若预审已明确角色成年，记录 adult_role_confirmation。")
        for ref in refs:
            row = singles[ref]
            bounds = age_bounds(row.get("age"))
            require(bounds and 18 <= bounds[0] <= bounds[1] <= 39, f"{ref} 缺少已确认的18–39岁本人当前年龄或范围")
            if isinstance(mentioned, tuple):
                require(mentioned[0] <= bounds[0] <= bounds[1] <= mentioned[1],
                        f"{ref} 当前年龄/选角范围与所引角色原文冲突")
            require(row.get("identity_id"), f"{ref} 没有可接续的身份母版")
            selected_ids[person, row["identity_id"]].add(bounds)
    source_labels, source_ages = defaultdict(set), defaultdict(list)
    for (person, _), row in sources.items():
        info = identities.get(person, {})
        aliases = info.get("aliases", [])
        labels = source_cast_labels(row["quote"], aliases)
        if labels:
            source_labels[person].add(labels)
            age = age_witness(row["quote"], aliases)
            if age is not None:
                source_ages[person].append(age)
    opening = min(config["episodes"])
    for ref, row in singles.items():
        person = row.get("story_character_id")
        info = identities.get(person, {})
        tier = str(row.get("role_tier") or info.get("role_tier") or "")
        _, roles = subject_evidence(ref, row["prompt"])
        female = str(info.get("gender", "")).lower() in {"female", "woman", "女", "女性"} or any(FEMALE_ROLE.search(role) for role in roles)
        labels = " ".join(source_labels[person])
        female = female or "女" in labels
        direct = row.get("episodes", [])
        bounds = age_bounds(row.get("age"))
        protected = (row.get("figure_profile") in PROTECTED_PROFILES or row.get("age_stage") in PROTECTED_STAGES
                     or bounds and (bounds[1] < 18 or bounds[0] > 39))
        known_ages = source_ages[person]
        if not bounds and known_ages and all(isinstance(age, tuple) and age[1] < 18 for age in known_ages):
            protected = True
        focus = not protected and (FEMALE_LEAD.fullmatch(tier) or re.search(r"女主|女[一二三]号", labels)
                                   or female and (opening in direct or tier in {"lead", "main", "主角", "主要角色"}))
        if row.get("figure_profile") == SELECTED or focus:
            require(ref in decisions_by_ref, f"{ref} 漏列导演重点选角或首集出场女性，须明确选型或保留自然造型的本人依据")
        selected_ages = selected_ids.get((person, row.get("identity_id")))
        parent_selected = any(decisions_by_ref.get(parent) == SELECTED for parent in row.get("depends_on", []))
        if parent_selected and not bounds:
            require(ref in decisions_by_ref, f"{ref} 依赖已选母版，须核实当前年龄后在预审明确其造型")
        if selected_ages and bounds and any(lo <= bounds[1] and bounds[0] <= hi for lo, hi in selected_ages):
            require(decisions_by_ref.get(ref) == SELECTED, f"{ref} 同人同龄换装须继承预审体态并列入选定 CH 状态")
    check_body_masters(singles, decisions_by_ref)


def validate_casting_v12(config, queue, cast=None):
    """Validate casting for every human role independently of the selected figure profile.

    Only a complete queue is valid here. A selected B variant must be evaluated with its
    dependent outfit rows as a single coherent proposal before any jobs are sent.
    """
    from asset_plan_review import LEAD, source_clues
    from check_base_image_prompts import CASTING_TIERS, design_key
    from image_craft import compile_prompt

    people = {p["id"]: p for p in (cast or {}).get("identities", [])}
    explicit_leads = source_clues(cast or {})[2]
    groups = defaultdict(dict)
    identities, tiers, faces = {}, {}, {}
    external = {entry["id"] for entry in config.get("reference_assets") or []}
    for row in queue:
        ref = row["reference"]
        if not ref.endswith("CH"):
            continue
        kind, layout = row.get("asset_kind"), row.get("board_layout")
        if layout in {"animal", "group", "group_board", "group_reference", "extras"}:
            require(kind in ({"animal"} if layout == "animal" else {"group", "extras"}),
                    f"{ref} 明确登记 asset_kind，动物用 animal，群演用 extras 或 group")
        if not is_single_character(ref, kind=kind, board_layout=layout):
            require(layout != "five_view" and "casting_design" not in row,
                    f"{ref} 群演或动物不得套用个人五视图")
            continue
        compile_prompt(row, medium=config["asset_medium"])
        require("casting_design" in row, f"{ref} CASTING_DESIGN_REQUIRED V12 缺逐人设计")
        person, face = row["story_character_id"], row["identity_id"]
        require(not people or person in people, f"{ref} 出镜台账中没有该人物")
        require(set(row.get("reference_assets") or []) <= external, f"{ref} 未登记实际入模参考")
        tier = row["role_tier"]
        registered = people.get(person, {}).get("role_tier")
        if registered in CASTING_TIERS:
            require(tier == registered, f"{ref} CASTING_TIER_CONFLICT 选角层级与出镜台账冲突")
        if person in explicit_leads or LEAD.fullmatch(str(registered or "")):
            require(tier in {"lead", "main"}, f"{ref} CASTING_TIER_CONFLICT 原文主角不能降成配角")
        require(tiers.setdefault(person, tier) == tier, f"{ref} CASTING_TIER_CONFLICT 同人层级漂移")
        require(identities.setdefault(face, person) == person, f"{ref} 身份被另一人物占用")
        age = age_bounds(row.get("age")) or str(row.get("age_stage") or "unknown").strip().lower()
        require(faces.setdefault((person, age), face) == face,
                f"{ref} CASTING_IDENTITY_SPLIT 同一人同龄不得按衣装拆成不同身份")
        groups[person, face, age][ref] = row
    if groups:
        require(any(t in {"lead", "main"} for t in tiers.values()) or substantive(config.get("no_lead_reason")),
                "CASTING_NO_LEAD 须标明本剧核心人物，纯配角范围在 no_lead_reason 说明")

    duplicate = {}
    for (person, _, _), states in groups.items():
        roots = [r for r in states.values() if states.keys().isdisjoint(r.get("depends_on", []))]
        require(len(roots) == 1, f"{person} CASTING_MASTER 同人同龄须共用唯一母图")
        master = roots[0]
        hair_by_version, version_by_hair = {}, {}
        for ref, row in states.items():
            design = row["casting_design"]
            if row is not master:
                require(states.keys() & set(row.get("depends_on", [])) == {master["reference"]},
                        f"{ref} CASTING_MASTER 换装必须直接引用唯一同龄母图")
            face = design_key(design["casting"])
            require(face == design_key(master["casting_design"]["casting"]),
                    f"{ref} CASTING_FACE_DRIFT 同人同龄的稳定骨相与五官设计发生漂移")
            signature = (face, design_key(design["contrast"]))
            require(duplicate.setdefault(signature, person) == person,
                    f"{ref} CASTING_DUPLICATE_FACE 不同人物复用了相同的选角与对照说明")
            version, hair = row["hair_version"], design_key(design["hair"])
            require(hair_by_version.setdefault(version, hair) == hair,
                    f"{ref} HAIR_VERSION_DRIFT 发型变化须建版，暂时干湿状态写入 change")
            require(version_by_hair.setdefault(hair, version) == version,
                    f"{ref} HAIR_VERSION_DUPLICATE 相同发型按衣装重建了版次")
            if version != master["hair_version"]:
                require(substantive(row.get("hair_change_reason")),
                        f"{ref} HAIR_CHANGE_REASON 须登记造型改变与剧情依据")
