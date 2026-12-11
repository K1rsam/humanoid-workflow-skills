"""Submit exactly one image request to the selected provider, or resume a Grsai job."""
from __future__ import annotations

import base64
from collections.abc import Callable
import ctypes
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


OPENAI = "https://api.openai.com/v1"
GRSAI = "https://grsai.dakka.com.cn/v1"
KEY_NAMES = {1: "OPENAI_API_KEY", 2: "OPENAI_API_KEY_2", 3: "OPENAI_API_KEY_3", 4: "GRSAI_API_KEY"}
MAX_BYTES = 64 * 1024 * 1024
QUOTA = "QUOTA_EXHAUSTED_USER_CHOICE_REQUIRED"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _decrypt(path: Path) -> str:
    """Read existing binary, hex, or Base64 Windows DPAPI blobs, without changing the store."""
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]

    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig").strip()
        raw = bytes.fromhex(text) if text.startswith("01000000") else base64.b64decode(text, validate=True)
    except (ValueError, UnicodeError):
        pass
    source = ctypes.create_string_buffer(raw)
    protected = Blob(len(raw), ctypes.addressof(source))
    clear = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    free = ctypes.WinDLL("kernel32").LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    if not crypt.CryptUnprotectData(ctypes.byref(protected), None, None, None, None, 1, ctypes.byref(clear)):
        raise ValueError("DPAPI")
    try:
        data = ctypes.string_at(clear.data, clear.size)
        return data.decode("utf-16le" if b"\0" in data else "utf-8")
    finally:
        free(clear.data)


def _secret(slot: int) -> str:
    # Never send an official slot to a configurable host, even with a malformed profile.
    value = os.environ.get(KEY_NAMES[slot])
    if not value:
        home = os.environ.get("CODEX_IMAGE_API_HOME")
        if not home:
            home = (Path(os.environ["LOCALAPPDATA"]) / "OpenAI/Codex" if os.name == "nt"
                    else Path.home() / ".local/share/openai-codex")
        folder = Path(home) / "credentials"
        config = folder / "image-api-profiles.json"
        rows = json.loads(config.read_text("utf-8-sig"))["profiles"] if config.is_file() else []
        matches = [row for row in rows if row.get("slot") == slot]
        # A bare DPAPI blob has no provider metadata. Only legacy official slots use that format.
        if len(matches) > 1 or (slot == 4 and not matches):
            raise ValueError("CREDENTIAL_PROFILE")
        profile = matches[0] if matches else {"backend": "dpapi"}
        filename = "image-api-key.dpapi" if slot == 1 else f"image-api-key-{slot}.dpapi"
        if (profile.get("provider", "openai").lower() != ("grsai" if slot == 4 else "openai")
                or profile.get("baseUrl", OPENAI).rstrip("/") != (GRSAI if slot == 4 else OPENAI)
                or profile.get("file", filename) != filename
                or profile.get("authHeader", "Authorization").lower() != "authorization"
                or profile.get("authScheme", "Bearer").lower() != "bearer"):
            raise ValueError("CREDENTIAL_PROVIDER_MISMATCH")
        if profile["backend"] == "keyring":
            import keyring
            backend = keyring.get_keyring()
            if backend.priority < 1 or "plaintext" in type(backend).__name__.lower():
                raise ValueError("INSECURE_KEYRING")
            value = keyring.get_password("openai-codex-image-api", f"slot-{slot}")
        elif profile["backend"] == "dpapi" and os.name == "nt":
            value = _decrypt(folder / filename)
    value = (value or "").strip()
    if (len(value) < 8 or not value.isascii() or not value.isprintable() or " " in value
            or (slot != 4 and not value.startswith("sk-"))):
        raise ValueError("INVALID_CREDENTIAL")
    return value


def _inspect(data: bytes, formats: tuple[str, ...]) -> tuple[str, list[int]]:
    from PIL import Image
    with Image.open(io.BytesIO(data), formats=formats) as image:
        image.verify()
    with Image.open(io.BytesIO(data), formats=formats) as image:
        image.load()
        return image.format.lower(), list(image.size)


