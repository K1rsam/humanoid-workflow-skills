#!/usr/bin/env python3
"""Balance focal singles between clean singles and current-pair OTS singles."""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import enforce_long_dialogue_reaction_cut as cards
import finalize_seedance_prompt as finalizer
import current_exchange_pair_v2_20_8 as exchange_pair


NAME = r"[\u4e00-\u9fffA-Za-z0-9_][\u4e00-\u9fffA-Za-z0-9_'’ \-]*?"
TAGGED_NAME = NAME + r"@\[[^\]]+CH\]"
TAG_RE = re.compile(rf"(?P<name>{NAME})@\[(?P<handle>[^\]]+CH)\]")
FOCAL_SINGLE_RE = re.compile(r"单人(?:反应)?(?:中近景|近景|特写)|clean\s*single|关系单人", re.I)
CANDIDATE_SINGLE_RE = re.compile(
    FOCAL_SINGLE_RE.pattern + r"|dirty\s*OTS|reverse\s*OTS",
    re.I,
)
RELATION_SINGLE_RE = re.compile(r"关系单人|dirty\s*OTS", re.I)
MULTI_RELATION_RE = re.compile(r"两人|三人|多人|群像|群体|关系中景|关系镜")
# Numbered roles with explicit CH assets (同学1、朋友2) are stable identities,
# not anonymous groups. Only aggregate labels are ineligible for a foreground
# shoulder or a named exchange axis.
GENERIC_RE = re.compile(r"若干|众人|所有人|全场|全体|群演|同学$|朋友$")
CURRENT_EXCHANGE_LEDGER: dict = {}
STRICT_CURRENT_EXCHANGE = False


def token_from_handle(handle: str) -> str:
    return f"{handle.removesuffix('CH')}@[{handle}]"


def unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        if value not in result:
            result.append(value)
    return result


def shot_owner(line: str, handles: dict[str, str] | None = None) -> str | None:
    head = re.split(r"[，。；]", line, maxsplit=1)[0]
    matches = list(TAG_RE.finditer(head))
    if matches:
        return token_from_handle(matches[-1].group("handle"))
    if handles:
        positioned: list[tuple[int, int, str]] = []
        for name, handle in handles.items():
            if GENERIC_RE.search(name):
                continue
            match = re.search(
                re.escape(name) + r"(?=[^，。；\n]{0,28}(?:胸上|腰上|半身|单人|近景|特写))",
                head,
            )
            if match:
                positioned.append((match.start(), -len(name), f"{name}@[{handle}]"))
        if positioned:
            return sorted(positioned)[0][2]
    plain = re.search(
        rf"^镜头\d+：(?P<name>{NAME})"
        r"(?=(?:胸上|腰上|半身|单人|近景|特写))",
        head,
    )
    if plain:
        return plain.group("name")
    return None


def station_block(card: str) -> str:
    match = re.search(r"站位锁定：(.*?)(?:\n\n开镜状态锚点：|\n\n镜头1：)", card, re.S)
    return match.group(1) if match else ""


def physical_tokens(card: str, handles: dict[str, str] | None = None) -> list[str]:
    block = station_block(card)
    result: list[str] = []
    for match in TAG_RE.finditer(block):
        token = token_from_handle(match.group("handle"))
        name = match.group("name")
        tail = block[match.end():match.end() + 42]
        if re.search(r"只以(?:手机|电话)?(?:画外声|声音)|不在[^。；]{0,12}实体入镜", tail):
            continue
        if GENERIC_RE.search(name):
            continue
        result.append(token)

    # Older cards occasionally under-declared a speaking/reacting character in
    # the station paragraph even though the shot body unmistakably places that
    # person in the room.  Treat visible shot actions and on-camera dialogue as
    # corroborating physical-presence evidence; never promote OS/OV/voice-only
    # mentions into a foreground shoulder.
    for shot in cards.direct_shot_lines(card):
        for match in TAG_RE.finditer(shot):
            token = token_from_handle(match.group("handle"))
            name = match.group("name")
            local = shot[max(0, match.start() - 8):match.end() + 24]
            if re.search(r"(?:OV|VO|OS)[^\uff1a]{0,8}" + re.escape(name), local):
                continue
            if re.search(r"\u753b\u5916\u7ee7\u7eed|\u53ea\u4ee5(?:\u624b\u673a|\u7535\u8bdd)?(?:\u753b\u5916\u58f0|\u58f0\u97f3)", local):
                continue
            if not GENERIC_RE.search(name):
                result.append(token)
        if handles:
            speaker = re.search(rf"(?<![A-Za-z])(?P<label>{NAME})\uff1a", shot)
            if speaker:
                label = speaker.group("label")
                is_voice_only = label.startswith(("OV", "VO", "OS")) or label.endswith(("OV", "VO", "OS"))
                name = re.sub(r"^(?:OV|VO|OS)|(?:OV|VO|OS)$", "", label)
                if not is_voice_only and name in handles and not GENERIC_RE.search(name):
                    result.append(f"{name}@[{handles[name]}]")
    return unique(result)


