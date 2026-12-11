"""One resumable Dreamina image per job key. Dry runs never invoke the CLI."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import uuid

from image_state import JobBusy, job_lock, save
from validate_records import file_digest, verify_visible_pixels


SPECS = {
    "seedream_5.5": ("1.5K", "1920x1080"),
    "jm_image_model_lib_s": ("1K", "1536x864"),
}


class TransportError(Exception):
    """Public diagnostic codes only. Never include CLI arguments or raw responses."""


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()


def _new_ids():
    # The CLI requires exactly ten lowercase Crockford Base32 digits.
    node = "".join(secrets.choice("0123456789abcdefghjkmnpqrstvwxyz") for _ in range(10))
    return dict(node_id="node_" + node, update_id=str(uuid.uuid4()), task_id=str(uuid.uuid4()))


def _invoke(cli, canvas_id, args):
    command = [cli, *args, "--project-id", canvas_id, "--non-interactive", "--format", "json"]
    try:
        proc = subprocess.run(command, capture_output=True, timeout=90, check=False,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        doc = json.loads(proc.stdout)
    except subprocess.TimeoutExpired:
        raise TransportError("CLI_TIMEOUT") from None
    except (OSError, ValueError):
        raise TransportError("CLI_UNAVAILABLE_OR_INVALID_RESPONSE") from None
    if not isinstance(doc, dict):
        raise TransportError("INVALID_RESPONSE")
    if proc.returncode or not doc.get("ok"):
        error = doc.get("error")
        code = error.get("code") if isinstance(error, dict) else None
        raise TransportError("CLI_ERROR_" + (str(code) if type(code) is int else str(proc.returncode)))
    if not isinstance(doc.get("data"), dict):
        raise TransportError("INVALID_RESPONSE")
    return doc["data"]


def _create_or_recover(call, path, record, args):
    """A lost draft response permits a read-back, never a new node identity."""
    if record.get("creating"):
        nodes = call("node", "show", "--node-id", record["node_id"])["nodes"]
        if len(nodes) != 1 or nodes[0].get("result") != "FOUND":
            raise TransportError("DRAFT_RECOVERY_REQUIRED")
        node = nodes[0]["node"]
    else:
        record["creating"] = True
        save(path, record)
        node = call("node", "create", "image", "--node-id", record["node_id"],
                    "--update-id", record["update_id"], *args)["node"]
    if node.get("nodeId") != record["node_id"]:
        raise TransportError("NODE_ID_MISMATCH")
    return node


def _reference(call, root, canvas_id, image, digest):
    path = root / "refs" / (_digest([canvas_id, digest]) + ".json")
    with job_lock(path.with_suffix(".lock")):
        if path.exists():
            ref = json.loads(path.read_text(encoding="utf-8"))
        else:
            ref = dict(_new_ids(), resource_id=str(uuid.uuid4()))
            save(path, ref)
        if ref.get("ready"):
            # The generation draft below must still resolve to this exact resource.
            return ref["node_id"], ref["resource_id"]
        if not ref.get("uploaded"):
            if file_digest(image) != digest:
                raise TransportError("REFERENCE_CHANGED")
            upload = call("resource", "upload", "--file", str(image), "--import-kind",
                          "external_generated", "--resource-id", ref["resource_id"])
            if upload["resourceId"] != ref["resource_id"] or file_digest(image) != digest:
                raise TransportError("REFERENCE_UPLOAD_MISMATCH")
            ref["uploaded"] = True
            save(path, ref)
        node = _create_or_recover(call, path, ref, [
            "--resource-id", ref["resource_id"], "--import-kind", "external_generated",
            "--title", "母图-" + image.stem, "--submit-id", ref["task_id"],
        ])
        if [item["resourceId"] for item in node["resources"]] != [ref["resource_id"]]:
            raise TransportError("REFERENCE_NODE_CHANGED")
        ref["ready"] = True
        save(path, ref)
        return ref["node_id"], ref["resource_id"]


def _verify_bindings(call, job, node):
    refs = job["reference_ids"]
    observed = node["generation"].get("references", [])
    if ([(row.get("kind"), row.get("id")) for row in observed] != [("node", ref) for ref in refs]
            or not set(refs).issubset(node.get("upstreamNodeIds", []))):
        raise TransportError("DRAFT_SETTINGS_OR_REFERENCES_MISMATCH")
    unresolved = {}
    for row, expected in zip(observed, job["reference_resources"]):
        if row.get("unavailableCode"):
            raise TransportError("REFERENCE_UNAVAILABLE")
        resource = row.get("resource") or {}
        if not resource.get("resourceId"):
            unresolved[row["id"]] = expected
        elif resource["resourceId"] != expected:
            raise TransportError("REFERENCE_NODE_CHANGED")
    if unresolved:
        # Older drafts omit embedded resource metadata. Recover all missing IDs in one read.
        flags = [arg for ref in unresolved for arg in ("--node-id", ref)]
        nodes = call("node", "show", *flags)["nodes"]
        actual = {item["node"]["nodeId"]: [r["resourceId"] for r in item["node"]["resources"]]
                  for item in nodes if item.get("result") == "FOUND"}
        if actual != {ref: [resource] for ref, resource in unresolved.items()}:
            raise TransportError("REFERENCE_NODE_CHANGED")


def _draft(call, path, job, prompt, title, transparent):
    refs = job["reference_ids"]
    args = ["--mode", job["mode"], "--model", job["model"], "--ratio", "16:9",
            "--resolution", job["resolution"], "--count", "1", "--title", title]
    if job["model"] == "jm_image_model_lib_s":
        args.extend(["--quality", "high"])
    if transparent:
        args.extend(["--background", "transparent"])
    if refs:
        for node_id in refs:
            args.extend(["--ref", "node:" + node_id])
        prompt = "参考图（依次）" + "、".join("{{node:" + node + "}}" for node in refs) + "。" + prompt
    node = _create_or_recover(call, path, job, [*args, "--prompt", prompt])
    generation = node["generation"]
    _verify_bindings(call, job, node)
    if (generation.get("mode") != job["mode"] or generation.get("model") != job["model"]
            or generation.get("outputCount") != 1 or generation.get("resolution") != job["resolution"]
            or generation.get("ratio") != "16:9"
            or generation.get("prompt") != prompt
            or (job["model"] == "jm_image_model_lib_s" and generation.get("quality") != "high")
            or (generation.get("background") == "transparent") != transparent):
        raise TransportError("DRAFT_SETTINGS_OR_REFERENCES_MISMATCH")


def _submit(call, path, job, ceiling):
    node_args = ["--node-id", job["node_id"]]
    quote = call("node", "quote", *node_args)
    items = quote["items"]
    cost = quote["totalMaxCredits"]
    if len(items) != 1 or type(cost) is not int or cost < 0 or quote.get("confirmable") is False:
        raise TransportError("INCOMPLETE_OR_CHANGED_QUOTE")
    item = items[0]
    # For a single confirmed item its total is authoritative even if maxCredits was omitted.
    item_cost = item.get("maxCredits", cost if quote.get("confirmable") is True else None)
    if (item.get("nodeId") != job["node_id"] or item.get("error")
            or item_cost != cost or item.get("generationDiff")):
        raise TransportError("INCOMPLETE_OR_CHANGED_QUOTE")
    job["quote_max_credits"] = cost
    save(path, job)
    if (ceiling is None and quote.get("confirmationRequired")) or (ceiling is not None and cost > ceiling):
        return "approval_required"
    run_args = [*node_args, "--submit-id", job["task_id"]]
    if ceiling is not None:
        approval = call("node", "confirm", *node_args, "--credit-ceiling", str(cost))
        run_args.extend(["--credit-token", approval["creditConfirmationToken"]])

    # Persist before the only chargeable call. Unknown outcomes resume by submit ID.
    job["phase"] = "submitted"
    save(path, job)
    items = call("node", "run", *run_args)["items"]
    if len(items) != 1 or items[0].get("submitId") != job["task_id"] or items[0].get("nodeId") != job["node_id"]:
        raise TransportError("SUBMISSION_ID_MISMATCH")
    state = items[0]["state"].lower()
    if state == "rejected":
        job["phase"] = "failed"
        save(path, job)
        raise TransportError("SUBMISSION_REJECTED")
    job["accepted"] = state == "accepted"
    save(path, job)
    return None


def _wait(call, path, job):
    result = call("operation", "wait", job["task_id"], "--timeout", "45s")
    if result["operationRef"] != job["task_id"]:
        raise TransportError("OPERATION_ID_MISMATCH")
    resources = result.get("resources") or []
    if result["state"] == "awaiting_confirmation" and result.get("submission", {}).get("resubmittable"):
        job["phase"] = "draft"
        save(path, job)
        return "approval_required"
    if result["state"] == "failed" or any(r.get("state") == "failed" for r in resources):
        job["phase"] = "failed"
        save(path, job)
        raise TransportError("GENERATION_FAILED")
    if result["state"] != "succeeded" or len(resources) != 1 or resources[0].get("state") != "succeeded":
        return "pending"
    job.update(phase="download", resource_id=resources[0]["resourceId"], accepted=True)
    save(path, job)
    return None


def _download(call, path, job, output):
    from PIL import Image
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        raw = Path(temp) / "original"
        receipt = call("resource", "download", job["resource_id"], "--output", str(raw))
        if (receipt["resourceId"] != job["resource_id"] or receipt["size"] != raw.stat().st_size
                or receipt["sha256"].lower() != file_digest(raw)):
            raise TransportError("DOWNLOAD_MISMATCH")
        job["original_sha256"] = receipt["sha256"]
        with Image.open(raw) as image:
            image.load()
            verify_visible_pixels(image)
            if image.size != tuple(map(int, SPECS[job["model"]][1].split("x"))):
                raise TransportError("UNEXPECTED_IMAGE_SIZE")
            if image.format != "PNG":
                png = Path(temp) / "converted.png"
                image.save(png, format="PNG")
                raw = png
        job["sha256"] = file_digest(raw)
        save(path, job)
        # Atomic publication without replacing a candidate from another job.
        os.link(raw, output)


def generate(*, prompt: str, references: list[Path], output: Path, model: str, size: str,
             quality: str, canvas_id: str, state_dir: Path, job_key: str, execute: bool = False,
             credit_ceiling: int | None = None, transparent_background: bool = False,
             cli: str | None = None, reference_sha256s: list[str] | None = None,
             title: str | None = None, **kwargs) -> dict:
    """Resume by calling again with the same job key and immutable request."""
    output = Path(output).resolve()
    job = dict(model=model, mode="i2i" if references else "t2i", reference_ids=[],
               canvas_id=canvas_id, path=str(output), task_id=None, quote_max_credits=None)
    try:
        if model not in SPECS or size not in SPECS[model] or not prompt.strip() or "{{" in prompt:
            raise TransportError("INVALID_DREAMINA_REQUEST")
        if model == "jm_image_model_lib_s" and (quality != "high" or transparent_background):
            raise TransportError("UNSUPPORTED_PRO_SETTINGS")
        if credit_ceiling is not None and (type(credit_ceiling) is not int or credit_ceiling < 0):
            raise TransportError("INVALID_CREDIT_CEILING")
        images = [Path(ref).resolve(strict=True) for ref in references]
        hashes = [file_digest(ref) for ref in images]
        if len(set(hashes)) != len(hashes) or (reference_sha256s is not None and hashes != list(reference_sha256s)):
            raise TransportError("REFERENCE_HASH_MISMATCH")
        job.update(resolution=SPECS[model][0], reference_count=len(images), reference_sha256s=hashes)
        if not execute:
            return dict(job, status="dry_run")
        if not canvas_id or not job_key or output.suffix.lower() != ".png":
            raise TransportError("CANVAS_JOB_AND_PNG_REQUIRED")
        from PIL import Image  # Fail before submission when download verification is unavailable.
        for image in images:
            with Image.open(image) as source:
                source.verify()
        root = Path(state_dir)
        path = root / "jobs" / (_digest(job_key) + ".json")
        fingerprint = _digest([job, prompt, quality, transparent_background])
        executable = cli or os.environ.get("HUMANOID_DREAMINA_CLI") or shutil.which("dreamina-canvas")

        def call(*args):
            if not executable:
                raise TransportError("CLI_NOT_FOUND")
            return _invoke(executable, canvas_id, args)

        with job_lock(path.with_suffix(".lock")):
            if path.exists():
                previous = json.loads(path.read_text(encoding="utf-8"))
                if previous.get("fingerprint") != fingerprint:
                    raise TransportError("JOB_KEY_CONFLICT")
                job = previous
            else:
                job.update(_new_ids(), fingerprint=fingerprint, phase="draft")
                save(path, job)
            if output.exists():
                if not job.get("sha256") or file_digest(output) != job["sha256"]:
                    raise TransportError("OUTPUT_CONFLICT")
                return dict(job, status="completed")
            if job["phase"] == "failed":
                raise TransportError("TERMINAL_FAILURE")
            if job["phase"] == "draft":
                bindings = [_reference(call, root, canvas_id, image, digest)
                            for image, digest in zip(images, hashes)]
                job["reference_ids"] = [node for node, _ in bindings]
                job["reference_resources"] = [resource for _, resource in bindings]
                _draft(call, path, job, prompt, title or output.stem, transparent_background)
                status = _submit(call, path, job, credit_ceiling)
                if status:
                    return dict(job, status=status, resumable=True)
            if job["phase"] == "submitted":
                status = _wait(call, path, job)
                if status:
                    return dict(job, status=status, resumable=True)
            if job["phase"] != "download":
                raise TransportError("INVALID_JOB_PHASE")
            _download(call, path, job, output)
            return dict(job, status="completed")
    except JobBusy:
        return dict(job, status="pending", resumable=True, code="JOB_BUSY")
    except (TransportError, ValueError, KeyError, TypeError, OSError, ImportError) as exc:
        code = str(exc) if isinstance(exc, TransportError) else type(exc).__name__
        resumable = job.get("phase") in ("submitted", "download")
        status = "pending" if resumable else "error"
        if code in ("UNEXPECTED_IMAGE_SIZE", "OUTPUT_CONFLICT"):
            status = "review_required"
        return dict(job, status=status, resumable=resumable, code=code)
