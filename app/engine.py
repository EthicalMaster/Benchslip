"""Read-only checks for a trusted, stationary local source tree."""

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from local_paths import local_path
from scanners import bandit_check, vulture_check

IGNORE = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "coverage",
    "backups",
    "data",
    "logs",
    "reports",
    ".tox",
}
SUFFIX = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"}
MARKERS = {
    "openapi.json",
    "swagger.json",
    "package.json",
    "Dockerfile",
    "pyproject.toml",
    "requirements.txt",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "SKILL.md",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "uv.lock",
    "tsconfig.json",
    "compose.yaml",
    "docker-compose.yml",
}
PY_CHECK = """import sys
try:
    compile(sys.stdin.buffer.read(), '<source>', 'exec')
except SyntaxError as error:
    print(error.lineno or 0)
    sys.exit(1)
"""


class CoverageError(Exception):
    pass


def snapshot(root):
    files = {}
    entries = total = 0

    def raise_io(error):
        raise error

    for folder, dirs, names in os.walk(root, onerror=raise_io):
        entries += len(dirs) + len(names)
        if entries > 30000:
            raise CoverageError("Directory entry limit exceeded.")
        dirs[:] = sorted(
            d for d in dirs if d.lower() not in IGNORE and not d.startswith(".")
        )
        directory_names = set(dirs)
        for name in [*dirs, *sorted(names)]:
            path = Path(folder, name)
            if (
                name not in directory_names
                and path.suffix.lower() not in SUFFIX
                and name not in MARKERS
            ):
                continue
            if any(ord(c) < 32 or ord(c) == 127 for c in name):
                raise CoverageError("Control character in source filename.")
            info = path.lstat()
            if (
                stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & 1024
            ):
                raise CoverageError("Source contains a link or reparse point.")
            if name in directory_names:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_nlink > 1:
                raise CoverageError("Special or multiply linked source file.")
            with path.open("rb") as stream:
                data = stream.read(1024 * 1024 + 1)
            total += len(data)
            if (
                len(data) > 1024 * 1024
                or total > 32 * 1024 * 1024
                or len(files) >= 1500
            ):
                raise CoverageError("Source size or count limit exceeded.")
            files[path.relative_to(root).as_posix()] = data
    return files


def tool_path(value, root, name):
    if value is None:
        return None
    path = Path(value)
    if not path.is_absolute():
        raise CoverageError("An approved engine needs an absolute path.")
    path = local_path(path).resolve(strict=True)
    if (
        path.is_relative_to(root)
        or not path.is_file()
        or not os.access(path, os.X_OK)
        or path.name.lower() not in {name, name + ".exe"}
    ):
        raise CoverageError("Engine must be an approved executable outside the target.")
    return str(path)


