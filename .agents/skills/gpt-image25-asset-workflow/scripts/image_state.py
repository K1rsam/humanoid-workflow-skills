"""Durable request identities and single-writer records for image delivery."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from uuid import uuid4


class JobBusy(ValueError):
    """Another process already owns this generation job."""


def save(path: Path, data) -> None:
    """A failed write leaves the previous complete JSON record in place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def job_lock(path: Path):
    """Keep the lock inode stable. Closing its descriptor releases the OS lock, even on exit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise JobBusy("该资产已有运行中的请求，请按原记录续查") from exc
        yield