def character_tokens_from_text(text: str, names: list[str], handles: dict[str, str]) -> list[str]:
    positioned: list[tuple[int, int, str]] = []
    for name in names:
        if GENERIC_RE.search(name):
            continue
        for match in re.finditer(re.escape(name), text):
            positioned.append((match.start(), -len(name), f"{name}@[{handles[name]}]"))
            break
    return unique([token for _, _, token in sorted(positioned)])


def partner_for(
    card: str,
    line: str,
    mapped: str,
    owner: str,
    previous_owner: str | None,
    next_owner: str | None,
    names: list[str],
    handles: dict[str, str],
    card_id: str | None = None,
    shot_no: int | None = None,
) -> str | None:
    physical = set(physical_tokens(card, handles))
    if card_id is not None and shot_no is not None and CURRENT_EXCHANGE_LEDGER:
        pair = exchange_pair.pair_for_shot(CURRENT_EXCHANGE_LEDGER, card_id, shot_no)
        if not pair:
            if STRICT_CURRENT_EXCHANGE:
                raise RuntimeError(f"CURRENT_EXCHANGE_PAIR_MISSING:{card_id}:镜头{shot_no}")
        else:
            owner_name = exchange_pair.plain_name(owner)
            partner_name = exchange_pair.partner_for_owner(pair, owner_name)
            if not partner_name:
                if STRICT_CURRENT_EXCHANGE:
                    raise RuntimeError(
                        f"RELATION_SINGLE_OWNER_OUTSIDE_CURRENT_PAIR:{card_id}:镜头{shot_no}:{owner_name}:{pair[0]}—{pair[1]}"
                    )
            else:
                partner_token = f"{partner_name}@[{handles[partner_name]}]" if partner_name in handles else partner_name
                if partner_token not in physical:
                    if STRICT_CURRENT_EXCHANGE:
                        raise RuntimeError(
                            f"CURRENT_EXCHANGE_PARTNER_NOT_PHYSICAL:{card_id}:镜头{shot_no}:{partner_name}"
                        )
                else:
                    return partner_token
    elif STRICT_CURRENT_EXCHANGE:
        label = card_id or "UNKNOWN_CARD"
        number = shot_no or 0
        raise RuntimeError(f"CURRENT_EXCHANGE_PAIR_MISSING:{label}:镜头{number}")

    candidates: list[str] = []

    explicit = re.search(rf"不带(?P<token>{TAGGED_NAME})前景肩", line)
    if explicit:
        candidates.append(explicit.group("token"))

    for match in TAG_RE.finditer(line):
        candidates.append(token_from_handle(match.group("handle")))
    candidates.extend(character_tokens_from_text(mapped, names, handles))
    if previous_owner:
        candidates.append(previous_owner)
    if next_owner:
        candidates.append(next_owner)

    axis = re.search(
        rf"主关系轴沿(?P<a>{TAGGED_NAME})[^—。；]{{0,40}}—(?P<b>{TAGGED_NAME})",
        station_block(card),
    )
    if axis:
        candidates.extend([axis.group("a"), axis.group("b")])

    candidates.extend(physical_tokens(card, handles) if len(physical) == 2 else [])
    for candidate in unique(candidates):
        if candidate == owner or candidate not in physical:
            continue
        if GENERIC_RE.search(candidate):
            continue
        return candidate
    return None


