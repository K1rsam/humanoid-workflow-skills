"""Read a director's current work log and suggest the next assignments without modifying it."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
import unicodedata


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value.strip().splitlines()) != 1:
        raise ValueError(f"{label} 需要非空单行文字")
    return value.strip()


def _key(value):
    return unicodedata.normalize("NFKC", _text(value, "执行者标识")).casefold()


def validate_lanes(pairs):
    """Authors own contiguous runs in the selected episode order, including sparse selections."""
    assigned = {}
    for ep, author in pairs:
        if type(ep) is not int or ep <= 0 or ep in assigned:
            raise ValueError(f"集号须为唯一正整数，收到 {ep}")
        assigned[ep] = _key(author)
    seen, previous = set(), None
    for ep, actor in sorted(assigned.items()):
        if actor != previous and actor in seen:
            raise ValueError(f"第{ep}集作者负责范围不连续，按已选集序固定分段")
        seen.add(actor)
        previous = actor
    if not seen:
        raise ValueError("缺少实际分集")


def validate_issues(issues, *, closed=False):
    """One finding, author response and independent disposition per returned issue."""
    if not isinstance(issues, list) or any(not isinstance(i, dict) for i in issues):
        raise ValueError("issues 须逐项登记")
    seen = set()
    for item in issues:
        code = _text(item.get("id"), "退修项 id")
        if _key(code) in seen:
            raise ValueError(f"退修项编号重复 {code}")
        seen.add(_key(code))
        _text(item.get("finding"), f"{code} 定位与问题")
        for name in ("fix", "resolution"):
            if closed or name in item or (name == "fix" and "resolution" in item):
                detail = _text(item.get(name), f"{code} {name}")
                if _key(detail).strip("。！!.") in {"pass", "ok", "通过", "已改", "已修", "已解决", "待审", "todo"}:
                    raise ValueError(f"{code} {name} 须写本项实际改动或复核依据")
    return issues


def plan(first, last, writers, reviewers):
    """Create an editable starting log. Earlier lanes receive at most one extra episode."""
    if first < 1 or last < first or not writers or len(set(map(_key, writers))) != len(writers):
        raise ValueError("请提供有效集号范围和互不重复的作者")
    size, extra = divmod(last - first + 1, len(writers))
    rows = []
    for i, writer in enumerate(writers):
        for _ in range(size + (i < extra)):
            rows.append({"episode": first + len(rows), "author": writer, "status": "draft"})
    state = {"reviewers": reviewers, "episodes": rows}
    dispatch(state)
    return state


def dispatch(state):
    """Give at most one action to each actor. Only a separate checked receipt can lock an episode."""
    if not isinstance(state, dict) or not isinstance(state.get("episodes"), list):
        raise ValueError("调度表须含 episodes 列表")
    rows = state["episodes"]
    if any(not isinstance(r, dict) for r in rows):
        raise ValueError("按集登记进度")
    validate_lanes((r.get("episode"), r.get("author")) for r in rows)
    pool = state.get("reviewers")
    if not isinstance(pool, list) or len(set(map(_key, pool))) != len(pool):
        raise ValueError("reviewers 须为独审人员列表，执行主体不能重复")
    reviewers = {_key(x): x for x in pool}
    writers = {_key(r["author"]): r["author"] for r in rows}
    if writers.keys() & reviewers.keys():
        raise ValueError("本轮作者不能担任独审")
    lanes = defaultdict(lambda: defaultdict(list))
    waiting = []
    for row in sorted(rows, key=lambda r: r["episode"]):
        ep, author, status = row["episode"], _key(row["author"]), row.get("status")
        if status not in ("draft", "review", "repair", "pass"):
            raise ValueError(f"第{ep}集状态不明")
        for field in ("finisher", "repairer"):
            if field in row and _key(row[field]) != author:
                raise ValueError(f"第{ep}集整编和返修须由原作者负责")
        reviewer = _key(row["reviewer"]) if "reviewer" in row else None
        if (reviewer is not None or status in ("repair", "pass")) and reviewer not in reviewers:
            raise ValueError(f"第{ep}集缺登记在册的实际独审")
        issues = validate_issues(row.get("issues", []), closed=status == "pass")
        if status == "draft" and issues:
            raise ValueError(f"第{ep}集有退修历史，保留原问题并按实际阶段重新登记")
        if status == "repair" and not any("resolution" not in i for i in issues):
            raise ValueError(f"第{ep}集退修缺待解决的具体问题")
        if status == "review":
            if any("fix" not in i for i in issues):
                raise ValueError(f"第{ep}集仍有未修项，不可派复审")
            waiting.append((not issues, ep, reviewer))
        lanes[author][status].append(ep)
    actions, paused = [], []
    for author, work in lanes.items():
        if work["repair"] or len(work["review"]) >= 3:
            paused.append(writers[author])
        if work["repair"]:
            actions.append(dict(episode=work["repair"][0], actor=writers[author], action="repair"))
        elif len(work["review"]) < 3 and work["draft"]:
            actions.append(dict(episode=work["draft"][0], actor=writers[author], action="draft"))
    available = dict(reviewers)
    for initial, ep, reviewer in sorted(waiting):
        if reviewer is None:
            reviewer = next(iter(available), None)
        if reviewer in available:
            actions.append(dict(episode=ep, actor=available.pop(reviewer),
                                action="review" if initial else "recheck"))
    return {"actions": actions, "paused_authors": paused, "pending_reviews": len(waiting),
            "suggested_assistants": (len(writers) - 1) // 5}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("state", type=Path, nargs="?", help="当前分集进度 JSON")
    mode.add_argument("--plan", type=int, nargs=2, metavar=("FIRST", "LAST"))
    parser.add_argument("--writers", nargs="+")
    parser.add_argument("--reviewers", nargs="*", default=[])
    args = parser.parse_args()
    try:
        if args.plan:
            result = plan(*args.plan, args.writers, args.reviewers)
        else:
            if args.writers or args.reviewers:
                parser.error("已有进度请使用表内分工，不可另传人员")
            result = dispatch(json.loads(args.state.read_text(encoding="utf-8-sig")))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
