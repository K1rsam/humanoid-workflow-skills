#!/usr/bin/env python3
"""Select one complete local Humanoid Skill bundle, checking GitHub first."""

from __future__ import annotations

import io
import json
import re
import shutil
import stat
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile


REPOSITORY = "K1rsam/humanoid-workflow-skills"
API = f"https://api.github.com/repos/{REPOSITORY}"
SKILLS = ("humanoid-one-click", "ai-director-workflow", "gpt-image25-asset-workflow")
CACHE_DIR = ".humanoid-workflow-releases"
RECEIPT = ".humanoid-release.json"
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
COMMIT = re.compile(r"[0-9a-f]{40}")
UPDATE_ERRORS = (OSError, ValueError, TypeError, KeyError, HTTPException, BadZipFile)


def version_key(version: str) -> tuple[int, ...]:
    match = VERSION.fullmatch(version)
    if not match:
        raise ValueError(f"无效版本 {version!r}")
    return tuple(int(part) for part in match.groups())


def bundle_version(root: Path) -> str:
    versions = {}
    for name in SKILLS:
        path = root / name / "SKILL.md"
        if not path.is_file():
            raise ValueError(f"技能包缺少 {name}/SKILL.md")
        header = path.read_text(encoding="utf-8-sig").split("---", 2)
        if len(header) != 3 or header[0].strip():
            raise ValueError(f"缺少 {name} 的版本元数据")
        field = "version" if name == SKILLS[0] else "humanoid_release"
        match = re.search(rf'(?m)^ +{field}: *"?(\d+\.\d+\.\d+)"? *$', header[1])
        if not match:
            raise ValueError(f"缺少 {name} 的套件版本号")
        versions[name] = match[1]
    if len(set(versions.values())) != 1:
        raise ValueError(f"三个入口不是同一发布组 {versions}")
    return versions[SKILLS[0]]


def cached_release(root: Path) -> dict | None:
    try:
        receipt = json.loads((root / RECEIPT).read_text(encoding="utf-8"))
        if (
            receipt["repository"] == REPOSITORY
            and COMMIT.fullmatch(receipt["commit"])
            and root.name == f"v{receipt['version']}"
            and bundle_version(root) == receipt["version"]
        ):
            return receipt
    except UPDATE_ERRORS:
        pass
    return None


def fetch(url: str, timeout: int = 4) -> bytes:
    request = Request(url, headers={"User-Agent": "Humanoid-Skill-Updater"})
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def install_archive(payload: bytes, cache: Path, version: str, commit: str) -> Path:
    """Expose the new version only after extracting and checking the whole bundle."""
    cache.mkdir(parents=True, exist_ok=True)
    destination = cache / f"v{version}"
    with TemporaryDirectory(dir=cache, prefix=".incoming-") as temp:
        stage = Path(temp) / "skills"
        stage.mkdir()
        stage = stage.resolve()
        with ZipFile(io.BytesIO(payload)) as archive:
            for member in archive.infolist():
                parts = member.filename.split("/")
                if len(parts) < 5 or parts[1:3] != [".agents", "skills"] or parts[3] not in SKILLS:
                    continue
                if member.is_dir():
                    continue
                relative = parts[3:]
                if (
                    any(
                        part in ("", ".", "..", ".git") or part.endswith((".", " "))
                        or any(char in '<>:"\\|?*' or ord(char) < 32 for char in part)
                        for part in relative
                    )
                    or stat.S_IFMT(member.external_attr >> 16) not in (0, stat.S_IFREG)
                ):
                    raise ValueError("新版技能包包含非法文件路径或类型")
                path = stage.joinpath(*relative)
                if not path.resolve().is_relative_to(stage):
                    raise ValueError("新版技能包文件越过安装目录")
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, path.open("xb") as target:
                    shutil.copyfileobj(source, target)
        if bundle_version(stage) != version:
            raise ValueError("发布标签与技能包版本不一致")
        receipt = {"repository": REPOSITORY, "version": version, "commit": commit}
        (stage / RECEIPT).write_text(json.dumps(receipt) + "\n", encoding="utf-8")
        try:
            stage.rename(destination)
        except OSError:
            if cached_release(destination) != receipt:
                raise
    return destination


def check_update(installed: Path) -> dict:
    root = installed
    local_error = None
    try:
        version = bundle_version(installed)
    except UPDATE_ERRORS as exc:
        version, local_error = "0.0.0", str(exc)
    # A customized project has local transports and schema checks absent from upstream bundles.
    header = (installed / SKILLS[0] / "SKILL.md")
    if not local_error and re.search(r"(?m)^ +distribution: project *$",
                                     header.read_text(encoding="utf-8-sig").split("---", 2)[1]):
        result = {"status": "project", "version": version, "skills_root": str(installed),
                  "local_skills_root": str(installed), "reason": None}
        try:
            release = json.loads(fetch(f"{API}/releases/latest"))
            tag = release["tag_name"]
            if isinstance(tag, str) and tag.startswith("v") and not release.get("draft") and not release.get("prerelease"):
                result["upstream_version"] = tag[1:]
                result["update_available"] = version_key(tag[1:]) > version_key(version)
        except UPDATE_ERRORS as exc:
            result["reason"] = str(exc)
        return result
    cache = installed.parent / CACHE_DIR
    status = "current"
    reason = None
    try:
        for path in cache.glob("v*"):
            receipt = cached_release(path)
            if receipt and version_key(receipt["version"]) > version_key(version):
                root, version = path, receipt["version"]

        release = json.loads(fetch(f"{API}/releases/latest"))
        tag = release["tag_name"]
        if not isinstance(tag, str) or not tag.startswith("v") or release.get("draft") or release.get("prerelease"):
            raise ValueError("GitHub 没有可用的正式发布版本")
        candidate = tag[1:]
        if version_key(candidate) > version_key(version):
            commit = json.loads(fetch(f"{API}/commits/{tag}"))["sha"]
            if not COMMIT.fullmatch(commit):
                raise ValueError("发布版本的提交标识无效")
            archive = fetch(f"https://codeload.github.com/{REPOSITORY}/zip/{commit}", timeout=12)
            root = install_archive(archive, cache, candidate, commit)
            version = candidate
            status = "updated"
    except UPDATE_ERRORS as exc:
        status = "fallback"
        reason = str(exc)
    if root == installed and local_error:
        raise ValueError(f"缺少完整可用的三件套：{local_error}；{reason or status}")
    return {
        "status": status,
        "version": version,
        "skills_root": str(root),
        "local_skills_root": str(installed),
        "reason": reason,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    if root.parent.name == CACHE_DIR:
        root = root.parent.parent / "skills"
    print(json.dumps(check_update(root), ensure_ascii=False))


if __name__ == "__main__":
    main()