def execute(args, data, work, timeout=8):
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
    env.update(HOME=work, TEMP=work, TMP=work, USERPROFILE=work)
    # Input files are bounded before parsing. Drain each output pipe with a hard cap.
    with tempfile.TemporaryFile(dir=work) as input_stream:
        input_stream.write(data)
        input_stream.seek(0)
        with subprocess.Popen(
            args,
            stdin=input_stream,
            cwd=work,
            env=env,
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as child:
            outputs = [b"", b""]
            overflow = threading.Event()

            def read_pipe(pipe, index):
                with pipe:
                    outputs[index] = pipe.read(1024 * 1024 + 1)
                    if len(outputs[index]) > 1024 * 1024:
                        overflow.set()
                        child.kill()

            readers = [
                threading.Thread(target=read_pipe, args=(pipe, index))
                for index, pipe in enumerate((child.stdout, child.stderr))
            ]
            for reader in readers:
                reader.start()
            try:
                child.wait(timeout=timeout)
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait()
                for reader in readers:
                    reader.join()
            if overflow.is_set():
                raise CoverageError("Engine output limit exceeded.")
            return subprocess.CompletedProcess(args, child.returncode, *outputs)


def result(check, status, detail, path="", line=0, rule="", code=None):
    return {
        "check": check,
        "status": status,
        "detail": detail,
        "path": path,
        "line": line,
        "rule": rule,
        "exit_code": code,
    }


def js_mode(path, packages):
    if path.endswith(".mjs"):
        return "module"
    if path.endswith(".js"):
        for parent in Path(path).parents:
            if parent.as_posix() in packages:
                return packages[parent.as_posix()]
    return "commonjs"


def source_digest(files):
    digest = hashlib.sha256()
    for path, data in sorted(files.items()):
        digest.update(
            hashlib.sha256(os.fsencode(path)).digest() + hashlib.sha256(data).digest()
        )
    return digest.hexdigest()


def decision(rows):
    statuses = {row["status"] for row in rows}
    if "fail" in statuses:
        return "blocked"
    return "eligible" if rows and statuses <= {"pass", "attested"} else "incomplete"


def run(
    root,
    profile="quick",
    node=None,
    ruff=None,
    notify=lambda line: None,
    cancelled=lambda: False,
    bandit=None,
    vulture=None,
    files=None,
):
    root = local_path(root).resolve(strict=True)
    if not root.is_dir() or profile not in {"quick", "standard", "release"}:
        raise CoverageError("Select a project directory and a supported profile.")
    started = time.monotonic()
    report = {
        "id": uuid.uuid4().hex,
        "project": hashlib.sha256(os.fsencode(root)).hexdigest()[:20],
        "started": datetime.now(UTC).isoformat(),
        "policy": "1",
        "profile": profile,
        "checks": [],
        "engines": {"python": sys.version.split()[0]},
        "snapshot": None,
    }
    rows = report["checks"]

    def add(*args, **kwargs):
        if len(rows) == 5000 and args[0] not in {
            "Coverage",
            "Functional regression",
            "Dependency and secrets review",
            "Build and deployment rehearsal",
            "Owner review",
        }:
            raise CoverageError("Finding limit exceeded.")
        row = result(*args, **kwargs)
        rows.append(row)
        notify(f"{row['check']} · {row['status']}  {row['path']}")

    try:
        notify("Reading source inventory")
        if files is None:
            files = snapshot(root)
        from contracts import verify
        verify(files, add)
        packages = {}
        for path, data in sorted(files.items()):
            if Path(path).name in {"go.mod", "Cargo.toml", "pom.xml"}:
                add(
                    "Stack coverage",
                    "skip",
                    "Native toolchain tests are required for this component.",
                    path,
                )
            if Path(path).name == "SKILL.md":
                lines = data.decode("utf-8", "replace").splitlines()
                end = next(
                    (i for i, line in enumerate(lines[1:], 1) if line == "---"), 0
                )
                header = lines[1:end] if lines and lines[0] == "---" else []
                valid = all(
                    any(
                        line.startswith(key + ":") and line.split(":", 1)[1].strip()
                        for line in header
                    )
                    for key in ("name", "description")
                )
                add(
                    "Skill metadata",
                    "pass" if valid else "skip",
                    "Found name and description."
                    if valid
                    else "Review skill metadata manually.",
                    path,
                )
            if Path(path).name == "pyproject.toml":
                import tomllib

                try:
                    tomllib.loads(data.decode("utf-8"))
                    add("Python manifest", "pass", "Valid TOML syntax.", path)
                except (ValueError, RecursionError):
                    add(
                        "Python manifest",
                        "fail",
                        "Invalid TOML.",
                        path,
                        rule="manifest",
                    )
            if Path(path).name == "package.json":
                try:
                    pkg = json.loads(data)
                    if not isinstance(pkg, dict) or pkg.get("type", "commonjs") not in {
                        "module",
                        "commonjs",
                    }:
                        raise ValueError()
                    packages[Path(path).parent.as_posix()] = pkg.get("type", "commonjs")
                    add("Package manifest", "pass", "Parsed package type.", path)
                except (ValueError, TypeError, UnicodeError, RecursionError):
                    add(
                        "Package manifest",
                        "fail",
                        "Invalid manifest or module type.",
                        path,
                        rule="manifest",
                    )
        report["snapshot"] = source_digest(files)
        report["inventory"] = len(files)
        node = tool_path(node, root, "node")
        ruff = tool_path(ruff, root, "ruff")
        if local_path(tempfile.gettempdir()).resolve().is_relative_to(root):
            raise CoverageError("Temporary workspace overlaps the project.")
        bandit = tool_path(bandit, root, "bandit")
        vulture = tool_path(vulture, root, "vulture")
        with tempfile.TemporaryDirectory(prefix="benchslip-") as work:
            for name, executable in (
                ("node", node),
                ("ruff", ruff),
                ("bandit", bandit),
                ("vulture", vulture),
            ):
                if executable:
                    probe = execute([executable, "--version"], b"", work)
                    version = (
                        probe.stdout.decode("ascii", "replace").splitlines() or [""]
                    )[0].strip()
                    if probe.returncode or not re.fullmatch(
                        r"(?:v|ruff |bandit |vulture |bandit\.exe |vulture\.exe )?\d+(?:\.\d+){1,2}",
                        version,
                    ):
                        raise CoverageError("Unrecognized engine version.")
                    report["engines"][name] = version
            processed = 0
            for path, data in sorted(files.items()):
                if cancelled() or time.monotonic() - started > 180:
                    raise CoverageError("Cancelled or total time budget reached.")
                ext = Path(path).suffix.lower()
                if ext not in {".py", ".js", ".mjs", ".cjs"}:
                    if ext in {".tsx", ".jsx", ".ts"} or Path(path).name in {
                        "Dockerfile",
                        "compose.yaml",
                        "docker-compose.yml",
                    }:
                        add(
                            "Stack coverage",
                            "skip",
                            "No enabled adapter for this source type.",
                            path,
                        )
                    continue
                processed += 1
                if ext == ".py":
                    proc = execute(
                        [sys.executable, "-I", "-S", "-c", PY_CHECK], data, work
                    )
                    valid_failure = (
                        proc.returncode == 1 and proc.stdout.strip().isdigit()
                    )
                    line = int(proc.stdout.strip()) if valid_failure else 0
                    engine = "Python syntax"
                elif node:
                    proc = execute(
                        [node, "--input-type=" + js_mode(path, packages), "--check"],
                        data,
                        work,
                    )
                    valid_failure = (
                        proc.returncode == 1 and b"SyntaxError:" in proc.stderr
                    )
                    match = re.search(rb"\[stdin\]:(\d+)", proc.stderr)
                    line = int(match[1]) if match else 0
                    engine = "Node syntax"
                else:
                    add(
                        "Node syntax",
                        "skip",
                        "Approve an installed Node executable.",
                        path,
                    )
                    continue
                status = (
                    "pass"
                    if proc.returncode == 0
                    else "fail"
                    if valid_failure
                    else "error"
                )
                add(
                    engine,
                    status,
                    {
                        "pass": "Parsed.",
                        "fail": "Syntax error.",
                        "error": "Parser error.",
                    }[status],
                    path,
                    line,
                    "syntax" if status == "fail" else "",
                    proc.returncode,
                )
                if ext == ".py" and profile != "quick":
                    for executable, name, check in (
                        (bandit, "Bandit", bandit_check),
                        (vulture, "Vulture", vulture_check),
                    ):
                        if executable:
                            check(executable, data, work, path, execute, add)
                        else:
                            add(
                                name,
                                "skip",
                                "Approve an installed " + name + " executable.",
                                path,
                            )
                    if not ruff:
                        add(
                            "Ruff",
                            "skip",
                            "Approve an installed Ruff executable.",
                            path,
                        )
                        continue
                    proc = execute(
                        [
                            ruff,
                            "check",
                            "--isolated",
                            "--no-cache",
                            "--output-format=json",
                            "--stdin-filename",
                            "source.py",
                            "-",
                        ],
                        data,
                        work,
                    )
                    parse_ruff(proc, path, add)
            if not processed:
                add(
                    "Source coverage",
                    "skip",
                    "No supported Python or plain JavaScript files.",
                )
    except (
        OSError,
        ValueError,
        subprocess.TimeoutExpired,
        CoverageError,
        RuntimeError,
    ) as err:
        add(
            "Coverage",
            "error",
            str(err)
            if isinstance(err, CoverageError)
            else "Input or engine unavailable.",
        )
    if cancelled() and not any(row["check"] == "Coverage" for row in rows):
        add("Coverage", "error", "Cancelled.")
    if profile == "release":
        for requirement in (
            "Functional regression",
            "Dependency and secrets review",
            "Build and deployment rehearsal",
            "Owner review",
        ):
            add(requirement, "manual", "Required release evidence outstanding.")
    report["decision"] = decision(rows)
    report["seconds"] = round(time.monotonic() - started, 3)
    return report


def parse_ruff(proc, path, add):
    try:
        issues = json.loads(proc.stdout)
        if (
            not isinstance(issues, list)
            or len(issues) > 1000
            or proc.returncode != int(bool(issues))
        ):
            raise ValueError()
        parsed = []
        for issue in issues:
            code, line = issue["code"], issue["location"]["row"]
            if (
                not re.fullmatch(r"[A-Z]+[0-9]+", code)
                or type(line) is not int
                or line < 1
            ):
                raise ValueError()
            parsed.append((code, line))
    except (TypeError, KeyError, ValueError, UnicodeError, RecursionError):
        add("Ruff", "error", "Unsupported Ruff output.", path, code=proc.returncode)
        return
    for code, line in parsed:
        add(
            "Ruff", "fail", "Inspect this lint rule.", path, line, code, proc.returncode
        )
    if not parsed:
        add("Ruff", "pass", "No diagnostics.", path, code=0)
