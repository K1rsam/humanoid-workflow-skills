"""Track exact project cache files and replace disposable copies with verified pointers."""
import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from uuid import uuid4

LEDGER = "cache_inventory.json"
OWNER = ".humanoid-cache-owner"
GUARDS = {"workflow", "resume", "image_references", "host"}
DIGEST = re.compile(r"[0-9a-f]{64}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                     prefix=".inventory-", dir=path.parent) as f:
        temp = Path(f.name)
        try:
            json.dump(obj, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


@contextmanager
def writer(state):
    state.mkdir(parents=True, exist_ok=True)
    with (state / "cache_inventory.lock").open("a+b") as f:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        yield  # close releases the OS lock even after process interruption


def absolute(value):
    p = Path(value)
    if not p.is_absolute() or ".." in p.parts:
        raise ValueError(f"需要不含 .. 的绝对路径 {p}")
    return p


def key(p):
    return os.path.normcase(os.path.normpath(str(p)))


def is_link(p):
    if p.is_symlink():
        return True
    try:
        return bool(getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except FileNotFoundError:
        return False


def real_path(p):
    return not any(is_link(part) for part in (p, *p.parents))


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def stamp(p):
    st = p.stat()
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]


def prepare(args, state, ledger):
    if not args.project_id.strip():
        raise ValueError("缺少项目 ID")
    if not ledger.exists():
        write(ledger, {"schema": 1, "project_id": args.project_id, "token": uuid4().hex,
                       "roots": [], "entries": {}})
    reg = read(ledger)
    if reg["project_id"] != args.project_id:
        raise ValueError("state 已由其他项目登记")
    if args.parent is None:
        return {"ledger": str(ledger)}
    parent = absolute(args.parent)
    if not real_path(parent) or not parent.is_dir():
        raise ValueError("缓存父目录必须是已经存在的真实目录")
    root = parent / ("humanoid-" + reg["token"])
    marker = root / OWNER
    if not root.exists():
        root.mkdir()
        with marker.open("x", encoding="ascii") as f:
            f.write(reg["token"])
    if not real_path(marker) or not marker.is_file() or marker.read_text(encoding="ascii") != reg["token"]:
        raise ValueError("缓存位置缺少本工作区所有权标记")
    if str(root) not in reg["roots"]:
        reg["roots"].append(str(root))
        write(ledger, reg)
    return {"root": str(root), "ledger": str(ledger)}


def file_record(p):
    return {"path": str(p), "sha256": sha(p)}


def record(args, reg, ledger):
    batch = read(args.batch)
    if batch["project_id"] != reg["project_id"]:
        raise ValueError("不同项目的回执")
    guards = batch.get("consumers", {})
    if not isinstance(guards, dict) or set(guards) - GUARDS:
        raise ValueError("consumers 字段无效")
    # Pin live dependency documents after routing them to their adopted files.
    deps = [file_record(absolute(p)) for p in batch.get("dependency_records", [])]
    count = 0
    for source in batch["files"]:
        p = absolute(source["path"])
        kind = source["kind"]
        job = source["job_id"]
        if not isinstance(job, str) or not job.strip():
            raise ValueError(f"缺少工具任务号或本地生产批次号 {p}")
        if kind not in ("output_copy", "host_log", "checkpoint", "shared", "unknown"):
            raise ValueError(f"用途无效 {kind}")
        old = reg["entries"].get(key(p))
        if old and old.get("intent"):
            raise ValueError(f"先恢复本条未完成的回收 {p}")
        if old and old["status"] == "retired" and not p.exists():
            continue
        row = {"path": str(p), "kind": kind, "job_id": job, "asset_id": source.get("asset_id"),
               "closed": batch.get("writers_closed") is True, "consumers": guards,
               "deps": deps, "status": "tracked", "stamp": None}
        if real_path(p) and p.is_file():
            row["stamp"] = stamp(p)
        reg["entries"][key(p)] = row
        count += 1
    write(ledger, reg)
    return {"registered": count, "ledger": str(ledger)}


def paths_in(value, base):
    if isinstance(value, list):
        for v in value:
            yield from paths_in(v, base)
    elif isinstance(value, dict):
        for v in value.values():
            yield from paths_in(v, base)
    elif isinstance(value, str) and 0 < len(value) < 2048:
        p = Path(value)
        if p.suffix or p.is_absolute() or "/" in value or "\\" in value:
            yield key(base / p)


def approved(manifest_path, project_id):
    manifest = read(manifest_path)
    if manifest.get("project_id") != project_id:
        raise ValueError("采用清单不属于本项目")
    entries = {}
    for asset in manifest["assets"]:
        if asset.get("status") not in ("approved", "exported"):
            continue
        actual = asset["final_image"]
        p = absolute(Path(os.path.abspath(manifest_path.parent / actual["path"])))
        if not DIGEST.fullmatch(actual["sha256"]):
            raise ValueError(f"无效的采用哈希 {p}")
        aid = asset["asset_id"]
        if aid in entries:
            raise ValueError(f"重复的 asset_id {aid}")
        entries[aid] = {"path": str(p), "sha256": actual["sha256"]}
    return entries, set(paths_in(manifest, manifest_path.parent))


def evaluate(row, reg, targets, protected, deps_cache, hashes, *, verify_candidate=True):
    p = Path(row["path"])
    if row["kind"] != "output_copy":
        return "protected_kind"
    if row["status"] == "retired":
        if os.path.lexists(p):
            return "cache_path_reused"
        if targets.get(row["asset_id"]) != row.get("canonical"):
            return "historical_pointer"
        return "already_retired"
    if not row["closed"] or set(row["consumers"]) != GUARDS:
        return "open_dependencies"
    if any(v not in ("released", "canonical") for v in row["consumers"].values()):
        return "original_required"
    # Canonical consumer declarations require current durable routing evidence.
    if not row["deps"]:
        return "routing_unverified"
    target = targets.get(row["asset_id"])
    path_chain = {key(q) for q in (p, *p.parents)}
    if not target or path_chain.intersection(protected):
        return "protected_or_unadopted"
    for dep in row["deps"]:
        d = Path(dep["path"])
        if not d.is_file() or not real_path(d):
            return "dependency_changed_or_live"
        dep_key = (d, tuple(stamp(d)))
        if dep_key not in deps_cache:
            deps_cache[dep_key] = (sha(d), set(paths_in(read(d), d.parent)))
        actual, used = deps_cache[dep_key]
        if actual != dep["sha256"] or path_chain.intersection(used) or p == d:
            return "dependency_changed_or_live"
    if not real_path(p) or not any(
        p.is_relative_to(root) and p != Path(root) / OWNER
        and real_path(Path(root) / OWNER) and (Path(root) / OWNER).is_file()
        and (Path(root) / OWNER).read_text(encoding="ascii") == reg["token"]
        for root in reg["roots"]
    ):
        return "outside_owned_cache"
    dest = Path(target["path"])
    if not real_path(dest) or not dest.is_file():
        return "canonical_unavailable"
    digest_key = (dest, tuple(stamp(dest)))
    if digest_key not in hashes:
        hashes[digest_key] = sha(dest)
    if hashes[digest_key] != target["sha256"]:
        return "canonical_changed"
    intent = row.get("intent")
    if intent and intent["canonical"] != target:
        return "canonical_changed"
    staged = Path(intent["staged"]) if intent else None
    if staged and os.path.lexists(staged):
        if os.path.lexists(p) or not real_path(staged):
            return "recovery_conflict"
        candidate = staged
    elif not p.exists():
        return "interrupted_after_unlink" if intent else "source_missing"
    else:
        candidate = p
    if not candidate.is_file() or stamp(candidate) != row["stamp"]:
        return "changed_since_registration"
    if verify_candidate and sha(candidate) != target["sha256"]:
        return "different_bytes"
    return "ready"


def reconcile(args, reg, ledger):
    manifest = args.manifest.resolve()
    manifest_stamp = stamp(manifest)
    targets, protected = approved(manifest, reg["project_id"])
    deps_cache, hashes = {}, {}
    counts = Counter()
    eligible = 0
    removed = 0
    planned = []
    details = []
    for row in reg["entries"].values():
        reason = evaluate(row, reg, targets, protected, deps_cache, hashes)
        counts[reason] += 1
        if args.details:
            details.append({"path": row["path"], "result": reason})
        if reason not in ("ready", "interrupted_after_unlink"):
            continue
        eligible += row["stamp"][2]
        if not args.apply:
            continue
        if not row.get("intent"):
            row["intent"] = {
                "canonical": targets[row["asset_id"]],
                "staged": str(Path(row["path"]).with_name(".retire-" + uuid4().hex)),
            }
        planned.append(row)
    if planned:
        # Durable intent precedes the first filesystem mutation. A second run reconciles it.
        write(ledger, reg)
        for row in planned:
            if stamp(manifest) != manifest_stamp:
                raise ValueError("当前采用清单已变化，请重新核对")
            p = Path(row["path"])
            intent = row["intent"]
            staged = Path(intent["staged"])
            reason = evaluate(row, reg, targets, protected, deps_cache, hashes, verify_candidate=False)
            if reason == "ready":
                if not os.path.lexists(staged):
                    p.rename(staged)
                if not staged.is_file() or not real_path(staged) or stamp(staged) != row["stamp"] or sha(staged) != intent["canonical"]["sha256"]:
                    raise ValueError(f"暂存字节变化，保留现场 {staged}")
                staged.unlink()   # one exact, owned regular file
                removed += row["stamp"][2]
            elif reason != "interrupted_after_unlink":
                raise ValueError(f"回收前状态改变 {p}: {reason}")
            row["canonical"] = intent["canonical"]
            row["status"] = "retired"
            del row["intent"]
        write(ledger, reg)
    out = {"mode": "apply" if args.apply else "audit", "ledger": str(ledger),
           "counts": counts, "eligible_logical_bytes": eligible, "removed_logical_bytes": removed}
    if args.details:
        out["details"] = details
    return out


def resolve(args, reg):
    row = reg["entries"][key(absolute(args.path))]
    target = row.get("canonical") or (row.get("intent") or {}).get("canonical")
    if not target:
        raise ValueError("该任务尚无可使用的采用图指针")
    p = Path(target["path"])
    if not p.is_file() or sha(p) != target["sha256"]:
        raise ValueError("该历史指针的采用图已迁移或被替换，请读取项目当前资产台账")
    return {**target, "job_id": row["job_id"], "asset_id": row["asset_id"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    subs = ap.add_subparsers(dest="cmd", required=True)
    for name in ("prepare", "record", "reconcile", "resolve"):
        sub = subs.add_parser(name)
        sub.add_argument("--state", required=True, type=Path)
        if name == "prepare":
            sub.add_argument("--project-id", required=True)
            sub.add_argument("--parent", type=Path)
        elif name == "record":
            sub.add_argument("--batch", type=Path, required=True)
        elif name == "reconcile":
            sub.add_argument("--manifest", type=Path, required=True)
            sub.add_argument("--apply", action="store_true")
            sub.add_argument("--details", action="store_true")
        else:
            sub.add_argument("--path", required=True)
    args = ap.parse_args()
    state = args.state.resolve()
    ledger = state / LEDGER
    lock = writer(state) if args.cmd in ("prepare", "record") or getattr(args, "apply", False) else nullcontext()
    with lock:
        if args.cmd == "prepare":
            result = prepare(args, state, ledger)
        else:
            reg = read(ledger)
            if args.cmd == "record":
                result = record(args, reg, ledger)
            elif args.cmd == "reconcile":
                result = reconcile(args, reg, ledger)
            else:
                result = resolve(args, reg)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
