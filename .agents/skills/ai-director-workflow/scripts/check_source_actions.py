"""Locate ordered evidence of source-critical actions in visible shot prose."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from apply_layout_bindings_v2_26 import source_fragments
from humanoid_prompt_quality import SHOT_LINE


SCENE = re.compile(r"^(\d+)\s*[-－]\s*(\d+)(?=\s|$|[：:｜|])")
EPISODE = re.compile(r"^第\s*(\d+)\s*集")
SPOKEN_SOURCE = re.compile(r"^[\w·]{1,15}(?:[（(][^）)]{0,20}[）)])?[：:]")
BRACKETS = {"“": "”", "‘": "’", "「": "」", "『": "』", '"': '"', "'": "'", "【": "】"}
NON_ACTION = re.compile(
    r"没有|并未|尚未|并非|没能|没来得及|未曾|还没|差点|差一点|险些|不曾|不肯|不愿|未能|"
    r"还未|并不|不再|(?:未|没|不去|不想|不敢|不许|不准|不要|(?<!分)别|不)(?:把|将|摘|放|搁|推|交|递|拿|接|松)|"
    r"将要|正要|刚要|就要|准备|打算|想要|想象|想起|仿佛|假如|计划|待会|下一镜|将会|企图|"
    r"明天|稍后再|等会|还没有|未必|并没有|(?:将|会|欲|想|要)(?:摘下|放下|递出|接过|推回|搁在)|"
    r"试图|本想|想把|想将|要把|要将|欲将|欲把|要求|如果|打消了|收住了"
)
BINDING = re.compile(r"[@＠]?\[[^\]\r\n]*\]")
CAST = re.compile(r"^([^\s@：:]{1,20})是@\[[^\]]+CH\]。?$")


def literal_options(value):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not value or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        raise ValueError("actor 和每个 terms 项须为非空词或同义词数组")
    return re.compile("|".join(re.escape(item.strip()) for item in sorted(value, key=len, reverse=True)))


def visible_parts(text):
    # Replace quotes and reference keys with spaces; do not join two unrelated words.
    text = BINDING.sub(" ", text)
    stack = []
    output = []
    for char in text:
        if stack and char == stack[-1]:
            stack.pop()
        elif char in BRACKETS:
            stack.append(BRACKETS[char])
        elif not stack:
            output.append(char)
            continue
        output.append(" ")
    # For unquoted speech we have no reliable end delimiter on this shot line.
    # Defer material after the label to semantic review.
    picture_text = re.split(r"[：:]", "".join(output), maxsplit=1)[0]
    for picture in re.split(r"[。；;！!？?\n]", picture_text):
        if picture.strip():
            yield picture


def source_scene_ids(lines):
    scene = None
    result = []
    for line in lines:
        if match := EPISODE.match(line.strip()):
            scene = f"{int(match[1])}-1"
        if match := SCENE.match(line.strip()):
            scene = f"{int(match[1])}-{int(match[2])}"
        result.append(scene)
    return result


def shot_evidence(storyboard):
    lines, fragments = source_fragments(storyboard)
    by_scene = defaultdict(list)
    cast = defaultdict(set)
    for fragment in fragments:
        _, scene, clip = fragment["key"]
        for index in range(fragment["begin"], fragment["end"]):
            raw = lines[index].strip()
            if alias := CAST.fullmatch(raw):
                cast[scene].add(alias[1])
            if shot := SHOT_LINE.fullmatch(raw):
                for sentence in visible_parts(shot[2]):
                    by_scene[scene].append((index + 1, clip, int(shot[1]), sentence))
    return by_scene, cast


def locate(sentences, actor, terms, after, cast):
    for sentence_no, (line, clip, shot, sentence) in enumerate(sentences):
        if (line, sentence_no) < after[:2] or NON_ACTION.search(sentence):
            continue
        for subject in actor.finditer(sentence):
            cursor = subject.end()
            start = None
            for term in terms:
                match = term.search(sentence, cursor)
                if not match:
                    break
                if start is None:
                    start = match.start()
                cursor = match.end()
            else:
                intervening = sentence[subject.end():start]
                # “望了某人一眼” has an explicit object. A second actor after that
                # phrase still makes the unlabelled action ambiguous.
                for name in cast:
                    if not actor.search(name):
                        intervening = re.sub(
                            r"(?:看|瞥|望|扫)了?\s*" + re.escape(name) + r"\s*一眼", "", intervening)
                other_named = any(name in intervening for name in cast if not actor.search(name))
                if not other_named and (line, sentence_no, start) >= after:
                    return (line, sentence_no, cursor), {
                        "line": line, "clip": clip, "shot": shot, "evidence": sentence[subject.start():cursor]}
    return None


def audit(source, storyboard, spec):
    if not isinstance(spec, dict) or not isinstance(spec.get("checks"), list) or not spec["checks"]:
        raise ValueError("checks 需要至少一个已摘录的关键动作")
    digest = sha256(source).hexdigest()
    if spec.get("source_sha256") != digest:
        raise ValueError("锁定源文本哈希不符")
    lines = source.decode("utf-8-sig").splitlines()
    scenes = source_scene_ids(lines)
    by_scene, cast = shot_evidence(storyboard.decode("utf-8-sig"))
    cursor = (0, 0, 0)
    last_source_line = 0
    results = []
    for row in spec["checks"]:
        if not isinstance(row, dict):
            raise ValueError("关键动作记录须为对象")
        scene, number, quote = row["scene"], row["line"], row["quote"]
        if not isinstance(scene, str) or not re.fullmatch(r"\d+-\d+", scene):
            raise ValueError("scene 需要规范的集-场编号")
        if type(number) is not int or not (1 <= number <= len(lines)) or number < last_source_line:
            raise ValueError("源行越界或记录未按源序排列")
        if not isinstance(quote, str) or not quote.strip() or quote not in lines[number - 1]:
            raise ValueError(f"第 {number} 行没有原文证据")
        if scenes[number - 1] != scene or SPOKEN_SOURCE.match(lines[number - 1].strip()):
            raise ValueError(f"第 {number} 行不是该场的动作证据，请检查锁定文本及场号")
        last_source_line = number
        target = row.get("storyboard_scene", scene)
        if not isinstance(target, str) or not re.fullmatch(r"\d+-\d+", target) or target.split("-")[0] != scene.split("-")[0]:
            raise ValueError("storyboard_scene 须为本集已批准的场号")
        if not isinstance(row["terms"], list) or not row["terms"]:
            raise ValueError("terms 需要指定可见动作及结果的有序词组")
        match = locate(by_scene[target], literal_options(row["actor"]),
                       [literal_options(term) for term in row["terms"]], cursor, cast[target])
        result = {"scene": scene, "storyboard_scene": target, "source_line": number, "quote": quote}
        if match is None:
            result["status"] = "REVIEW"
        else:
            cursor, evidence = match
            result.update(status="LOCATED", **evidence)
        results.append(result)
    pending = sum(row["status"] == "REVIEW" for row in results)
    return {"status": "REVIEW" if pending else "LOCATED", "source_sha256": digest,
            "storyboard_sha256": sha256(storyboard).hexdigest(), "review_count": pending,
            "checks": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("source", "storyboard", "checks"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    try:
        report = audit(args.source.read_bytes(), args.storyboard.read_bytes(),
                       json.loads(args.checks.read_text(encoding="utf-8-sig")))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "INVALID", "detail": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False))
    return 2 if report["review_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
