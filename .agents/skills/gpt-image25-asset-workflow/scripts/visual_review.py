"""V12 review evidence. These checks do not decide whether a picture is beautiful."""
from __future__ import annotations

import re
import unicodedata

PROTOCOL = "humanoid-review/v12"
MODES = ("thumbnail", "native", "cast", "continuity", "layout")
PANELS = ("front_body", "side_body", "back", "front_face", "angled_face")
# Include admitted contradictions in otherwise passing reviews. Avoid treating
# single adjectives or a mention of an old problem as a negative verdict.
UNRESOLVED = re.compile(
    r"需(?:要)?返修|待(?:修复|返工|核实|补图)|无法确认|看不清|难以辨认|"
    r"(?:本图|本板|成图|当前|实图|仍然|依然|仍|实际).{0,16}"
    r"(?:不符|缺失|未体现|未画出|未呈现|漏画|挡住嘴|遮住嘴|露出整头|出现整头|不一致)"
)


def normalized(value):
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[\W_\d]+", "", value)


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _check(value, reason):
    if not value:
        raise ValueError("VISUAL_REVIEW: " + reason)


def check_notes(quality):
    """Reject a sentence recycled as independent evidence. Also useful on archived records."""
    seen = {}
    for name, item in quality["checks"].items():
        if item["status"] != "pass":
            continue
        key = normalized(item["note"])
        _check(key not in seen, f"{quality['asset_id']} 同图验收评语重复 {seen.get(key)} / {name}")
        _check(len(key) >= 6, f"{quality['asset_id']} 缺少实图观察 {name}")
        seen[key] = name
    return tuple(sorted(seen))


def validate_visual_review(review, image_sha256, *, row=None, pilot=False):
    """Verify a passing visual assessment against the actual target and director anchors.

    Formal boards must also account for every individual view. A review with
    unclear evidence is retained by the caller as pending and never adopted.
    """
    _check(isinstance(review, dict), "缺少五项实图复核")
    _check(isinstance(image_sha256, str) and re.fullmatch("[a-f0-9]{64}", image_sha256)
           and review.get("sha256") == image_sha256, "实审图哈希与本次成图不符")
    seen = set()
    for mode in MODES:
        entry = review.get(mode)
        _check(isinstance(entry, dict), f"缺少 {mode} 实审证据")
        _check(entry.get("status") == "pass", f"{mode} 未通过或看不清，待复核")
        note = entry.get("observation")
        _check(_nonempty(entry.get("location")) and _nonempty(note)
               and len(normalized(note)) >= 6, f"{mode} 需标记具体画面位置和观察")
        _check(normalized(note) not in seen, f"{mode} 复用了其他视图的评语")
        _check(not UNRESOLVED.search(note), f"{mode} 仍有未解决的画面问题")
        seen.add(normalized(note))
    if row is not None:
        plan = row.get("casting_design") or {}
        for name in ("keep", "change"):
            _check(_nonempty(plan.get(name)) and review.get(name) == plan[name],
                   f"{row.get('reference')} 验收未对应定稿 {name}")
        for mode in MODES:
            note = review[mode]["observation"]
            _check(note not in row.get("prompt", "") and note not in (plan["keep"], plan["change"]),
                   f"{mode} 不能照抄设计或提示词代替实图观察")
    if not pilot:
        _check(all(_nonempty(review.get(name)) for name in ("keep", "change")),
               "正式验收缺少应保留与应改变的设计")
        panels = review.get("panels")
        _check(isinstance(panels, dict) and set(panels) == set(PANELS), "须逐格记录五视图")
        for name in PANELS:
            note = panels[name]
            _check(_nonempty(note) and len(normalized(note)) >= 4
                   and not UNRESOLVED.search(note) and normalized(note) not in seen,
                   f"{name} 缺少独立可见证据或仍有缺陷")
            seen.add(normalized(note))
    return tuple(sorted(seen))


def check_face_windows(master, size, region_boxes):
    """Face locks must be bounded by separately inspected hair and collar strips."""
    _check(master.get("board_layout") == "five_view", "新角色母版需正式五视图")
    faces, hair, collars = [region_boxes(master.get(key), size, 2, "five_view")
                            for key in ("face_regions", "hair_regions", "collar_regions")]
    for index, (face, top, bottom) in enumerate(zip(faces, hair, collars), 1):
        _check(top[3] <= face[1] and face[3] <= bottom[1]
               and max(top[0], face[0], bottom[0]) < min(top[2], face[2], bottom[2]),
               f"右栏第{index}格锁脸框须位于发区与领区之间且横向对应")
        # Do not allow a one-pixel or full-panel lock to stand for facial evidence.
        _check(face[2] - face[0] >= size[0] / 20 and face[3] - face[1] >= size[1] / 10,
               f"右栏第{index}格锁脸框未覆盖足够五官区域")
