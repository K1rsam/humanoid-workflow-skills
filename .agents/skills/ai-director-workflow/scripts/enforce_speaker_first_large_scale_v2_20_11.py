#!/usr/bin/env python3
"""Prefer the active speaker, preserve justified reactions, and trim large scales."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import current_exchange_pair_v2_20_8 as exchange
import enforce_long_dialogue_reaction_cut as cards
import enforce_split_dialogue_owner as split_owner
import finalize_seedance_prompt as finalizer
import rebalance_single_relation_coverage_v2_20_5 as balance


MID_WIDE_RE = re.compile(r"(?:膝上|全身|半身)?中远景")
FULL_WIDE_RE = re.compile(r"大全景|大远景|(?<!中)远景|全景")
LARGE_RE = re.compile(r"大全景|大远景|中远景|(?<!中)远景|全景")
FOCAL_RE = re.compile(r"单人(?:反应)?(?:中近景|近景|特写)|clean\s*single|关系单人|dirty\s*OTS", re.I)
MULTI_RE = re.compile(r"双人|两人|三人|多人|群像|群体|关系中景|关系镜")
MOVEMENT_RE = re.compile(
    r"走进|进门|进入|走出|离开|走向|朝.+走|转身.+走|起身|站起|下台|上台|"
    r"走下|并肩|推门|领着|跟上|来到|下车|上车|行驶|驶入|驶离|穿过|跑|追"
)
SCENE_REVEAL_RE = re.compile(
    r"巨型会议大厅|长桌|墙上挂|桌上摆满|音乐震耳|灯光迷离|晨光透过|"
    r"众人坐在会议桌|人手各拿|城市夜景|厨房里传来|场地全貌|空间全貌"
)
GROUP_RE = re.compile(r"众人|所有人|全场|股东|高管|同学们|群体|人群|一片哗然|纷纷")
GROUP_EVENT_RE = re.compile(
    r"众人|所有人|全场|一片哗然|面面相觑|齐声|笑成一团|"
    r"部分股东|纷纷|一时安静|一静|齐刷刷"
)
OFFSCREEN_RE = re.compile(r"画外继续说：|(?:OV|VO|OS)[^：]{0,30}(?:继续说：|：)")
PUNCTUATION = "。！？!?\n"


def tagged(name: str, handles: dict[str, str]) -> str:
    return f"{name}@[{handles[name]}]" if name in handles else name


def _colon_positions(text: str) -> list[int]:
    """Return dialogue-like colons, ignoring rendered-text brackets."""
    result: list[int] = []
    bracket_depth = 0
    for index, char in enumerate(text):
        if char == "【":
            bracket_depth += 1
        elif char == "】":
            bracket_depth = max(0, bracket_depth - 1)
        elif char in "：:" and bracket_depth == 0:
            result.append(index)
    return result


def _clause_start(text: str, colon: int, floor: int) -> int:
    positions = [text.rfind(mark, floor, colon) for mark in PUNCTUATION]
    return max([floor - 1, *positions]) + 1


def _nonoverlap_names(text: str, names: list[str]) -> list[str]:
    candidates: list[tuple[int, int, str]] = []
    for name in names:
        for match in re.finditer(re.escape(name), text):
            candidates.append((match.start(), match.end(), name))
    selected: list[tuple[int, int, str]] = []
    for start, end, name in sorted(candidates, key=lambda item: (item[0], -(item[1] - item[0]))):
        if any(start < kept_end and end > kept_start for kept_start, kept_end, _ in selected):
            continue
        selected.append((start, end, name))
    return [name for _, _, name in selected]


def dialogue_turns(mapping: str, names: list[str]) -> list[dict]:
    """Find source dialogue owners using the first subject in each dialogue clause."""
    plain = exchange.TAG_RE.sub("", mapping)
    colons = _colon_positions(plain)
    turns: list[dict] = []
    previous_colon = -1
    for order, colon in enumerate(colons):
        start = _clause_start(plain, colon, previous_colon + 1)
        prefix = plain[start:colon]
        owner = split_owner.dialogue_owner(prefix + "：", names)
        previous_colon = colon
        if not owner:
            continue
        speaker, voice = owner
        speakers = [speaker]
        if "齐声" in prefix:
            speakers = _nonoverlap_names(prefix, names) or speakers

        next_colon = colons[order + 1] if order + 1 < len(colons) else len(plain)
        next_start = _clause_start(plain, next_colon, colon + 1) if next_colon < len(plain) else len(plain)
        body = plain[colon + 1:next_start].strip()
        for visible_speaker in speakers:
            turns.append(
                {
                    "speaker": visible_speaker,
                    "voice": voice if visible_speaker == speaker else "",
                    "body": body,
                    "prefix": prefix,
                }
            )
    result: list[dict] = []
    for turn in turns:
        if result and turn["speaker"] == result[-1]["speaker"] and turn["body"] == result[-1]["body"]:
            continue
        result.append(turn)
    return result


def shot_owner_name(line: str, handles: dict[str, str]) -> str | None:
    return exchange.plain_name(balance.shot_owner(line, handles)) or None


def add_visual_center(line: str, speakers: list[str], handles: dict[str, str]) -> str:
    tokens = [tagged(name, handles) for name in speakers]
    if len(tokens) == 1:
        clause = f"以{tokens[0]}为清晰发言主体，其开口时口型、眼神和微动作可读；"
    else:
        joined = "、".join(tokens)
        clause = f"以{joined}为共同发言视觉中心，按开口顺序短促转移清晰焦点；"
    match = re.search(r"[，,]", line)
    if match:
        return line[:match.end()] + clause + line[match.end():]
    return line + "；" + clause


def clean_speaker_line(shot_no: int, speaker: str, mapping: str, handles: dict[str, str]) -> str:
    token = tagged(speaker, handles)
    return (
        f"镜头{shot_no}：{token}单人近景，固定clean single，不带任何人物前景肩；"
        f"摄影机保持当前空间方向与交流轴同侧，只让{token}承担本镜可见表演；"
        "继承上一镜已建立的人物位置、朝向、手部、道具、视线与动作阶段。"
        f"{token}视线落向当前受话者，按当前情绪强度开口，口型清楚。"
        f"{mapping} 镜头收在发言落点后的真实表情与视线状态。"
    )


def multi_speaker_line(shot_no: int, speakers: list[str], mapping: str, handles: dict[str, str]) -> str:
    tokens = [tagged(name, handles) for name in speakers]
    joined = "、".join(tokens)
    return (
        f"镜头{shot_no}：当前发言组的双人或群像中景，固定在已建立的空间轴同侧；"
        f"以{joined}为发言视觉中心，用共同发言与焦点转移承担本镜关系价值，按开口顺序短促转移清晰焦点，"
        "未开口者嘴唇保持静止；继承上一镜的人物位置、姿态、道具与视线，不重排站位。"
        f"{mapping} 镜头收在最后一句发言或后续动作完成后的真实状态。"
    )


def group_context(mapping: str, speakers: list[str], names: list[str]) -> bool:
    if len(speakers) > 1 or GROUP_EVENT_RE.search(mapping):
        return True
    plain = exchange.TAG_RE.sub("", mapping)
    first_colon = min(_colon_positions(plain) or [len(plain)])
    trailing = plain[first_colon + 1:]
    # A character merely mentioned inside dialogue is not a visible group
    # action.  Only an explicit post-line sentence led by another character
    # keeps the shot relational (for example: "...！李俊抱着胳膊").
    for stop in PUNCTUATION:
        offset = 0
        while True:
            position = trailing.find(stop, offset)
            if position < 0:
                break
            suffix = trailing[position + 1:].lstrip()
            led_by = _nonoverlap_names(suffix[:24], names)
            if led_by and led_by[0] not in speakers and suffix.startswith(led_by[0]):
                return True
            offset = position + 1
    return False


def shrink_scale(line: str, speaker: str | None, handles: dict[str, str], group: bool) -> str:
    head = re.split(r"[。；]", line, maxsplit=1)[0]
    if MID_WIDE_RE.search(head):
        line = MID_WIDE_RE.sub("群像中景" if group else "中景", line, count=1)
    elif FULL_WIDE_RE.search(head):
        line = FULL_WIDE_RE.sub("群像中景" if group else "人物中景", line, count=1)
    if speaker and not OFFSCREEN_RE.search(line) and "发言视觉中心" not in line and "清晰发言主体" not in line:
        line = add_visual_center(line, [speaker], handles)
    return line


def protected_reaction_shots(long_ledger_path: Path | None, impact_ledger_path: Path | None) -> set[tuple[str, int]]:
    protected: set[tuple[str, int]] = set()
    if long_ledger_path and long_ledger_path.exists():
        payload = json.loads(long_ledger_path.read_text(encoding="utf-8"))
        protected.update(
            (item["card_id"], int(item["shot_no"]))
            for entry in payload.get("entries", [])
            for item in entry.get("coverage_shots", [])
            if item.get("reaction_cut")
        )
    if impact_ledger_path and impact_ledger_path.exists():
        payload = json.loads(impact_ledger_path.read_text(encoding="utf-8"))
        protected.update(
            (card_id, int(shot_no))
            for card_id, card in payload.get("cards", {}).items()
            for claim in card.get("impact_claims", [])
            if claim.get("reaction_requirement") == "REQUIRED"
            for shot_no in claim.get("coverage_shots", [])
        )
    return protected


def enforce(
    cards_root: Path,
    inventory: Path,
    apply: bool,
    long_ledger_path: Path | None = None,
    impact_ledger_path: Path | None = None,
) -> dict:
    registry = finalizer.parse_inventory(inventory.read_text(encoding="utf-8"))
    handles = {item.surface: item.handle for item in registry if item.typ == "CH"}
    names = sorted(handles, key=lambda value: (-len(value), value))
    paths = sorted(cards_root.glob("EP*/*.raw.md"), key=balance.card_key)
    protected = protected_reaction_shots(long_ledger_path, impact_ledger_path)
    baseline_large = 0
    final_large = 0
    converted: list[dict] = []
    retained: list[dict] = []
    speaker_reframed: list[dict] = []

    for path in paths:
        card = path.read_text(encoding="utf-8")
        mappings = cards.mapping_entries(card)
        shots = cards.direct_shot_lines(card)
        for index, original_line in enumerate(shots):
            mapping = mappings[index] if index < len(mappings) else ""
            line = original_line
            original_head = re.split(r"[。；]", original_line, maxsplit=1)[0]
            was_large = bool(LARGE_RE.search(original_head))
            turns = [turn for turn in dialogue_turns(mapping, names) if not turn["voice"]]
            speakers: list[str] = []
            for turn in turns:
                if turn["speaker"] not in speakers:
                    speakers.append(turn["speaker"])

            is_protected_reaction = (path.stem.removesuffix(".raw"), index + 1) in protected
            if speakers and not OFFSCREEN_RE.search(line) and not is_protected_reaction:
                owner = shot_owner_name(line, handles)
                all_owned = len(speakers) == 1 and owner == speakers[0]
                explicit = all(
                    tagged(name, handles) in line
                    and re.search(r"发言视觉中心|清晰发言主体", line)
                    for name in speakers
                )
                if not all_owned and not explicit:
                    needs_group = group_context(mapping, speakers, names)
                    if needs_group and (MULTI_RE.search(original_head) or was_large):
                        line = add_visual_center(line, speakers, handles)
                        change = "EXISTING_GROUP_SHOT_SPEAKER_CENTERED"
                    elif needs_group:
                        line = multi_speaker_line(index + 1, speakers, mapping, handles)
                        change = "WRONG_OWNER_TO_SPEAKER_LED_GROUP"
                    else:
                        line = clean_speaker_line(index + 1, speakers[0], mapping, handles)
                        change = "WRONG_OWNER_TO_SPEAKER_CLEAN_CLOSEUP"
                    speaker_reframed.append(
                        {
                            "episode": path.parent.name,
                            "card": path.stem,
                            "shot": index + 1,
                            "speakers": speakers,
                            "previous_visual_owner": owner or "",
                            "change": change,
                        }
                    )

            if was_large:
                baseline_large += 1
                movement_required = bool(MOVEMENT_RE.search(mapping))
                scene_reveal_required = bool(SCENE_REVEAL_RE.search(mapping))
                current_head = re.split(r"[。；]", line, maxsplit=1)[0]
                if movement_required or scene_reveal_required:
                    retained.append(
                        {
                            "episode": path.parent.name,
                            "card": path.stem,
                            "shot": index + 1,
                            "reason": "MOVEMENT_GEOGRAPHY" if movement_required else "SCENE_REVEAL",
                        }
                    )
                elif LARGE_RE.search(current_head):
                    line = shrink_scale(line, speakers[0] if speakers else None, handles, bool(GROUP_RE.search(mapping)))
                    converted.append(
                        {
                            "episode": path.parent.name,
                            "card": path.stem,
                            "shot": index + 1,
                            "speaker": speakers[0] if speakers else "",
                            "change": "LARGE_SCALE_TO_SPEAKER_OR_GROUP_MEDIUM",
                        }
                    )
                final_head = re.split(r"[。；]", line, maxsplit=1)[0]
                final_large += int(bool(LARGE_RE.search(final_head)))
            shots[index] = line
        if apply:
            path.write_text(cards.replace_direct_shots(card, shots), encoding="utf-8")

    reduction = baseline_large - final_large
    failures = []
    if baseline_large and reduction <= 0:
        failures.append({"code": "NONESSENTIAL_LARGE_SCALE_NOT_REDUCED"})
    return {
        "workflow_version": "2.20.11",
        "policy": "SPEAKER_FIRST_WITH_LARGE_SCALE_NECESSITY_GATE",
        "status": "PASS" if not failures else "FAIL",
        "baseline_large_scale_shots": baseline_large,
        "final_large_scale_shots": final_large,
        "reduced_large_scale_shots": reduction,
        "reduction_ratio": round(reduction / max(1, baseline_large), 6),
        "speaker_first_reframed_shots": speaker_reframed,
        "speaker_first_reframed_count": len(speaker_reframed),
        "protected_reaction_shots": len(protected),
        "converted_shots": converted,
        "retained_large_scale_shots": retained,
        "hard_failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cards-root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--long-ledger")
    parser.add_argument("--impact-ledger")
    parser.add_argument("--ledger")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    payload = enforce(
        Path(args.cards_root),
        Path(args.inventory),
        args.apply,
        Path(args.long_ledger) if args.long_ledger else None,
        Path(args.impact_ledger) if args.impact_ledger else None,
    )
    if args.ledger:
        Path(args.ledger).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload["status"] == "PASS" else 70


if __name__ == "__main__":
    raise SystemExit(main())
