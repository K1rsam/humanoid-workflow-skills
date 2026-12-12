"""Resolve the director's per-state design without deriving identity or age from clothing or names."""
from __future__ import annotations

from collections import defaultdict
from graphlib import TopologicalSorter
import re


DESIGN_FIELDS = (
    "story_character_id", "identity_id", "age", "age_stage", "figure_profile",
    "figure_profile_reason", "wardrobe_occasion", "wardrobe_signature",
    "wardrobe_continuity_reason", "same_age_as", "role_tier", "hair_version",
    "casting_design", "hair_change_reason",
)


def value_key(field, value):
    if field == "age":
        age = re.fullmatch(r"\s*(\d+)\s*岁?\s*", str(value))
        if age:
            return int(age[1])
    return value


def resolve_character_designs(rows, registry=None, cast=None):
    """Return new rows. Registry IDs address exact asset states; a CH dependency alone proves no identity."""
    result = [dict(row) for row in rows]
    by_ref = {row["reference"]: row for row in result if row["reference"].endswith("CH")}
    registered = {}
    for meta in (registry or {}).get("assets", []):
        ref = meta["reference_tag"]
        if ref in registered:
            raise ValueError(f"重复资产登记 {ref}")
        registered[ref] = meta
    owners = defaultdict(set)
    for person in (cast or {}).get("identities", []):
        if not person.get("group") and not person.get("member"):
            for ref in person["refs"]:
                owners[ref].add(person["id"])
    by_id = {v.get("asset_id", registered.get(ref, {}).get("asset_id", ref)): ref
             for ref, v in by_ref.items()}
    parents = {}
    for ref, row in by_ref.items():
        meta = registered.get(ref, {})
        if meta.get("prompt") and row.get("prompt") != meta["prompt"]:
            raise ValueError(f"{ref} 的实际送模 prompt 与导演同状态已审 prompt 不一致，须核对并同步两处")
        for field in DESIGN_FIELDS:
            left, right = meta.get(field), row.get(field)
            if left not in (None, "") and right not in (None, "") and value_key(field, left) != value_key(field, right):
                raise ValueError(f"{ref} 的 {field} 在导演登记与送模行冲突")
            if left not in (None, ""):
                row[field] = left
        if registry is not None and row.get("figure_profile") == "adult_glamour_female" and not meta.get("figure_profile"):
            raise ValueError(f"{ref} 须在导演登记明确选择 figure_profile，送模端不可自行选型")
        if len(owners[ref]) == 1:
            owner = next(iter(owners[ref]))
            if row.get("story_character_id") not in (None, "", owner):
                raise ValueError(f"{ref} 的 story_character_id 与已审出镜人物冲突")
            row["story_character_id"] = owner
        explicit = meta.get("parent_asset_id") or row.get("parent_asset_id")
        if explicit in by_id:
            parents[ref] = by_id[explicit]
        elif row.get("same_age_as"):
            parent_ref = row["same_age_as"]
            if parent_ref not in (row.get("depends_on") or []) or parent_ref not in by_ref:
                raise ValueError(f"{ref} 的 same_age_as 须指向队列中的本人母版 CH")
            parents[ref] = parent_ref
        else:
            # An already identified same-person dependency can be used even on a relocated queue.
            deps = [d for d in row.get("depends_on", []) if d in by_ref]
            if len(deps) == 1:
                parents[ref] = deps[0]

    for ref in TopologicalSorter({r: [parents[r]] if r in parents else [] for r in by_ref}).static_order():
        if ref not in parents:
            if by_ref[ref].get("same_age_as"):
                raise ValueError(f"{ref} 缺少 same_age_as 指定的母版")
            continue
        row, parent = by_ref[ref], by_ref[parents[ref]]
        named_parent = registered.get(ref, {}).get("parent_asset_id") or row.get("parent_asset_id")
        same_story = bool(row.get("story_character_id")) and row.get("story_character_id") == parent.get("story_character_id")
        same_identity = bool(row.get("identity_id")) and row.get("identity_id") == parent.get("identity_id")
        other_story = bool(row.get("story_character_id") and parent.get("story_character_id") and not same_story)
        other_identity = bool(row.get("identity_id") and parent.get("identity_id") and not same_identity)
        fixed_age_parent = row.get("same_age_as")
        if fixed_age_parent and fixed_age_parent != parents[ref]:
            raise ValueError(f"{ref} 同龄母版与身份母版不一致")
        if other_story and (named_parent or fixed_age_parent or same_identity):
            raise ValueError(f"{ref} 的身份母版属于其他故事人物")
        if other_identity and not same_story and (named_parent or fixed_age_parent):
            raise ValueError(f"{ref} 关联了不同 identity_id 的母版；跨年龄造型须先核准同一 story_character_id")
        if other_story or not (same_story or same_identity or named_parent):
            if fixed_age_parent:
                raise ValueError(f"{ref} 的同龄依据缺少可核对的共同身份")
            continue
        if not row.get("story_character_id") and parent.get("story_character_id"):
            row["story_character_id"] = parent["story_character_id"]
        same_stage = not (row.get("age_stage") and parent.get("age_stage") and row["age_stage"] != parent["age_stage"])
        local_age, parent_age = row.get("age"), parent.get("age")
        if fixed_age_parent:
            if other_identity or not same_stage or parent_age in (None, "") or (
                    local_age not in (None, "") and value_key("age", local_age) != value_key("age", parent_age)):
                raise ValueError(f"{ref} 同龄母版与本状态的年龄、阶段或身份冲突")
            row["age"] = parent_age
        same_age = (parent_age not in (None, "") and row.get("age") not in (None, "")
                    and value_key("age", row["age"]) == value_key("age", parent_age))
        if not row.get("identity_id") and same_age and same_stage and parent.get("identity_id"):
            row["identity_id"] = parent["identity_id"]
        if same_age and same_stage and not other_identity:
            if not row.get("age_stage") and parent.get("age_stage"):
                row["age_stage"] = parent["age_stage"]
            if not row.get("figure_profile") and parent.get("figure_profile"):
                row["figure_profile"] = parent["figure_profile"]
                if parent.get("figure_profile_reason"):
                    row["figure_profile_reason"] = parent["figure_profile_reason"]
    id_owners = {}
    # The official registry may cover a full season while this batch covers one episode.
    # A face already assigned to someone outside this batch is still occupied.
    for ref in registered.keys() | by_ref.keys():
        if not ref.endswith("CH"):
            continue
        row = {**registered.get(ref, {}), **by_ref.get(ref, {})}
        face, person = row.get("identity_id"), row.get("story_character_id")
        if not person and len(owners[ref]) == 1:
            person = next(iter(owners[ref]))
        if face and person and row.get("asset_kind") not in {"extras", "group"}:
            if id_owners.setdefault(face, person) != person:
                raise ValueError(f"{ref} 的身份 {face} 已属于其他故事人物 {id_owners[face]}")
    for ref, row in by_ref.items():
        if (not row.get("story_character_id") and row.get("identity_id") in id_owners
                and row.get("asset_kind", registered.get(ref, {}).get("asset_kind")) not in {"extras", "group"}):
            row["story_character_id"] = id_owners[row["identity_id"]]
    return result
