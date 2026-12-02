"""Triage real uses before freezing the asset queue. This report never changes the queue."""
from collections import Counter, defaultdict
import re


HANDLE = re.compile(r"@\[([^\]\n]+(?:CH|SC|PR))\]")
SPOKEN = re.compile(r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"")
SCENE = re.compile(r"^\s*(\d+[-－]\d+)\s*$")
SHOT = re.compile(r"^\s*镜头\s*\d+\s*[：:]")
FIXTURE = re.compile(r"(?:开关|插座|窗帘|门帘|挂钩|壁灯|门把手)(?:状态)?$")
HOUSEHOLD = re.compile(r"(板凳|木凳|矮凳|圆凳|待客凳|饭碗|茶碗|茶杯|盖杯|酒杯|竹筷)(?:常态|状态)?$")
PLOT = re.compile(r"递给|递到|交给|塞给|转交|交还|抢走|夺走|摔碎|打碎|撕开|撕下|拎在手|当作证|证物|读出|辨认|揭开|藏进")
LEAD = re.compile(r"(?:(?:第[一二三]|双)?[男女]主(?:角|[一二三]号)?|主角|领衔|主要角色|(?:female_|male_)?lead|protagonist|principal|main)", re.I)
SUBJECT_LEAD = re.compile(r"[男女]主(?:角)?(?=[，。；、\s]|$|[一二三]号)")
AGE_BASIS = re.compile(r"岁|龄|年纪|成年|未成年|未交代|未说明|未明示|未给|不详|不明|未知|无法确定|没有明说|未写|无从核实|长辈|母亲|父亲|祖母|外婆|奶奶|爷爷|女儿|少年|少女|青年|中年|老年|幼童|年长|age|adult|unknown", re.I)
DESIGN_BASIS = re.compile(r"衣|装|裤|鞋|裙|袖|袄|领|布|围裙|身形|体态|发|面容|脸|眉|眼|手部|肩|皮肤|肤色|职业|劳动|辨认|剪裁|写实|自然|身份|轮廓|造型|costume|style|wardrobe", re.I)
PROP_BASIS = re.compile(r"递|交|握|端|放|拿|接|藏|喝|碰|读|握持|同框|同时|同桌|分用|归属|主人|家用|共用|专用|套|形状|大小|尺寸|材质|纹|釉|口沿|缺口|手柄|颜色|年代|相认|辨认|特写|hand|cup|size|material", re.I)
FIXTURE_BASIS = re.compile(r"位置|方位|跨场|墙|门|窗|过道|开灯|关灯|明暗|开合|按|手边|够到|够得着|遮挡|识别|操作|景深|近景|特写|清晰|焦点|switch|wall|position", re.I)


def shot_context(storyboard):
    """Read physical shots, excluding card rosters, declarations, prefixes and textual blocking."""
    uses, scenes = defaultdict(dict), defaultdict(list)
    scene = None
    for line in storyboard.splitlines():
        if match := SCENE.fullmatch(line):
            scene = match[1].replace("－", "-")
        elif scene and line.startswith(("场景：", "场景:")):
            names = re.split(r"[、，,]", line[3:])
            scenes[scene] = [name.strip().removeprefix("场景-").removesuffix("SC") + "SC"
                             for name in names if name.strip()]
        elif scene and (shot := SHOT.match(line)):
            body = line[shot.end():]
            visible = SPOKEN.sub(lambda m: " " * len(m[0]), body)
            for hit in HANDLE.finditer(visible):
                ref = hit[1]
                if scene not in uses[ref]:
                    # Keep the actual clause containing this handle; avoid another actor's action.
                    start = visible.rfind("。", 0, hit.start()) + 1
                    stop = visible.find("。", hit.end())
                    uses[ref][scene] = HANDLE.sub("", body[start:stop if stop >= 0 else None]).strip()
    return uses, scenes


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