def relation_line(line: str, owner: str, partner: str) -> str:
    line = line.replace("胸上单人反应中近景", "胸上关系单人反应中近景")
    line = line.replace("胸上单人中近景", "胸上关系单人中近景")
    line = line.replace("腰上单人中近景", "腰上关系单人中近景")
    line = line.replace("半身单人中近景", "半身关系单人中近景")
    line = line.replace("胸上单人近景", "胸上关系单人近景")
    line = line.replace("腰上单人近景", "腰上关系单人近景")
    line = line.replace("半身单人近景", "半身关系单人近景")
    if "关系单人" not in line:
        line = line.replace("胸上反应中近景", "胸上关系单人反应中近景", 1)
        line = line.replace("胸上中近景", "胸上关系单人中近景", 1)
        line = line.replace("腰上中近景", "腰上关系单人中近景", 1)
        line = line.replace("半身中近景", "半身关系单人中近景", 1)
        line = line.replace("胸上近景", "胸上关系单人近景", 1)
        line = line.replace("腰上近景", "腰上关系单人近景", 1)
        line = line.replace("半身近景", "半身关系单人近景", 1)
    line = re.sub(r"固定[^，。；\n]{0,8}clean\s*single", "固定dirty OTS", line, flags=re.I)
    line = re.sub(
        r"固定(?:matching\s+)?(?:reverse\s+)?dirty\s+OTS|固定(?:matching\s+)?reverse\s+OTS",
        "固定dirty OTS",
        line,
        flags=re.I,
    )
    if not re.search(r"固定dirty\s+OTS", line, re.I):
        line = re.sub(
            r"(关系单人(?:反应)?(?:中近景|近景|特写))，?",
            r"\1，固定dirty OTS，",
            line,
            count=1,
        )
    relation_camera = (
        f"摄影机留在既定关系轴一侧，从{partner}靠近当前交流轴的一侧虚焦肩背外沿拍向{owner}；"
        "只保留这一位当前交流对象作为前景关系主人，前景肩约占竖幅边缘一成，不遮主体口型、眼神、表演手和关键道具；"
    )
    replaced = False
    if re.search(r"摄影机[^；。\n]*[；。]", line):
        line = re.sub(r"摄影机[^；。\n]*[；。]", relation_camera, line, count=1)
        replaced = True
    if not replaced:
        first_stop = line.find("。")
        if first_stop >= 0:
            line = line[:first_stop + 1] + relation_camera + line[first_stop + 1:]
    line = re.sub(r"不带任何人物前景肩", "前景关系肩不遮主体", line)
    line = re.sub(r"不带[^；。\n]{0,40}前景肩", "前景关系肩不遮主体", line)
    return line


def card_key(path: Path) -> tuple:
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.stem))