def _encode(fields: dict, images: list[tuple[str, bytes]], grsai: bool) -> tuple[bytes, str]:
    if grsai:
        payload = {
            "model": fields["model"], "prompt": fields["prompt"], "quality": fields["quality"],
            "aspectRatio": fields["size"], "outputFormat": "png", "replyType": "json",
            "images": [f"data:image/{fmt};base64,{base64.b64encode(data).decode('ascii')}"
                       for fmt, data in images],
        }
        if fields["background"] == "transparent":
            payload["background"] = "transparent"
        return json.dumps(payload, ensure_ascii=False).encode(), "application/json"
    if not images:
        return json.dumps(fields, ensure_ascii=False).encode(), "application/json"

    boundary = uuid.uuid4().hex
    chunks = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields.items()
    ]
    for i, (fmt, data) in enumerate(images):
        chunks.extend([
            (f'--{boundary}\r\nContent-Disposition: form-data; name="image[]"; '
             f'filename="reference-{i}.{fmt}"\r\nContent-Type: image/{fmt}\r\n\r\n').encode(),
            data, b"\r\n",
        ])
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _request(request, timeout: float, limit: int) -> tuple[bytes, str | None]:
    with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
        raw = response.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("RESPONSE_TOO_LARGE")
        return raw, response.headers.get("x-request-id")


def _image_bytes(entry: dict, timeout: float) -> bytes:
    if entry.get("b64_json"):
        return base64.b64decode(entry["b64_json"], validate=True)
    # A provider's signed download link is a separate, unauthenticated request.
    url = entry["url"]
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.port not in (None, 443):
        raise ValueError("INVALID_IMAGE_URL")
    addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or not all(ipaddress.ip_address(info[4][0]).is_global for info in addresses):
        raise ValueError("NON_PUBLIC_IMAGE_URL")
    return _request(urllib.request.Request(url), timeout, MAX_BYTES)[0]


def _save(path: Path, data: bytes) -> list[int]:
    _, dimensions = _inspect(data, ("PNG",))
    temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    staged = Path(temp.name)
    try:
        with temp:
            temp.write(data)
            temp.flush()
            os.fsync(temp.fileno())
        # Publish only a complete, decoded PNG. Avoid clobbering a competing writer.
        if os.name == "nt":
            staged.rename(path)
        else:
            os.link(staged, path)
    finally:
        staged.unlink(missing_ok=True)
    return dimensions


def _failure(status: int, error: object, grsai: bool) -> dict:
    # Match provider errors without ever persisting arbitrary error text or echoed keys.
    text = str(error).lower()
    if status == 402 or any(word in text for word in (
            "insufficient_quota", "credit_balance_exhausted", "credit_exhausted", "billing_hard_limit_reached",
            "insufficient balance", "insufficient credit", "not enough credit", "no credits", "余额不足", "积分不足")):
        return {"status": "error" if grsai else QUOTA, "code": "CREDIT_EXHAUSTED"}
    if status in (401, 403):
        return {"status": "error", "code": "AUTH_OR_ACCESS"}
    if status == 429:
        return {"status": "error", "code": "RATE_LIMIT"}
    if status in (400, 404, 422):
        return {"status": "error", "code": "REJECTED"}
    return {"status": "unknown", "code": "RESPONSE_UNCERTAIN"}


