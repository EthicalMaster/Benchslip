"""Run the packaged audit engine inside the browser worker."""
import ast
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


def purpose_checks(files, purpose):
    """Find review candidates without executing project code."""
    if purpose not in {"simplicity", "security"}:
        return []
    rows = []
    for path, source in files.items():
        if not path.endswith(".py"):
            continue
        try:
            tree = ast.parse(source)
        except (ValueError, SyntaxError, RecursionError):
            continue
        nodes = list(ast.walk(tree))
        if purpose == "simplicity":
            used = {node.id for node in nodes if isinstance(node, ast.Name)}
            exported = {node.value for node in nodes if isinstance(node, ast.Constant) and isinstance(node.value, str)}
            for stmt in tree.body:
                if not isinstance(stmt, (ast.Import, ast.ImportFrom)) or getattr(stmt, "module", "") == "__future__":
                    continue
                for alias in stmt.names:
                    name = alias.asname or alias.name.split(".")[0]
                    if name != "*" and name not in used | exported:
                        rows.append(engine.result("Unused import review", "manual",
                            "Check whether this import is needed for registration, side effects or public exports.",
                            path, stmt.lineno, "unreferenced-import"))
        else:
            for node in nodes:
                if isinstance(node, ast.Call) and any(kw.arg == "verify" and isinstance(kw.value, ast.Constant)
                        and kw.value.value is False for kw in node.keywords):
                    rows.append(engine.result("Python security review", "manual",
                        "Inspect whether this call disables HTTPS certificate verification.",
                        path, node.lineno, "verify-false"))
        if len(rows) >= 500:
            rows = rows[:500]
            rows.append(engine.result("Coverage", "skip", "Purpose-specific review stopped at 500 candidates."))
            break
    return rows


def audit(archive, repo, revision, profile, previous, purpose="general"):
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
    if purpose.startswith("team:"):
        agents = purpose[5:].split(",")
        for agent, scope in (("Trace", "simplicity"), ("Guard", "security")):
            if agent in agents:
                report["checks"].extend(purpose_checks(files, scope))
    else:
        report["checks"].extend(purpose_checks(files, purpose))
    report["purpose"] = purpose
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