def rebalance(cards_root: Path, inventory: Path, apply: bool) -> dict:
    registry = finalizer.parse_inventory(inventory.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    names = sorted(handles, key=lambda value: (-len(value), value))
    paths = sorted(cards_root.glob("EP*/*.raw.md"), key=card_key)
    episode_data: dict[str, list[dict]] = defaultdict(list)

    for path in paths:
        card = path.read_text(encoding="utf-8")
        mappings = cards.mapping_entries(card)
        shots = cards.direct_shot_lines(card)
        owners = [shot_owner(line, handles) for line in shots]
        for index, line in enumerate(shots):
            if not CANDIDATE_SINGLE_RE.search(line) or MULTI_RELATION_RE.search(re.split(r"[。；]", line, maxsplit=1)[0]):
                continue
            owner = owners[index]
            if not owner:
                continue
            relation = bool(RELATION_SINGLE_RE.search(line))
            partner = partner_for(
                card,
                line,
                mappings[index] if index < len(mappings) else "",
                owner,
                owners[index - 1] if index else None,
                owners[index + 1] if index + 1 < len(owners) else None,
                names,
                handles,
                path.name.removesuffix(".raw.md"),
                index + 1,
            )
            # A legacy dirty OTS without a resolvable physical counterpart is
            # a true relation/multi-person coverage candidate, not a valid
            # one-owner relationship single.  Leave it outside this pool.
            if relation and not partner and not FOCAL_SINGLE_RE.search(line):
                continue
            episode_data[path.parent.name].append({
                "path": path,
                "index": index,
                "card": path.stem,
                "owner": owner,
                "partner": partner,
                "relation": relation,
                "normalize_relation": relation and bool(partner),
            })

    selected: set[tuple[Path, int]] = set()
    episode_stats: dict[str, dict] = {}
    for episode, items in sorted(episode_data.items()):
        total = len(items)
        target = total // 2
        existing = sum(item["relation"] for item in items)
        need = max(0, target - existing)
        candidates = [item for item in items if not item["relation"] and item["partner"]]

        # Give cards with multiple focal singles a visible A/B grammar first.
        by_card: dict[str, list[dict]] = defaultdict(list)
        for item in candidates:
            by_card[item["card"]].append(item)
        preferred: list[dict] = []
        for card_name, card_items in by_card.items():
            all_in_card = [item for item in items if item["card"] == card_name]
            if len(all_in_card) >= 2 and not any(item["relation"] for item in all_in_card):
                preferred.append(card_items[len(card_items) // 2])
        remaining = [item for item in candidates if item not in preferred]
        # Alternating positions prevent long runs of only one coverage family.
        remaining.sort(key=lambda item: (item["card"], item["index"] % 2 == 0, item["index"]))
        chosen = (preferred + remaining)[:need]
        for item in chosen:
            selected.add((item["path"], item["index"]))
        episode_stats[episode] = {
            "focal_single_shots": total,
            "target_relation_single_shots": target,
            "existing_relation_single_shots": existing,
            "converted": len(chosen),
            "eligible_candidates": len(candidates),
        }

    # Per-episode floor targets leave one surplus clean single in every odd-sized
    # episode.  Balance those accumulated odd remainders at book level by letting
    # selected odd episodes use the ceil target.  Each affected episode still has
    # a one-shot maximum difference while the complete book reaches an exact half
    # split (or one-shot difference when the global total is odd).
    global_total = sum(len(items) for items in episode_data.values())
    global_relation_target = global_total // 2
    selected_relation_total = (
        sum(item["relation"] for items in episode_data.values() for item in items)
        + len(selected)
    )
    global_need = max(0, global_relation_target - selected_relation_total)
    if global_need:
        remaining_candidates: list[dict] = []
        for episode, items in episode_data.items():
            final_relation = sum(item["relation"] for item in items) + sum(
                (item["path"], item["index"]) in selected for item in items
            )
            # At most one extra relation single is allowed in an odd episode:
            # floor becomes ceil, so the episode-level difference remains one.
            if not (len(items) % 2 and final_relation == len(items) // 2):
                continue
            episode_candidates: list[dict] = []
            for item in items:
                key = (item["path"], item["index"])
                if item["relation"] or not item["partner"] or key in selected:
                    continue
                episode_candidates.append({**item, "episode": episode})
            if episode_candidates:
                # One representative candidate per episode guarantees that the
                # book-level correction never overwhelms a single episode.
                episode_candidates.sort(key=lambda item: (item["card"], item["index"]))
                remaining_candidates.append(episode_candidates[len(episode_candidates) // 2])
        remaining_candidates.sort(
            key=lambda item: (episode_stats[item["episode"]]["converted"], item["episode"], item["card"], item["index"])
        )
        for item in remaining_candidates[:global_need]:
            selected.add((item["path"], item["index"]))
            episode_stats[item["episode"]]["converted"] += 1

    # Record the actual final per-episode balance after both passes.
    for episode, items in episode_data.items():
        final_relation = sum(
            item["relation"] or (item["path"], item["index"]) in selected
            for item in items
        )
        episode_stats[episode]["final_clean_single_shots"] = len(items) - final_relation
        episode_stats[episode]["final_relation_single_shots"] = final_relation
        episode_stats[episode]["episode_balance_difference"] = abs(len(items) - 2 * final_relation)

    converted = 0
    normalized_existing = 0
    for path in paths:
        card = path.read_text(encoding="utf-8")
        shots = cards.direct_shot_lines(card)
        lookup = {
            item["index"]: item
            for item in episode_data[path.parent.name]
            if item["path"] == path
        }
        for index, line in enumerate(shots):
            item = lookup.get(index)
            if not item:
                continue
            if (path, index) in selected:
                shots[index] = relation_line(line, item["owner"], item["partner"])
                converted += 1
            elif item["normalize_relation"]:
                shots[index] = relation_line(line, item["owner"], item["partner"])
                normalized_existing += 1
        if apply:
            path.write_text(cards.replace_direct_shots(card, shots), encoding="utf-8")

    clean = 0
    relation = 0
    for episode, items in episode_data.items():
        for item in items:
            if item["relation"] or (item["path"], item["index"]) in selected:
                relation += 1
            else:
                clean += 1
    payload = {
        "workflow_version": "2.20.5",
        "policy": "BALANCED_CLEAN_SINGLE_AND_CURRENT_PAIR_RELATION_SINGLE",
        "status": "PASS" if abs(clean - relation) <= 1 else "FAIL",
        "clean_single_shots": clean,
        "relation_single_shots": relation,
        "total_focal_single_shots": clean + relation,
        "clean_ratio": round(clean / max(1, clean + relation), 6),
        "relation_ratio": round(relation / max(1, clean + relation), 6),
        "converted_to_relation_single": converted,
        "normalized_existing_relation_single": normalized_existing,
        "episodes": episode_stats,
    }
    if abs(clean - relation) > 1:
        payload["hard_failures"] = ["SINGLE_RELATION_GLOBAL_BALANCE_MISMATCH"]
    else:
        payload["hard_failures"] = []
    return payload


def main() -> int:
    global CURRENT_EXCHANGE_LEDGER, STRICT_CURRENT_EXCHANGE
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--ledger")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--exchange-ledger")
    parser.add_argument("--strict-current-exchange", action="store_true")
    args = parser.parse_args()
    CURRENT_EXCHANGE_LEDGER = exchange_pair.load_ledger(
        Path(args.exchange_ledger) if args.exchange_ledger else None
    )
    STRICT_CURRENT_EXCHANGE = args.strict_current_exchange
    if STRICT_CURRENT_EXCHANGE and not CURRENT_EXCHANGE_LEDGER:
        parser.error("--strict-current-exchange requires --exchange-ledger")
    payload = rebalance(Path(args.cards_root), Path(args.inventory), args.apply)
    if args.ledger:
        Path(args.ledger).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 57


if __name__ == "__main__":
    raise SystemExit(main())
