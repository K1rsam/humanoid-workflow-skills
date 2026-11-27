#!/usr/bin/env python3
"""Export user-visible Codex conversation messages and referenced user files.

This intentionally excludes system/developer messages, reasoning items, tool calls,
tool outputs, credentials, and raw rollout logs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


VISIBLE_ROLES = {"user", "assistant"}
TEXT_TYPES = {"input_text", "output_text", "text"}
ATTACHMENT_LINE_RE = re.compile(
    r"^##\s+.+?:\s+([A-Za-z]:[\\/].+?)\s*$", re.MULTILINE
)
IMAGE_PATH_RE = re.compile(r'\bpath=["\']([A-Za-z]:[\\/][^"\']+)["\']')


def iter_jsonl(paths: Iterable[Path]):
    for source in paths:
        with source.open("r", encoding="utf-8", errors="replace") as handle:
            for line_no, line in enumerate(handle, 1):
                try:
                    yield source, line_no, json.loads(line)
                except json.JSONDecodeError:
                    continue


def extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    chunks: list[str] = []
    for part in content:
        if not isinstance(part, dict):
            continue
        if part.get("type") in TEXT_TYPES and isinstance(part.get("text"), str):
            chunks.append(part["text"])
        elif part.get("type") in {"input_image", "image", "image_url"}:
            # Binary/base64 image payloads are intentionally not embedded in transcript.
            chunks.append("[图片内容：见本消息中的附件路径或附件清单]")
    return "\n".join(chunks).strip()


def safe_timestamp(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value).astimezone().isoformat()
        except (OverflowError, OSError, ValueError):
            return str(value)
    return ""


def collect_messages(paths: list[Path]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    fallback_seen: set[str] = set()
    for source, line_no, record in iter_jsonl(paths):
        if record.get("type") != "response_item":
            continue
        payload = record.get("payload")
        if not isinstance(payload, dict) or payload.get("type") != "message":
            continue
        role = payload.get("role")
        if role not in VISIBLE_ROLES:
            continue
        # Assistant reasoning is a separate item in Codex rollouts. Only visible
        # commentary/final message objects pass this filter.
        text = extract_text(payload.get("content"))
        if not text:
            continue
        message_id = str(payload.get("id") or record.get("id") or "")
        if message_id and message_id in seen_ids:
            continue
        fallback_key = hashlib.sha256(
            (str(role) + "\0" + text + "\0" + str(record.get("timestamp", ""))).encode(
                "utf-8", "replace"
            )
        ).hexdigest()
        if not message_id and fallback_key in fallback_seen:
            continue
        if message_id:
            seen_ids.add(message_id)
        fallback_seen.add(fallback_key)
        messages.append(
            {
                "index": len(messages) + 1,
                "timestamp": safe_timestamp(record.get("timestamp")),
                "role": role,
                "phase": payload.get("phase", ""),
                "text": text,
                "source_rollout": source.name,
                "source_line": line_no,
                "message_id": message_id,
            }
        )
    return messages


def attachment_paths(messages: list[dict[str, Any]]) -> list[Path]:
    found: dict[str, Path] = {}
    for message in messages:
        if message["role"] != "user":
            continue
        text = message["text"]
        for match in ATTACHMENT_LINE_RE.finditer(text):
            raw = match.group(1).strip().strip("<>")
            found.setdefault(raw.lower(), Path(raw))
        for match in IMAGE_PATH_RE.finditer(text):
            raw = match.group(1).strip()
            found.setdefault(raw.lower(), Path(raw))
    return list(found.values())


def unique_destination(folder: Path, source: Path) -> Path:
    candidate = folder / source.name
    if not candidate.exists():
        return candidate
    digest = hashlib.sha256(str(source).encode("utf-8", "replace")).hexdigest()[:10]
    return folder / f"{source.stem}__{digest}{source.suffix}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_export(output: Path, messages: list[dict[str, Any]], copy_files: bool) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    attachments_dir = output / "attachments"
    attachments_dir.mkdir(exist_ok=True)

    transcript_lines = [
        "# Codex 当前任务完整可见对话记录",
        "",
        "> 仅包含用户可见的用户/助手消息；不含系统指令、内部推理、工具调用、账号凭据。",
        "",
    ]
    for message in messages:
        label = "用户" if message["role"] == "user" else "Codex"
        timestamp = f" · {message['timestamp']}" if message["timestamp"] else ""
        transcript_lines.extend(
            [f"## {message['index']:04d} · {label}{timestamp}", "", message["text"], ""]
        )
    (output / "对话记录.md").write_text("\n".join(transcript_lines), encoding="utf-8")
    (output / "messages.json").write_text(
        json.dumps(messages, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    manifest: list[dict[str, Any]] = []
    for source in attachment_paths(messages):
        item: dict[str, Any] = {
            "original_path": str(source),
            "exists": source.is_file(),
            "size_bytes": source.stat().st_size if source.is_file() else None,
            "copied_to": None,
            "sha256": None,
            "error": None,
        }
        if copy_files and source.is_file():
            try:
                destination = unique_destination(attachments_dir, source)
                shutil.copy2(source, destination)
                item["copied_to"] = destination.relative_to(output).as_posix()
                item["sha256"] = sha256(destination)
            except Exception as exc:  # keep the rest of the export usable
                item["error"] = f"{type(exc).__name__}: {exc}"
        manifest.append(item)

    summary = {
        "message_count": len(messages),
        "user_message_count": sum(m["role"] == "user" for m in messages),
        "assistant_message_count": sum(m["role"] == "assistant" for m in messages),
        "referenced_file_count": len(manifest),
        "existing_file_count": sum(bool(x["exists"]) for x in manifest),
        "existing_file_bytes": sum(int(x["size_bytes"] or 0) for x in manifest),
        "copied_file_count": sum(bool(x["copied_to"]) for x in manifest),
        "copied_file_bytes": sum(
            int(x["size_bytes"] or 0) for x in manifest if x["copied_to"]
        ),
    }
    (output / "附件清单.json").write_text(
        json.dumps({"summary": summary, "files": manifest}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rollout", action="append", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--copy-files", action="store_true")
    args = parser.parse_args()
    rollouts = [Path(value) for value in args.rollout]
    missing = [str(path) for path in rollouts if not path.is_file()]
    if missing:
        raise SystemExit(f"Missing rollout files: {missing}")
    messages = collect_messages(rollouts)
    summary = write_export(Path(args.output), messages, args.copy_files)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