def generate(*, prompt: str, references: list[Path], output: Path, model: str, size: str,
             quality: str, slot: int, execute: bool = False, transparent_background: bool = False,
             reference_sha256s: list[str] | None = None, client_request_id: str | None = None,
             resume_task_id: str | None = None, on_accepted: Callable[[dict], None] | None = None,
             timeout: float = 600, **kwargs) -> dict:
    """No credentials or network in a dry run. Never retry a POST, even after an ambiguous failure."""
    grsai = slot == 4
    base = GRSAI if grsai else OPENAI
    endpoint = "/api/generate" if grsai else ("/images/edits" if references else "/images/generations")
    receipt = {"slot": slot, "model": model, "quality": quality, "size": size,
               "provider": "grsai" if grsai else "openai", "mode": "i2i" if references else "t2i",
               "task_id": resume_task_id, "endpoint": endpoint}
    if (type(slot) is not int or slot not in KEY_NAMES or not isinstance(prompt, str) or not prompt.strip()
            or not model or not size or not quality or timeout <= 0 or not isinstance(references, list)
            or (resume_task_id is not None and (not grsai or not re.fullmatch(r"[\w.:-]{1,256}", resume_task_id)))
            or (client_request_id and not re.fullmatch(r"[a-zA-Z0-9._:-]{1,128}", client_request_id))):
        return dict(receipt, status="error", code="INVALID_REQUEST")
    output = Path(output)
    if output.suffix.lower() != ".png" or os.path.lexists(output):
        return dict(receipt, status="error", code="OUTPUT_MUST_BE_NEW_PNG")
    images, hashes = [], []
    try:
        for path in references:
            data = Path(path).read_bytes()
            fmt, _ = _inspect(data, ("PNG", "JPEG", "WEBP"))
            images.append((fmt, data))
            hashes.append(hashlib.sha256(data).hexdigest())
    except (OSError, ValueError, TypeError, SyntaxError, ImportError):
        return dict(receipt, status="error", code="UNREADABLE_REFERENCE")
    if len(set(hashes)) != len(hashes) or (reference_sha256s is not None and hashes != list(reference_sha256s)):
        return dict(receipt, status="error", code="REFERENCE_HASH_MISMATCH")
    receipt.update(references=[str(p) for p in references], reference_sha256s=hashes)
    if execute is not True:
        return dict(receipt, status="dry_run")

    try:
        from PIL import Image  # Check the decoder before posting a potentially billable request.
        output.parent.mkdir(parents=True, exist_ok=True)
    except (ImportError, OSError):
        return dict(receipt, status="error", code="PNG_OUTPUT_UNAVAILABLE")
    try:
        secret = _secret(slot)
    except Exception:
        return dict(receipt, status="error", code="CREDENTIAL_UNAVAILABLE")

    fields = {"prompt": prompt, "size": size, "quality": quality, "model": model, "n": 1,
              "background": "transparent" if transparent_background else "opaque", "output_format": "png"}
    receipt["client_request_id"] = client_request_id or uuid.uuid4().hex
    headers = {"Authorization": f"Bearer {secret}"}
    polling = resume_task_id
    downloading = False
    try:
        if not polling:
            data, mime = _encode(fields, images, grsai)
            request = urllib.request.Request(base + endpoint, data, {
                **headers, "Content-Type": mime, "X-Client-Request-Id": receipt["client_request_id"],
            })
        deadline = time.monotonic() + timeout
        while True:
            if polling:
                url = base + "/api/result?" + urllib.parse.urlencode({"id": polling})
                request = urllib.request.Request(url, headers=headers)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            raw, request_id = _request(request, remaining, MAX_BYTES * 2)
            payload = json.loads(raw)
            task = payload.get("id") if grsai else request_id
            if task and secret not in str(task) and re.fullmatch(r"[\w.:-]{1,256}", str(task)):
                if polling and str(task) != str(polling):
                    raise ValueError("UNEXPECTED_TASK_ID")
                receipt["task_id"] = str(task)
            state = str(payload.get("status", "")).lower()
            if payload.get("error") or state in ("failed", "violation"):
                return {**receipt, **_failure(400, payload, grsai), "terminal": state in ("failed", "violation")}
            if grsai and not polling and receipt["task_id"] and on_accepted:
                on_accepted(dict(receipt, status="pending", resumable=True))
            if not grsai or state not in ("queued", "pending", "running", "processing"):
                break
            polling = receipt["task_id"]
            if not polling:
                raise ValueError("MISSING_TASK_ID")
            time.sleep(min(2, max(0, deadline - time.monotonic())))
        candidates = payload.get("data") or payload["results"]
        if not isinstance(candidates, list) or len(candidates) != 1:
            raise ValueError("INVALID_RESULT_COUNT")
        downloading = True
        image = _image_bytes(candidates[0], min(120, timeout))
        dimensions = _save(output, image)
        raw_usage = payload.get("usage")
        usage = {k: value for k, value in (raw_usage if isinstance(raw_usage, dict) else {}).items()
                 if k in ("input_tokens", "output_tokens", "total_tokens", "credits") and isinstance(value, (int, float))}
        return dict(receipt, status="completed", output=str(output), sha256=hashlib.sha256(image).hexdigest(),
                    dimensions=dimensions, usage=usage)
    except urllib.error.HTTPError as exc:
        with exc:
            if not downloading and not polling:
                try:
                    reason = exc.read(16384).decode("utf-8", "replace")
                except OSError:
                    reason = ""
                return {**receipt, "http_status": exc.code, **_failure(exc.code, reason, grsai)}
    except Exception:
        # POST may already have been accepted. Never turn an incomplete response into permission to retry.
        pass
    return dict(receipt, status="unknown", code="RESPONSE_UNCERTAIN", resumable=bool(grsai and receipt["task_id"]))
