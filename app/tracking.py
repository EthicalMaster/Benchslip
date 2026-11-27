"""Refresh bounded, read-only source snapshots. Remote files stay in memory."""

import hashlib
import io
import json
import os
import re
import stat
import tempfile
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile

from engine import IGNORE, MARKERS, SUFFIX, CoverageError, decision, run, snapshot
from inventory import MAX_BYTES, local_manifest, manifest_digest, visible
from local_paths import local_path
from records import records, save

LIMIT = 32 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, limit):
    req = Request(
        url,
        headers={
            "User-Agent": "Benchslip",
            "Accept": "application/json"
            if "api.github.com/" in url
            else "application/zip",
        },
    )
    try:
        with build_opener(NoRedirect()).open(req, timeout=15) as response:
            data = response.read(limit + 1)
    except HTTPError as exc:
        reason = {
            403: "Access denied or GitHub rate limit reached.",
            404: "Repository unavailable. Check the public repository URL.",
            429: "GitHub rate limit reached. Retry later.",
        }.get(exc.code, "GitHub request failed. Retry later.")
        raise CoverageError(f"HTTP {exc.code}. {reason}") from None
    except (URLError, OSError) as exc:
        raise CoverageError(
            "GitHub connection failed. Check internet access, TLS and proxy settings."
        ) from exc
    if len(data) > limit:
        raise CoverageError("GitHub response exceeds the download limit.")
    return data


def repo_name(source):
    match = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)/?", source
    )
    if not match or match[2] in {".", ".."}:
        raise CoverageError(
            "Use a public https://github.com/owner/repository URL or a local checkout."
        )
    name = match[2].removesuffix(".git")
    if not name or name in {".", ".."}:
        raise CoverageError("Missing repository name.")
    return (match[1] + "/" + name).lower()


def unpack(data, manifest=None):
    files = {}
    total = inventory_bytes = 0
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            if len(archive.infolist()) > 30000:
                raise CoverageError("Repository exceeds entry limit.")
            for item in archive.infolist():
                parts = item.filename.rstrip("/").split("/")
                if any(p in {"", ".", ".."} for p in parts) or any(
                    ord(c) < 32 or c in "\\\x7f" for c in item.filename
                ):
                    raise CoverageError("Unsupported archive path.")
                if (
                    manifest is not None
                    and not item.is_dir()
                    and len(parts) > 1
                    and visible(parts[1:])
                    and not stat.S_ISLNK(item.external_attr >> 16)
                ):
                    inventory_bytes += item.file_size
                    if inventory_bytes > MAX_BYTES:
                        raise CoverageError(
                            "Repository exceeds the change inventory limit."
                        )
                    with archive.open(item) as stream:
                        manifest["/".join(parts[1:])] = hashlib.file_digest(
                            stream, "sha256"
                        ).hexdigest()
                if (
                    item.is_dir()
                    or len(parts) < 2
                    or any(
                        p.startswith(".") or p.lower() in IGNORE for p in parts[1:-1]
                    )
                ):
                    continue
                path = PurePosixPath(*parts[1:])
                if path.suffix.lower() not in SUFFIX and path.name not in MARKERS:
                    continue
                total += item.file_size
                if (
                    stat.S_ISLNK(item.external_attr >> 16)
                    or str(path) in files
                    or item.file_size > 1024**2
                    or total > LIMIT
                    or len(files) >= 1500
                ):
                    raise CoverageError("Unsupported or oversized repository entry.")
                files[str(path)] = archive.read(item)
    except BadZipFile as exc:
        raise CoverageError("GitHub returned an unreadable archive.") from exc
    return files


def refresh(
    source,
    profile="quick",
    *,
    changed_only=False,
    suite_image=None,
    suite_kind="python",
    notify=lambda message: None,
    cancelled=lambda: False,
    **engines,
):
    source = str(source).strip()
    remote = "://" in source
    revision = None
    if remote:
        repo = repo_name(source)
        project = hashlib.sha256(("github:" + repo).encode()).hexdigest()[:20]
    else:
        if not source or not local_path(source).is_dir():
            raise CoverageError("Select an existing local project folder.")
        root = local_path(source).resolve()
        project = hashlib.sha256(os.fsencode(root)).hexdigest()[:20]
    if suite_image and (remote or suite_kind not in {"python", "node"}):
        raise CoverageError(
            "Isolated suites require a reviewed local checkout and a Python or Node runner."
        )
    config = [
        suite_image,
        suite_kind,
        sorted((k, str(v)) for k, v in engines.items() if v),
    ]
    config_id = hashlib.sha256(json.dumps(config).encode()).hexdigest()
    previous = next(
        (
            r
            for r in records()
            if r["project"] == project
            and r["profile"] == profile
            and r.get("config") == config_id
            and "files" in r
            and not r.get("parent")
        ),
        None,
    )
    if remote:
        notify("Checking GitHub revision")
        info = json.loads(
            fetch("https://api.github.com/repos/" + repo + "/commits/HEAD", 4 * 1024**2)
        )
        revision = info.get("sha") if isinstance(info, dict) else None
        if not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{40}", revision):
            raise CoverageError("GitHub returned an invalid revision.")
        if changed_only and previous and previous["revision"] == revision:
            return None
        notify("Downloading pinned source")
        file_map = {}
        files = unpack(
            fetch(f"https://codeload.github.com/{repo}/zip/{revision}", LIMIT), file_map
        )
    else:
        notify("Reading project folder")
        files = snapshot(root)
        file_map = local_manifest(root, files)
        if changed_only and previous and previous["files"] == file_map:
            return None
    if cancelled():
        raise CoverageError("Run cancelled.")
    with tempfile.TemporaryDirectory(prefix="benchslip-github-") as temp:
        target = Path(temp) if remote else root
        report = run(
            target, profile, files=files, notify=notify, cancelled=cancelled, **engines
        )
        from suites import test_candidates

        report["test_files"] = test_candidates(files)
        if suite_image and not cancelled():
            from suites import suite

            notify("Running isolated tests")
            report["checks"].extend(suite(files, suite_image, suite_kind))
            report["decision"] = decision(report["checks"])
        before = previous["files"] if previous else {}
        changes = {
            "added": sorted(file_map.keys() - before.keys()),
            "removed": sorted(before.keys() - file_map.keys()),
            "modified": sorted(
                p for p in file_map.keys() & before.keys() if file_map[p] != before[p]
            ),
        }
        report.update(
            config=config_id,
            source_snapshot=report["snapshot"],
            snapshot=manifest_digest(file_map),
            project=project,
            project_name=repo if remote else root.name,
            revision=revision,
            files=file_map,
            changes=changes,
            previous=previous["id"] if previous else None,
        )
        save(report, target)
    return report
