"""Shared Humanoid prompt opening and checks for explicit on-camera bindings."""
from __future__ import annotations

import json
import re
from pathlib import Path


OPENING = "全程无BGM，无字幕。"
PREFIX_LINE = re.compile(r"(?m)^(前缀[：:])([^\r\n]*)")
SHOT_LINE = re.compile(r"(?m)^镜头[ \t]*(\d+)[ \t]*[：:][ \t]*([^\r\n]*)")
LITERAL_TEXT = (
    r'“[^”\r\n]*”|‘[^’\r\n]*’|「[^」\r\n]*」|『[^』\r\n]*』|"[^"\r\n]*"'
    r"|【(?:屏幕文字|屏幕内容|手机内容|UI文字)[：:][^】\r\n]*】"
)
VISUAL_TEXT_TOKEN = re.compile(
    r"@\[(?P<name>[^\[\]\r\n]+?)(?P<kind>CH|SC|PR|SE)\]"
    rf"|{LITERAL_TEXT}"
)
CATEGORY_PREFIX = re.compile(r"^(?:(?:角色|场景|道具)[-－—])+")
VAGUE_SHOT = {"同上", "接上", "延续", "继续", "略", "反应", "特写", "近景", "中景", "全景", "固定", "推进"}
UNNAMED_SUBJECT = re.compile(
    r"^(?:(?:\w{0,4}(?:景|特写)|固定机位|摄影机跟拍|镜头跟着|从[^，。：；\n]{1,16}(?:推镜|缓推|推进))"
    r"[，。：；、\s]+)*"
    r"(?:他们|她们|它们|他|她|它|此人|对方|两人)"
    r"(?=$|[，。；：、/\s的抬低伸回转走跑跪起躺坐看把将握拿接跌停开点沉盯说答听倒靠紧])"
)
VOICE_ONLY = re.compile(
    r"^(?:画外(?:声|音)?|旁白|[^，。；：:\n]{1,24}(?:OS|VO|OV|[（(]画外[）)]|画外继续说|画外说))"
    r"\s*[：:，。]?\s*$",
    re.IGNORECASE,
)
CONFLICTING_SOUND_OR_CAPTIONS = re.compile(
    r"(?:^|[。；，;,\n])\s*(?:(?:BGM|背景音乐|配乐|字幕)[：:]"
    r"(?![ \t]*(?:无|关闭|禁用|不(?:添加|使用|生成)))"
    r"|(?:添加|加上|加入|配上|淡入|叠加)(?:轻柔的|低沉的|一段|一行|一组)?(?:BGM|背景音乐|配乐|字幕))",
    re.IGNORECASE,
)


def with_opening(prefix: str) -> str:
    return OPENING + prefix.strip().removeprefix(OPENING).lstrip()


def explicit_shot_bindings_required(state: Path) -> bool:
    path = state / "project_config.json"
    if not path.is_file():
        return False
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError("project_config.json 需要 JSON 对象")
    return config.get("humanoid_shot_binding_required") is True


def rewrite_visual_text(text: str, rewrite, *, preserve_tags: bool = True) -> str:
    """Apply a prose-only edit without changing quoted or rendered literal text."""
    parts = []
    cursor = 0
    for token in VISUAL_TEXT_TOKEN.finditer(text):
        if token["name"] is not None and not preserve_tags:
            continue
        parts.extend((rewrite(text[cursor:token.start()]), token[0]))
        cursor = token.end()
    parts.append(rewrite(text[cursor:]))
    return "".join(parts)


def without_literal_text(text: str) -> str:
    return VISUAL_TEXT_TOKEN.sub(lambda token: token[0] if token["name"] is not None else "", text)


def audit_prefix(prefix: str) -> list[dict]:
    value = prefix.strip()
    issues = []
    if not value.startswith(OPENING):
        issues.append({"code": "HUMANOID_PROMPT_OPENING_MISSING"})
    policy_text = without_literal_text(value.removeprefix(OPENING))
    if conflict := CONFLICTING_SOUND_OR_CAPTIONS.search(policy_text):
        issues.append({"code": "HUMANOID_PROMPT_AUDIO_CONFLICT", "detail": conflict[0].strip()})
    return issues


def audit_shot(body: str, expected: list[str] | None = None) -> list[dict]:
    """Audit a single shot without treating quoted words as visual bindings."""
    visible_refs = set()
    bare_refs = set()

    def remove_token(match: re.Match[str]) -> str:
        if match["kind"] in {"CH", "PR"}:
            reference = CATEGORY_PREFIX.sub("", match["name"]) + match["kind"]
            visible_refs.add(reference)
            preceding = body[match.start() - 1:match.start()]
            if not preceding or not (preceding.isalnum() or preceding in ")）》〉】"):
                bare_refs.add(reference)
        return ""

    prose = VISUAL_TEXT_TOKEN.sub(remove_token, body).lstrip(" ▲△")
    compact = "".join(char for char in prose if char.isalnum())
    issues = []
    if len(compact) < 2 or compact in VAGUE_SHOT or UNNAMED_SUBJECT.match(prose) or VOICE_ONLY.fullmatch(prose):
        issues.append({"code": "HUMANOID_SHOT_SUBJECT_UNCLEAR", "detail": body.strip()[:100]})
    if bare_refs:
        issues.append({"code": "HUMANOID_SHOT_BINDING_WITHOUT_NAME", "references": sorted(bare_refs)})
    if conflict := CONFLICTING_SOUND_OR_CAPTIONS.search(prose):
        issues.append({"code": "HUMANOID_PROMPT_AUDIO_CONFLICT", "detail": conflict[0].strip()})
    if expected is not None:
        if not isinstance(expected, list) or any(
            not isinstance(ref, str) or not re.fullmatch(r"[^\[\]@\r\n]+(?:CH|PR)", ref)
            for ref in expected
        ):
            issues.append({"code": "HUMANOID_SHOT_BINDING_PLAN_INVALID"})
            return issues
        required = {CATEGORY_PREFIX.sub("", ref) for ref in expected}
        if required != visible_refs:
            issues.append({
                "code": "HUMANOID_SHOT_BINDING_MISMATCH",
                "missing": sorted(required - visible_refs),
                "unexpected": sorted(visible_refs - required),
            })
    return issues
