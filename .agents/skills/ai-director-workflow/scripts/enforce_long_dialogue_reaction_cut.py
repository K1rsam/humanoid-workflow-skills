#!/usr/bin/env python3
"""Enforce listener/relevant-person cutaways for dialogue longer than 10 seconds.

Legacy opt-in utility; v21 production does not call automatic splitting.
Runs on raw hybrid cards after split-dialogue ownership compilation and before
asset finalization. Source text stays verbatim. Coverage cuts do not add story
runtime: the same dialogue continues as offscreen audio while the visual owner
changes to a listener/relevant participant.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass, asdict
from pathlib import Path

import enforce_split_dialogue_owner as split_owner
import finalize_seedance_prompt as finalizer
import current_exchange_pair_v2_20_8 as exchange_pair


EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
MAP_BLOCK_RE = re.compile(r"(分镜原文映射：\s*)(.*?)(\s*抽卡时长：\d+秒)", re.S)
MAP_ENTRY_RE = re.compile(r"(?m)^镜头(\d+)：(.*?)(?=\n镜头\d+：|\Z)", re.S)
SHOT_LINE_RE = re.compile(r"(?m)^镜头(\d+)：.*$")
PAREN_RE = re.compile(r"（[^）]*）|\([^)]*\)")
TAG_RE = finalizer.TAG_RE

DEFAULT_CPS = 6.0  # V2.31.0 planning centre; per-turn planning range is 5.2-6.4, measured shots must stay <= 7.0.
LONG_DIALOGUE_SECONDS = 10.0
TARGET_SHOT_SECONDS = 8.8
MAX_SHOT_SECONDS = 10.0
WORKFLOW_VERSION = "2.20.4"
POLICY_NAME = "LONG_DIALOGUE_MAX_10S_VISUAL_HOLD_WITH_CLEAN_SINGLE_REACTION"
UNCUT_FAILURE_CODE = "DIALOGUE_VISUAL_HOLD_OVER_10S"
PERFORMANCE_BIBLE: dict[str, dict] = {}
STRICT_PERFORMANCE_BIBLE = False
CURRENT_EXCHANGE_LEDGER: dict = {}
STRICT_CURRENT_EXCHANGE = False


@dataclass
class DialogueAtom:
    atom_uid: str
    source_episode: str
    text: str
    speaker: str
    voice_mark: str
    spoken_text: str
    preferred_seconds: float


@dataclass
class ShotOccurrence:
    atom_uid: str
    card_id: str
    card_path: str
    shot_no: int
    mapping_text: str
    atom_start: int
    spoken_fragment: str
    preferred_seconds: float


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def clean_spoken(text: str) -> str:
    return PAREN_RE.sub("", text)


def speech_seconds(text: str, cps: float = DEFAULT_CPS) -> float:
    if isinstance(cps, bool) or not isinstance(cps, (int, float)) or not math.isfinite(cps) or cps <= 0:
        raise ValueError("DIALOGUE_CPS_MUST_BE_POSITIVE_FINITE")
    spoken = clean_spoken(text)
    han_chars = sum(1 for char in spoken if "一" <= char <= "龥")
    latin_words = re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*", spoken)
    # Bilingual scripts must not treat every Latin letter as one Chinese
    # character.  That legacy shortcut can inflate an ordinary five-second
    # English sentence into a twenty-second turn and force false reaction
    # cuts.  Use a natural English dialogue prior when the spoken body is
    # predominantly Latin; keep the established Chinese cps model otherwise.
    if latin_words and han_chars <= max(2, len(latin_words) // 4):
        lexical_seconds = len(latin_words) / 2.65
    else:
        alnum_non_latin = sum(
            1 for char in spoken if char.isalnum() and not ("一" <= char <= "龥")
        )
        lexical_seconds = (han_chars + alnum_non_latin) / cps
    # v21: punctuation chooses phrasing, not fixed silence. Source pauses are upstream beats.
    return lexical_seconds


def spoken_part(mapping_text: str, atom: DialogueAtom) -> str:
    text = compact(TAG_RE.sub("", mapping_text))
    colon = text.find("：")
    if colon < 0:
        colon = text.find(":")
    if colon >= 0 and atom.speaker in text[:colon]:
        return text[colon + 1:]
    return text


def matched_spoken_fragment(mapping_text: str, atom: DialogueAtom) -> tuple[str, int] | None:
    """Return the dialogue-only overlap and its offset in the source atom.

    Mapping rows may contain a speaker action before the cue or a listener/action
    beat after the dialogue.  They may also be a short prefix/suffix of a long
    source turn.  Matching the whole mapping row therefore loses valid split
    dialogue, especially on cross-card reprises.
    """
    candidate = spoken_part(mapping_text, atom).strip("【】")
    if not candidate:
        return None
    if candidate in atom.spoken_text:
        spoken = candidate
        return spoken, atom.text.find(spoken)
    if atom.spoken_text in candidate:
        return atom.spoken_text, atom.text.find(atom.spoken_text)

    # A mapping row often ends with a visible action after the dialogue. Find
    # the longest prefix of the candidate that is a suffix-range of the atom.
    best = ""
    best_start = -1
    for start in range(len(atom.spoken_text)):
        length = 0
        while (
            length < len(candidate)
            and start + length < len(atom.spoken_text)
            and candidate[length] == atom.spoken_text[start + length]
        ):
            length += 1
        if length > len(best):
            best = candidate[:length]
            best_start = start
    if len(best) < 6:
        return None
    return best, atom.text.find(atom.spoken_text) + best_start


def load_atoms(atoms_path: Path, inventory_path: Path) -> dict[str, DialogueAtom]:
    registry = finalizer.parse_inventory(read(inventory_path))
    characters = sorted({asset.surface for asset in registry if asset.typ == "CH"}, key=lambda value: (-len(value), value))
    payload = json.loads(read(atoms_path))
    raw_atoms = payload.get("atoms", payload if isinstance(payload, list) else [])
    result = {}
    current_episode = ""
    for raw in raw_atoms:
        text = compact(str(raw.get("text", "")))
        episode_match = re.fullmatch(r"第(\d+)集", text)
        if episode_match:
            current_episode = f"EP{int(episode_match.group(1)):03d}"
        owner = split_owner.dialogue_owner(text, characters)
        if not owner:
            continue
        colon = text.find("：")
        if colon < 0:
            colon = text.find(":")
        if colon < 0:
            continue
        spoken = text[colon + 1:]
        if owner[1] and spoken.endswith("】"):
            spoken = spoken[:-1]
        duration = speech_seconds(spoken)
        if duration <= LONG_DIALOGUE_SECONDS:
            continue
        uid = str(raw.get("atom_uid", ""))
        result[uid] = DialogueAtom(uid, current_episode, text, owner[0], owner[1], spoken, duration)
    return result


def mapping_entries(card: str) -> list[str]:
    audit = card.split(EXEC_MARKER, 1)[0]
    match = MAP_BLOCK_RE.search(audit)
    if not match:
        return []
    return [entry.group(2).strip() for entry in MAP_ENTRY_RE.finditer(match.group(2).strip())]


def direct_shot_lines(card: str) -> list[str]:
    if EXEC_MARKER not in card:
        return []
    return [match.group(0) for match in SHOT_LINE_RE.finditer(card.split(EXEC_MARKER, 1)[1])]


def match_atoms(fragment: str, atoms: dict[str, DialogueAtom], episode: str) -> list[tuple[DialogueAtom, str, int]]:
    matches = []
    for atom in atoms.values():
        if atom.source_episode and atom.source_episode != episode:
            continue
        matched = matched_spoken_fragment(fragment, atom)
        if matched:
            spoken, start = matched
            matches.append((len(spoken), atom, spoken, start))
    if not matches:
        return []
    # Keep every strongest match. This preserves intentionally repeated source
    # dialogue while rejecting weak generic overlaps with unrelated atoms.
    best_length = max(item[0] for item in matches)
    return [(atom, spoken, start) for length, atom, spoken, start in matches if length == best_length]


def scan(cards_root: Path, atoms: dict[str, DialogueAtom]) -> dict[str, list[ShotOccurrence]]:
    result: dict[str, list[ShotOccurrence]] = {}
    cards = sorted(cards_root.glob("EP*/*.raw.md"), key=split_owner.card_sort_key)
    for path in cards:
        card_id = path.name.removesuffix(".raw.md")
        episode = path.parent.name
        for index, fragment in enumerate(mapping_entries(read(path)), 1):
            for atom, spoken, start in match_atoms(fragment, atoms, episode):
                group_id = f"{atom.atom_uid}|{episode}"
                result.setdefault(group_id, []).append(ShotOccurrence(
                    atom_uid=atom.atom_uid,
                    card_id=card_id,
                    card_path=str(path),
                    shot_no=index,
                    mapping_text=fragment,
                    atom_start=start,
                    spoken_fragment=spoken,
                    preferred_seconds=speech_seconds(spoken),
                ))
    for items in result.values():
        items.sort(key=lambda item: (*split_owner.card_sort_key(Path(item.card_path)), item.shot_no, item.atom_start))
    return result


def split_text(text: str, target: float | None = None) -> list[str]:
    """Legacy caller guard: never invent dialogue boundaries from timing.

    Short source lines stay verbatim. Longer lines require an author's actual
    semantic/performance decision, including retaining a longer shot; neither
    punctuation nor character counts can select that decision automatically.
    """
    if speech_seconds(text) <= MAX_SHOT_SECONDS:
        return [text]
    raise ValueError(
        "AUTHOR_DIALOGUE_BOUNDARY_REQUIRED: 保留完整原话，返回05/08/11按完整句、"
        "自然语意与真实切点安排；允许长镜，不按字数或秒数自动拆句。"
    )


def inventory_maps(inventory_path: Path) -> tuple[list[str], dict[str, str]]:
    registry = finalizer.parse_inventory(read(inventory_path))
    characters = sorted({asset.surface for asset in registry if asset.typ == "CH"}, key=lambda value: (-len(value), value))
    handles = {asset.surface: asset.handle for asset in registry if asset.typ == "CH"}
    return characters, handles


def load_performance_bible(path: Path | None) -> dict[str, dict]:
    if path is None:
        return {}
    payload = json.loads(read(path))
    result = {}
    for item in payload.get("characters", []):
        name = str(item.get("name", "")).strip()
        if name:
            result[name] = item
    return result


def character_reaction_behavior(listener: str, spoken_chunk: str) -> str:
    profile = PERFORMANCE_BIBLE.get(listener)
    if not profile:
        if STRICT_PERFORMANCE_BIBLE:
            raise RuntimeError(f"MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING:{listener}")
        return "视线短暂停住，呼吸略收，反应克制且不抢台词"

    candidates = [
        *profile.get("microexpression_palette", []),
        *profile.get("microaction_palette", []),
    ]
    if not candidates:
        if STRICT_PERFORMANCE_BIBLE:
            raise RuntimeError(f"CHARACTER_REACTION_PALETTE_MISSING:{listener}")
        return "视线短暂停住，呼吸略收，反应克制且不抢台词"

    # Prefer a palette item whose trigger words appear in the current spoken
    # fragment.  If none match, use the first authored character-specific item;
    # never synthesize a cross-character generic reaction in strict mode.
    selected = candidates[0]
    for item in candidates:
        trigger = str(item.get("trigger", ""))
        keywords = [word for word in re.split(r"[、，,；;。\s]+", trigger) if len(word) >= 2]
        if any(word in spoken_chunk for word in keywords):
            selected = item
            break
    behavior = str(selected.get("visible_behavior", "")).strip().rstrip("。；;")
    if not behavior:
        raise RuntimeError(f"CHARACTER_REACTION_VISIBLE_BEHAVIOR_MISSING:{listener}")
    return behavior


def participant_names(card: str, characters: list[str], speaker: str) -> list[str]:
    direct = card.split(EXEC_MARKER, 1)[1]
    anchor = re.search(r"(?m)^站位锁定：(.*)$", direct)
    scope = anchor.group(1) if anchor else direct
    found = []
    for name in characters:
        if name != speaker and name in TAG_RE.sub("", scope):
            found.append(name)
    return found


def choose_listener(
    card: str,
    shot_line: str,
    characters: list[str],
    speaker: str,
    card_id: str | None = None,
    shot_no: int | None = None,
) -> str | None:
    if card_id is not None and shot_no is not None and CURRENT_EXCHANGE_LEDGER:
        pair = exchange_pair.pair_for_shot(CURRENT_EXCHANGE_LEDGER, card_id, shot_no)
        if not pair:
            if STRICT_CURRENT_EXCHANGE:
                raise RuntimeError(f"CURRENT_EXCHANGE_PAIR_MISSING:{card_id}:镜头{shot_no}")
        else:
            listener = exchange_pair.partner_for_owner(pair, speaker)
            if not listener:
                if STRICT_CURRENT_EXCHANGE:
                    raise RuntimeError(
                        f"LONG_DIALOGUE_SPEAKER_OUTSIDE_CURRENT_PAIR:{card_id}:镜头{shot_no}:{speaker}:{pair[0]}—{pair[1]}"
                    )
            else:
                participants = participant_names(card, characters, speaker)
                if listener not in participants:
                    if STRICT_CURRENT_EXCHANGE:
                        raise RuntimeError(
                            f"CURRENT_EXCHANGE_PARTNER_NOT_PHYSICAL:{card_id}:镜头{shot_no}:{listener}"
                        )
                else:
                    return listener
    elif STRICT_CURRENT_EXCHANGE:
        label = card_id or "UNKNOWN_CARD"
        number = shot_no or 0
        raise RuntimeError(f"CURRENT_EXCHANGE_PAIR_MISSING:{label}:镜头{number}")

    plain = TAG_RE.sub("", shot_line)
    generic_listener = re.compile(r"若干|众人|所有人|全场|全体|群演|同学\d+|工作人员|记者|股东|高管")
    for name in characters:
        if (
            name != speaker
            and not generic_listener.search(name)
            and re.search(rf"从{re.escape(name)}(?:的)?(?:左|右)?肩后", plain)
        ):
            return name
    participants = participant_names(card, characters, speaker)
    # Characterized named listeners are more stable than aggregate assets for
    # a clean reaction close-up.  Aggregate/group assets remain a last resort
    # only when the scene contains no individual listener.
    named_profiled = [
        name for name in participants
        if name in PERFORMANCE_BIBLE and not generic_listener.search(name)
    ]
    if named_profiled:
        return named_profiled[0]
    named = [name for name in participants if not generic_listener.search(name)]
    if named:
        return named[0]
    return participants[0] if participants else None


def owner_label(atom: DialogueAtom, handles: dict[str, str], offscreen: bool) -> str:
    handle = handles.get(atom.speaker)
    name = f"{atom.voice_mark}{atom.speaker}"
    if handle:
        name += f"@[{handle}]"
    if atom.voice_mark:
        return f"{name}继续说："
    return f"{name}{'画外继续说' if offscreen else '继续说'}："


def initial_dialogue_label(atom: DialogueAtom) -> str:
    return f"{atom.voice_mark}{atom.speaker}："


def append_dialogue_before_shot_end(shot_line: str, label: str, spoken: str) -> str:
    insertion = f"{label}{spoken} "
    marker = "镜头收在"
    index = shot_line.rfind(marker)
    if index >= 0:
        return shot_line[:index] + insertion + shot_line[index:]
    return shot_line.rstrip() + " " + insertion.rstrip()


def remove_duplicate_owner_before_source_cue(shot_line: str, atom: DialogueAtom) -> str:
    """Remove a legacy wrong/duplicate tagged owner immediately before source cue."""
    cue = re.escape(f"{atom.voice_mark}{atom.speaker}：")
    pattern = re.compile(rf"(?:OV|VO|OS)?[^：\s]{{1,16}}@\[[^\]]+CH\]：(?={cue})")
    return pattern.sub("", shot_line)


def reaction_shot(atom: DialogueAtom, listener: str, chunk: str, handles: dict[str, str], suffix: str = "") -> str:
    label = owner_label(atom, handles, offscreen=True)
    trailing_action = suffix.lstrip("】").strip()
    trailing_instruction = ""
    camera_end = "；"
    stability = "固定"
    if trailing_action:
        stability = "固定起始"
        camera_end = "，台词结束后只作一次短促移焦或小幅横移；"
        trailing_instruction = f" 台词落下后镜头立即转接并完整拍清：{trailing_action}"
    camera = (
        f"{listener}胸上单人反应中近景，{stability}clean single，"
        f"摄影机留在当前场景既定关系轴一侧拍摄{listener}，不带任何人物前景肩{camera_end}"
    )
    behavior = character_reaction_behavior(listener, chunk)
    return (
        f"镜头0：{camera}{listener}不说话、嘴唇保持静止，听到本段关键信息时"
        f"{behavior}。{label}{chunk} "
        f"{trailing_instruction} 镜头收在该后续动作完成后的真实状态。"
    )


def explicit_offscreen_owner(line: str) -> bool:
    return (
        "画外继续说：" in line
        or bool(re.search(r"(?:OV|VO|OS)[^：\n]{0,60}(?:继续说)?：", line))
        or ("保持画外声音归属" in line and "不串口型" in line)
    )


def reaction_lips_are_protected(line: str) -> bool:
    return (
        "不说话、嘴唇保持静止" in line
        or "所有画内人物嘴唇保持静止" in line
        or "画内人物不串口型" in line
    )


def is_reaction_line(line: str) -> bool:
    return explicit_offscreen_owner(line) and reaction_lips_are_protected(line)


def trailing_source_action(mapping_text: str, spoken_fragment: str) -> str:
    plain = compact(TAG_RE.sub("", mapping_text))
    start = plain.find(spoken_fragment)
    if start < 0:
        return ""
    return plain[start + len(spoken_fragment):].lstrip("】").strip()


def speaker_continuation_shot(atom: DialogueAtom, listener: str, chunk: str, handles: dict[str, str]) -> str:
    label = owner_label(atom, handles, offscreen=False)
    return (
        f"镜头0：{atom.speaker}胸上单人中近景，固定clean single，"
        f"摄影机保持同一人物关系轴一侧拍摄{atom.speaker}，不带{listener}前景肩；"
        f"{atom.speaker}保持场景锚点中既定发言站位与面向，视线锁定{listener}，直接续说新内容，不重复前文。{label}{chunk} "
        f"镜头收在本段信息落下后的真实表情。"
    )


def replace_mapping_block(card: str, entries: list[str]) -> str:
    audit, direct = card.split(EXEC_MARKER, 1)
    def repl(match: re.Match[str]) -> str:
        rendered = "\n".join(f"镜头{i + 1}：{entry}" for i, entry in enumerate(entries))
        return match.group(1) + rendered + match.group(3)
    audit = MAP_BLOCK_RE.sub(repl, audit, count=1)
    return audit + EXEC_MARKER + direct


def replace_direct_shots(card: str, shot_lines: list[str]) -> str:
    audit, direct = card.split(EXEC_MARKER, 1)
    matches = list(SHOT_LINE_RE.finditer(direct))
    if not matches:
        return card
    start, end = matches[0].start(), matches[-1].end()
    numbered = []
    for index, line in enumerate(shot_lines, 1):
        numbered.append(re.sub(r"^镜头\d+：", f"镜头{index}：", line))
    direct = direct[:start] + "\n".join(numbered) + direct[end:]
    return audit + EXEC_MARKER + direct


def split_overlong_occurrences(cards_root: Path, atoms: dict[str, DialogueAtom], inventory_path: Path) -> int:
    characters, handles = inventory_maps(inventory_path)
    split_count = 0
    # Repeat because shot numbers and mappings change after each card rewrite.
    while True:
        occurrences = scan(cards_root, atoms)
        target = next((item for items in occurrences.values() for item in items if item.preferred_seconds > MAX_SHOT_SECONDS), None)
        if not target:
            break
        path = Path(target.card_path)
        card = read(path)
        mappings = mapping_entries(card)
        shots = direct_shot_lines(card)
        index = target.shot_no - 1
        if index >= len(mappings) or index >= len(shots):
            raise RuntimeError(f"LONG_DIALOGUE_SHOT_MAPPING_MISMATCH:{target.card_id}:镜头{target.shot_no}")
        atom = atoms[target.atom_uid]
        body = target.spoken_fragment
        chunks = split_text(body)
        if len(chunks) < 2:
            raise RuntimeError(f"LONG_DIALOGUE_SPLIT_FAILED:{target.card_id}:镜头{target.shot_no}")
        original_mapping = mappings[index]
        body_pos = compact(TAG_RE.sub("", original_mapping)).find(body)
        if body_pos < 0:
            raise RuntimeError(f"LONG_DIALOGUE_BODY_NOT_FOUND_IN_MAPPING:{target.card_id}:镜头{target.shot_no}")
        plain_mapping = compact(TAG_RE.sub("", original_mapping))
        prefix = plain_mapping[:body_pos]
        suffix = plain_mapping[body_pos + len(body):]
        new_mappings = [prefix + chunks[0]]
        new_mappings.extend(chunks[1:-1])
        new_mappings.append(chunks[-1] + suffix)

        original_shot = shots[index]
        listener = choose_listener(
            card, original_shot, characters, atom.speaker, target.card_id, target.shot_no
        )
        if not listener:
            raise RuntimeError(f"LONG_DIALOGUE_LISTENER_UNAVAILABLE:{target.card_id}:镜头{target.shot_no}:{atom.speaker}")
        if body not in compact(original_shot):
            # Repair a legacy source/direct mismatch: the audit mapping owns the
            # verbatim dialogue, so restore it into the executable shot before
            # applying coverage. This never invents or rewrites words.
            first_line = append_dialogue_before_shot_end(
                original_shot, initial_dialogue_label(atom), chunks[0]
            )
        else:
            first_line = remove_duplicate_owner_before_source_cue(original_shot, atom)
            first_line = first_line.replace(body, chunks[0], 1)
            if suffix and suffix in first_line:
                first_line = first_line.replace(suffix, "", 1)
                if prefix.startswith("【") and suffix.startswith("】"):
                    first_line = first_line.replace(chunks[0], chunks[0] + "】", 1)
        extra_lines = []
        for offset, chunk in enumerate(chunks[1:], 1):
            trailing = suffix if offset == len(chunks) - 1 else ""
            if offset % 2 == 1:
                extra_lines.append(reaction_shot(atom, listener, chunk, handles, suffix=trailing))
            else:
                line = speaker_continuation_shot(atom, listener, chunk, handles)
                if trailing:
                    line = line.rstrip() + " " + trailing.lstrip("】")
                extra_lines.append(line)
        mappings[index:index + 1] = new_mappings
        shots[index:index + 1] = [first_line, *extra_lines]
        card = replace_mapping_block(card, mappings)
        card = replace_direct_shots(card, shots)
        write(path, card)
        split_count += len(chunks) - 1
    return split_count


def rewrite_reaction_coverage(cards_root: Path, atoms: dict[str, DialogueAtom], inventory_path: Path) -> tuple[int, list[str]]:
    characters, handles = inventory_maps(inventory_path)
    occurrences = scan(cards_root, atoms)
    changed = 0
    failures = []
    for group_id, items in occurrences.items():
        atom = atoms[items[0].atom_uid]
        if len(items) < 2:
            failures.append(f"{UNCUT_FAILURE_CODE}:{group_id}")
            continue
        # Odd coverage beats become listener/relevant-person reaction shots.
        for ordinal, item in enumerate(items):
            if ordinal % 2 == 0:
                continue
            path = Path(item.card_path)
            card = read(path)
            shots = direct_shot_lines(card)
            index = item.shot_no - 1
            if index >= len(shots):
                failures.append(f"LONG_DIALOGUE_SHOT_MISSING:{item.card_id}:镜头{item.shot_no}")
                continue
            current = shots[index]
            listener = choose_listener(
                card, current, characters, atom.speaker, item.card_id, item.shot_no
            )
            if not listener:
                failures.append(f"LONG_DIALOGUE_LISTENER_UNAVAILABLE:{item.card_id}:镜头{item.shot_no}")
                continue
            plain_mapping = compact(TAG_RE.sub("", item.mapping_text))
            body_pos = plain_mapping.find(item.spoken_fragment)
            suffix = plain_mapping[body_pos + len(item.spoken_fragment):] if body_pos >= 0 else ""
            replacement = reaction_shot(atom, listener, item.spoken_fragment, handles, suffix=suffix)
            shots[index] = replacement
            card = replace_direct_shots(card, shots)
            write(path, card)
            changed += 1
    return changed, failures


def build_ledger(cards_root: Path, atoms: dict[str, DialogueAtom], inventory_path: Path, split_count: int, reaction_count: int, prior_failures: list[str]) -> dict:
    occurrences = scan(cards_root, atoms)
    failures = list(prior_failures)
    entries = []
    actual_reaction_count = 0
    for group_id, items in occurrences.items():
        atom = atoms[items[0].atom_uid]
        reaction_shots = []
        rendered_items = []
        for item in items:
            card = read(Path(item.card_path))
            shots = direct_shot_lines(card)
            line = shots[item.shot_no - 1] if item.shot_no - 1 < len(shots) else ""
            is_reaction = is_reaction_line(line)
            if is_reaction:
                reaction_shots.append(f"{item.card_id}:镜头{item.shot_no}")
                actual_reaction_count += 1
            if item.preferred_seconds > MAX_SHOT_SECONDS + 0.01:
                failures.append(f"{UNCUT_FAILURE_CODE}:{item.card_id}:镜头{item.shot_no}")
            trailing_action = trailing_source_action(item.mapping_text, item.spoken_fragment)
            if is_reaction and trailing_action and "台词落下后镜头立即转接并完整拍清：" not in line:
                failures.append(f"LONG_DIALOGUE_TRAILING_ACTION_NOT_VISUALIZED:{item.card_id}:镜头{item.shot_no}")
            rendered_items.append({
                "card_id": item.card_id,
                "shot_no": item.shot_no,
                "spoken_fragment": item.spoken_fragment,
                "preferred_seconds": round(item.preferred_seconds, 3),
                "reaction_cut": is_reaction,
                "trailing_action": trailing_action,
            })
        if not reaction_shots:
            failures.append(f"LONG_DIALOGUE_NO_LISTENER_CUT:{group_id}:{atom.speaker}")
        entries.append({
            "atom_uid": atom.atom_uid,
            "occurrence_group_id": group_id,
            "speaker": atom.speaker,
            "voice_mark": atom.voice_mark,
            "preferred_seconds": round(atom.preferred_seconds, 3),
            "coverage_shots": rendered_items,
            "reaction_shots": reaction_shots,
            "status": "PASS" if reaction_shots and all(item.preferred_seconds <= MAX_SHOT_SECONDS + 0.01 for item in items) else "FAIL",
        })
    unique_failures = sorted(set(failures))
    return {
        "workflow_version": WORKFLOW_VERSION,
        "policy": POLICY_NAME,
        "speech_rate_default_cps": DEFAULT_CPS,
        "long_dialogue_threshold_seconds": LONG_DIALOGUE_SECONDS,
        "max_dialogue_visual_hold_seconds": MAX_SHOT_SECONDS,
        "long_dialogue_atoms": len(atoms),
        "long_dialogue_occurrence_groups": len(entries),
        "inserted_shots": split_count,
        "rewritten_reaction_shots": reaction_count,
        "reaction_shots": actual_reaction_count,
        "entries": entries,
        "hard_failures": unique_failures,
        "status": "PASS" if not unique_failures else "FAIL",
    }


def main() -> int:
    global LONG_DIALOGUE_SECONDS, TARGET_SHOT_SECONDS, MAX_SHOT_SECONDS
    global WORKFLOW_VERSION, POLICY_NAME, UNCUT_FAILURE_CODE
    global PERFORMANCE_BIBLE, STRICT_PERFORMANCE_BIBLE
    global CURRENT_EXCHANGE_LEDGER, STRICT_CURRENT_EXCHANGE
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--script-atoms", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--trigger-seconds", type=float, default=LONG_DIALOGUE_SECONDS)
    parser.add_argument("--target-seconds", type=float, default=TARGET_SHOT_SECONDS)
    parser.add_argument("--max-hold-seconds", type=float, default=MAX_SHOT_SECONDS)
    parser.add_argument("--workflow-version", default=WORKFLOW_VERSION)
    parser.add_argument("--policy-name", default=POLICY_NAME)
    parser.add_argument("--uncut-failure-code", default=UNCUT_FAILURE_CODE)
    parser.add_argument("--performance-bible")
    parser.add_argument("--strict-performance-bible", action="store_true")
    parser.add_argument("--exchange-ledger")
    parser.add_argument("--strict-current-exchange", action="store_true")
    args = parser.parse_args()
    if args.trigger_seconds <= 0 or args.target_seconds <= 0 or args.max_hold_seconds <= 0:
        parser.error("dialogue timing thresholds must be positive")
    if args.target_seconds > args.max_hold_seconds:
        parser.error("target-seconds cannot exceed max-hold-seconds")
    LONG_DIALOGUE_SECONDS = args.trigger_seconds
    TARGET_SHOT_SECONDS = args.target_seconds
    MAX_SHOT_SECONDS = args.max_hold_seconds
    WORKFLOW_VERSION = args.workflow_version
    POLICY_NAME = args.policy_name
    UNCUT_FAILURE_CODE = args.uncut_failure_code
    PERFORMANCE_BIBLE = load_performance_bible(Path(args.performance_bible) if args.performance_bible else None)
    STRICT_PERFORMANCE_BIBLE = args.strict_performance_bible
    CURRENT_EXCHANGE_LEDGER = exchange_pair.load_ledger(
        Path(args.exchange_ledger) if args.exchange_ledger else None
    )
    STRICT_CURRENT_EXCHANGE = args.strict_current_exchange
    if STRICT_PERFORMANCE_BIBLE and not PERFORMANCE_BIBLE:
        parser.error("--strict-performance-bible requires --performance-bible with character profiles")
    if STRICT_CURRENT_EXCHANGE and not CURRENT_EXCHANGE_LEDGER:
        parser.error("--strict-current-exchange requires --exchange-ledger")
    cards_root = Path(args.cards_root)
    atoms = load_atoms(Path(args.script_atoms), Path(args.inventory))
    if not args.apply:
        ledger = build_ledger(cards_root, atoms, Path(args.inventory), 0, 0, [])
    else:
        split_count = split_overlong_occurrences(cards_root, atoms, Path(args.inventory))
        reaction_count, failures = rewrite_reaction_coverage(cards_root, atoms, Path(args.inventory))
        ledger = build_ledger(cards_root, atoms, Path(args.inventory), split_count, reaction_count, failures)
    write(Path(args.ledger), json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in ledger.items() if key != "entries"}, ensure_ascii=False))
    return 0 if ledger["status"] == "PASS" else 41


if __name__ == "__main__":
    raise SystemExit(main())