def review_asset_plan(queue, config, storyboard, *, cast=None):
    """For freeze/verify, queue_rows already validated direct episodes and transitive requirements."""
    from check_base_image_prompts import age_bounds, is_single_character

    uses, scene_assets = shot_context(storyboard)
    parents = {dep for row in queue for dep in row.get("depends_on", [])}
    rows = {r["reference"]: r for r in queue}
    actions, source_examples = defaultdict(list), defaultdict(list)
    for action in (cast or {}).get("action_bindings", []):
        if action.get("kind") == "visible" and action.get("ref") in rows:
            actions[action["ref"]].extend(s["beat"] for s in action.get("shots", []) if s.get("beat"))
    for source in (cast or {}).get("sources", []):
        quote = source.get("quote", "")
        person = source.get("id")
        if person and len(source_examples[person]) < 2 and source.get("kind") == "visible" and AGE_BASIS.search(quote):
            source_examples[person].append({"scene": source.get("scene"), "line": source.get("line"), "quote": quote})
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
            household[family[1]].append(ref)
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
        elif any(PLOT.search(x) for x in actions[ref]):
            protection = "原稿动作已绑定独立操作、状态或交接"
        if protection:
            protected.append({"reference": ref, "reason": protection, "episodes": direct,
                              "required_for_episodes": required, "scenes": locations})
            continue
        if ref[-2:] != "PR" or len(locations) != 1 or not evidence:
            continue
        stem = ref[:-2]
        scene = locations[0]
        if FIXTURE.search(stem):
            code = "scene_fixture"
            alternatives = [r for r in scene_assets[scene] if r in rows]
        elif family := HOUSEHOLD.search(stem):
            code = "existing_prop"
            alternatives = [r for r in household[family[1]] if r != ref]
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
        shared = [r for r in states if len(reasons.get(str(r.get("figure_profile_reason", "")).strip(), ())) > 1]
        # Numerous costumes with exactly the same rationale across different people can hide an
        # unreviewed recurring character even in older projects with no lead metadata.
        unknown = [r for r in states if not age_bounds(r.get("age")) and
                   str(r.get("age_stage") or "unknown").strip().lower() in {"unknown", "未知", "不详"}]
        unknown_count += len(unknown)
        if not (first_states or lead_states or (len(states) >= 3 and shared)):
            continue
        missing = [r for r in states if not str(r.get("figure_profile_reason") or "").strip()]
        if not (unknown or missing or shared):
            continue
        focus = lead_states or first_states or states
        state_refs = {s["reference"] for s in states}
        master = next((r for r in [*focus, *states] if state_refs.isdisjoint(r.get("depends_on", []))), focus[0])
        ref = master["reference"]
        casting.append({"id": "casting/" + ref, "reference": ref, "code": "casting", "person": person,
                        "identity": identity, "state_count": len(states), "opening_cast": bool(first_states),
                        "declared_lead": bool(lead_states), "unknown_age_states": len(unknown),
                        "shared_reason_states": len(shared), "missing_reason_states": len(missing),
                        "source_examples": source_examples[person],
                        "evidence": list(dict.fromkeys(x for x in [character_excerpt(master),
                                     master.get("wardrobe_signature"), *uses.get(ref, {}).values()] if x))[:3]
                                    + [s["quote"] for s in source_examples[person]]})
    return {"frequency": {"planned": len(rows), "by_kind": dict(sorted(kind_counts.items())),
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
        if not any(excerpt.strip() in e for e in item["evidence"]) or sum(c.isalnum() for c in excerpt) < 2:
            raise ValueError(f"摘句不属于这项的真实镜头、动作或造型 {witness}")
        if not isinstance(reason, str) or reason.strip() == excerpt.strip():
            raise ValueError(f"对着摘句说明本项的取舍 {witness}")
        if item["code"] == "casting":
            if not AGE_BASIS.search(reason) or not DESIGN_BASIS.search(reason):
                raise ValueError(f"说明本人可证年龄阶段或不详边界，结合身份说明实际造型选择 {witness}")
        elif not (FIXTURE_BASIS if item["code"] == "scene_fixture" else PROP_BASIS).search(reason):
            raise ValueError(f"说明本场固定位置、操作、物件归属、可辨差异或实际取景的取舍 {witness}")
        for key in ids:
            del pending[key]
    if pending:
        raise ValueError(f"尚有待复核的资产与选角观察 {list(pending)[:8]}，预览现行队列后登记独审观察")
    return decisions
