"""Run the packaged audit engine inside the browser worker."""
import json
import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/benchslip")
import engine
from integrations import attach_keploy, simplicity_prompt
from inventory import manifest_digest, visible
from records import brief, differences, html_report, sarif
from suites import test_candidates
from tracking import unpack


def browser_compile(args, data, work):
    if args != [sys.executable, "-I", "-S", "-c", engine.PY_CHECK]:
        raise engine.CoverageError("This engine requires the desktop runner.")
    try:
        compile(data, "<source>", "exec")
    except SyntaxError as exc:
        return subprocess.CompletedProcess(args, 1, str(exc.lineno or 0).encode(), b"")
    return subprocess.CompletedProcess(args, 0, b"", b"")


engine.execute = browser_compile


def folder_snapshot(root):
    files, manifest = {}, {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if not visible(relative.parts):
            continue
        data = path.read_bytes()
        manifest[relative.as_posix()] = hashlib.sha256(data).hexdigest()
        if path.suffix.lower() in engine.SUFFIX or path.name in engine.MARKERS:
            files[relative.as_posix()] = data
    return files, manifest


def audit(archive, repo, revision, profile, previous):
    manifest = {}
    if archive is None:
        files, manifest = folder_snapshot(Path("/selected"))
    else:
        files = unpack(archive, manifest)
    root = Path("/project")
    root.mkdir(exist_ok=True)
    report = engine.run(root, profile, files=files)
    from js import parseSource
    for row in report["checks"]:
        path = row["path"]
        ext = Path(path).suffix.lower()
        if row["status"] != "skip" or not (
            row["check"] == "Node syntax" or
            row["check"] == "Stack coverage" and ext in {".ts", ".tsx", ".jsx"}
        ):
            continue
        try:
            parsed = json.loads(parseSource(path, files[path].decode("utf-8-sig")))
        except UnicodeError:
            parsed = {"status": "error", "detail": "Source is not UTF-8.", "line": 0}
        row.update(check="JavaScript syntax" if ext in {".js", ".mjs", ".cjs"} else "TypeScript/JSX syntax",
                   rule="syntax", **parsed)
    report["decision"] = engine.decision(report["checks"])
    before = previous.get("files", {})
    report.update(project=repo, project_name=repo, revision=revision,
                  source_snapshot=report["snapshot"], snapshot=manifest_digest(manifest),
                  files=manifest, test_files=test_candidates(files), previous=previous.get("id"),
                  changes=dict(added=sorted(manifest.keys() - before.keys()),
                               removed=sorted(before.keys() - manifest.keys()),
                               modified=sorted(k for k in before.keys() & manifest.keys() if before[k] != manifest[k])))
    return report


def present(report, previous):
    return dict(report=report, brief=brief(report), simplicity=simplicity_prompt(report),
                html=html_report(report), sarif=sarif(report),
                diff=differences(report, previous) if previous else None)
