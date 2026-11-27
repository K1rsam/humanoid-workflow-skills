#!/usr/bin/env python3
"""Compile explicit speaker ownership for dialogue continued in later shots/cards.

This pass runs after raw card compilation and before asset finalization. It never
changes the audit/source zone. When one source dialogue atom is split across two
or more shot mappings, every later spoken fragment is prefixed in the executable
shot with an explicit owner, for example:

    陈清泉@[陈清泉CH]：提前让秘书去把她最近的情况调了出来……

The postfix CH tag belongs only to the ownership label. Spoken words remain
verbatim and tag-free.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path

import finalize_seedance_prompt as finalizer


EXEC_MARKER = "【Seedance直接执行区｜整段复制】"
AUDIT_MAP_RE = re.compile(
    r"分镜原文映射：\s*(.*?)\s*抽卡时长：\d+秒",
    re.S,
)
SHOT_MAP_RE = re.compile(r"(?m)^镜头(\d+)：(.*?)(?=\n镜头\d+：|\Z)", re.S)
SHOT_LINE_RE = re.compile(r"(?m)^镜头(\d+)：.*$")
VOICE_MARKS = ("OV", "VO", "OS")


@dataclass
class Occurrence:
    atom_uid: str
    card_id: str
    card_path: str
    shot_no: int
    fragment: str
    atom_start: int
    speaker: str
    voice_mark: str
    owner_label: str


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def card_sort_key(path: Path) -> tuple[int, int, int]:
    card_id = path.name.removesuffix(".raw.md") if path.name.endswith(".raw.md") else path.stem
    match = re.fullmatch(r"(\d+)-(\d+)([A-Z])", card_id)
    if not match:
        return (10**9, 10**9, 10**9)
    return (int(match.group(1)), int(match.group(2)), ord(match.group(3)) - ord("A"))


def mapped_shots(card: str) -> list[tuple[int, str]]:
    match = AUDIT_MAP_RE.search(card.split(EXEC_MARKER, 1)[0])
    if not match:
        return []
    result = []
    for shot in SHOT_MAP_RE.finditer(match.group(1).strip()):
        fragment = re.sub(r"\s+", "", shot.group(2))
        if fragment:
            result.append((int(shot.group(1)), fragment))
    return result


def dialogue_owner(atom_text: str, characters: list[str]) -> tuple[str, str] | None:
    colon = atom_text.find("：")
    if colon < 0:
        colon = atom_text.find(":")
    if colon < 0:
        return None
    prefix = atom_text[:colon]
    candidates = []
    for name in characters:
        index = prefix.find(name)
        if index >= 0:
            candidates.append((index, -len(name), name))
    if not candidates:
        return None
    index, _, speaker = min(candidates)
    before = prefix[:index]
    after = prefix[index + len(speaker):]
    voice = ""
    for mark in VOICE_MARKS:
        if before.endswith(mark) or after.startswith(mark):
            voice = mark
            break
    return speaker, voice


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", finalizer.TAG_RE.sub("", text))


def compact(text: str) -> str:
    """Remove layout whitespace while preserving explicit asset handles."""
    return re.sub(r"\s+", "", text)


def owner_present(text: str, occurrence: Occurrence) -> bool:
    """Accept the base owner label and explicit on/off-screen continuation cues."""
    work = compact(text)
    base = occurrence.owner_label[:-1] if occurrence.owner_label.endswith("：") else occurrence.owner_label
    pattern = re.escape(base) + r"(?:画外继续说|继续说|画外说)?：" + re.escape(occurrence.fragment)
    return bool(re.search(pattern, work))


def discover(cards_root: Path, atoms_path: Path, inventory_path: Path) -> list[Occurrence]:
    registry = finalizer.parse_inventory(read(inventory_path))
    characters = sorted({asset.surface for asset in registry if asset.typ == "CH"}, key=lambda x: (-len(x), x))
    handles = {asset.surface: asset.handle for asset in registry if asset.typ == "CH"}
    atoms_payload = json.loads(read(atoms_path))
    atoms = atoms_payload.get("atoms", atoms_payload if isinstance(atoms_payload, list) else [])
    dialogue_atoms = []
    current_episode = ""
    for atom in atoms:
        text = normalize(str(atom.get("text", "")))
        episode_match = re.fullmatch(r"第(\d+)集", text)
        if episode_match:
            current_episode = f"EP{int(episode_match.group(1)):03d}"
        owner = dialogue_owner(text, characters)
        if owner and text:
            dialogue_atoms.append((str(atom.get("atom_uid", "")), current_episode, text, owner[0], owner[1]))

    all_occurrences: dict[str, list[Occurrence]] = {}
    cards = sorted(cards_root.glob("EP*/*.raw.md"), key=card_sort_key)
    for card_path in cards:
        card_id = card_path.name.removesuffix(".raw.md")
        card_episode = card_path.parent.name
        card = read(card_path)
        for shot_no, fragment in mapped_shots(card):
            matches = []
            for atom_uid, source_episode, atom_text, speaker, voice in dialogue_atoms:
                if source_episode and source_episode != card_episode:
                    continue
                start = atom_text.find(fragment)
                if start >= 0:
                    matches.append((len(atom_text), atom_uid, atom_text, start, speaker, voice))
                else:
                    embedded = fragment.find(atom_text)
                    if embedded >= 0:
                        matches.append((len(atom_text), atom_uid, atom_text, 0, speaker, voice))
            if not matches:
                continue
            _, atom_uid, _, start, speaker, voice = max(matches)
            handle = handles.get(speaker)
            owner_label = f"{voice}{speaker}@[{handle}]：" if handle else f"{voice}{speaker}："
            occurrence = Occurrence(
                atom_uid=atom_uid,
                card_id=card_id,
                card_path=str(card_path),
                shot_no=shot_no,
                fragment=fragment,
                atom_start=start,
                speaker=speaker,
                voice_mark=voice,
                owner_label=owner_label,
            )
            all_occurrences.setdefault(atom_uid, []).append(occurrence)

    required = []
    for occurrences in all_occurrences.values():
        distinct = {(item.card_id, item.shot_no, item.atom_start) for item in occurrences}
        starts = {item.atom_start for item in occurrences}
        if len(distinct) < 2 or len(starts) < 2:
            continue
        first_start = min(starts)
        required.extend(item for item in occurrences if item.atom_start > first_start)
    required.sort(key=lambda item: (*card_sort_key(Path(item.card_path)), item.shot_no, item.atom_start))
    return required


def patch_card(card: str, occurrence: Occurrence) -> tuple[str, bool]:
    audit, direct = card.split(EXEC_MARKER, 1)
    changed = False
    output = []
    for line in direct.splitlines(keepends=True):
        match = re.match(rf"镜头{occurrence.shot_no}：", line)
        if not match:
            output.append(line)
            continue
        compact_line = compact(line)
        if owner_present(compact_line, occurrence):
            output.append(line)
            continue
        raw_fragment = occurrence.fragment
        index = normalize(line).find(raw_fragment)
        if index < 0:
            output.append(line)
            continue
        # Raw workflow cards do not contain tags before this pass; use a direct
        # exact replacement to preserve all source punctuation and whitespace.
        plain_fragment = re.sub(r"\s+", "", raw_fragment)
        if plain_fragment in line:
            line = line.replace(plain_fragment, occurrence.owner_label + plain_fragment, 1)
            changed = True
        output.append(line)
    return audit + EXEC_MARKER + "".join(output), changed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--script-atoms", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    cards_root = Path(args.cards_root)
    required = discover(cards_root, Path(args.script_atoms), Path(args.inventory))
    failures = []
    applied = 0
    for item in required:
        path = Path(item.card_path)
        card = read(path)
        audit_before = card.split(EXEC_MARKER, 1)[0]
        patched, changed = patch_card(card, item)
        if changed and args.apply:
            write(path, patched)
            applied += 1
            card = patched
        direct = card.split(EXEC_MARKER, 1)[1]
        shot_line = next((line for line in direct.splitlines() if line.startswith(f"镜头{item.shot_no}：")), "")
        if not owner_present(shot_line, item):
            failures.append(f"{item.card_id}:镜头{item.shot_no}:{item.speaker}")
        if card.split(EXEC_MARKER, 1)[0] != audit_before:
            failures.append(f"AUDIT_CHANGED:{item.card_id}")

    ledger = {
        "workflow_version": "2.19.9",
        "policy": "SPLIT_DIALOGUE_CONTINUATION_EXPLICIT_OWNER",
        "required_continuations": len(required),
        "applied_changes": applied,
        "entries": [asdict(item) for item in required],
        "hard_failures": failures,
        "status": "PASS" if not failures else "FAIL",
    }
    write(Path(args.ledger), json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(ledger, ensure_ascii=False))
    return 0 if not failures else 31


if __name__ == "__main__":
    raise SystemExit(main())
