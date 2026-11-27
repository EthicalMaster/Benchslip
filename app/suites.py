"""Run a reviewed local fixture suite in an already-installed Docker image."""

import os
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from xml.etree import ElementTree as ET

from review import junit

from engine import CoverageError, result


def test_candidates(files):
    found = {"python": [], "node": []}
    for name in sorted(files):
        path = Path(name)
        if path.parts[0] == "tests" and path.match("test*.py"):
            found["python"].append(name)
        if path.suffix in {".js", ".cjs", ".mjs"} and (
            ".test." in path.name or path.parts[0] == "test"
        ):
            found["node"].append(name)
    return found


def case_rows(kind, proc):
    """Accept only complete case evidence consistent with the process exit."""
    cases = []
    if kind == "python":
        output = proc.stderr.decode("utf-8", "replace").replace("\r\n", "\n")
        total = re.search(r"^Ran (\d+) tests? in ", output, re.MULTILINE)
        for name, outcome in re.findall(
            r"^\w+ \(([\w.]+)\) \.\.\. (ok|FAIL|ERROR|unexpected success|expected failure|skipped[^\n]*)$",
            output,
            re.MULTILINE,
        ):
            status = (
                "pass"
                if outcome == "ok"
                else "skip"
                if outcome.startswith(("skipped", "expected"))
                else "fail"
            )
            cases.append((name, status))
        if not total or len(cases) != int(total[1]):
            raise CoverageError("Incomplete unittest case output.")
    else:
        junit(proc.stdout, cases)
    if proc.returncode != int(any(status == "fail" for _, status in cases)):
        raise CoverageError("Runner exit and test outcomes disagree.")
    return [
        result("Executed test", status, name[:240], rule=name[:240])
        for name, status in cases
    ] or [result("Test discovery", "skip", "No tests discovered.")]


def suite(files, image, kind):
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise CoverageError("Provide the full digest ID of an installed test image.")
    docker = shutil.which("docker")
    if not docker:
        raise CoverageError(
            "Docker is unavailable. Install Docker and start the local engine."
        )
    name = "benchslip-" + uuid.uuid4().hex
    commands = {
        "python": ["python", "-m", "unittest", "discover", "-s", "tests", "-v"],
        "node": ["node", "--test", "--test-reporter=junit"],
    }
    command = commands[kind]
    with tempfile.TemporaryDirectory(prefix="benchslip-suite-") as work:
        for rel, data in files.items():
            path = Path(work, rel)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        args = [
            docker,
            "--context",
            "default",
            "run",
            "--pull=never",
            "--name",
            name,
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--memory=384m",
            "--cpus=1",
            "--pids-limit=96",
            "--user=65534:65534",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=32m",
            "--mount",
            "type=bind,src=" + work + ",dst=/src,readonly",
            "--workdir=/src",
            "--log-driver=none",
            "--entrypoint",
            command[0],
            image,
            *command[1:],
        ]
        os.chmod(work, 0o755)
        try:
            from engine import execute

            out = execute(args, b"", work, timeout=120)
            return case_rows(kind, out)
        except (
            OSError,
            ValueError,
            ET.ParseError,
            subprocess.TimeoutExpired,
            CoverageError,
        ) as exc:
            detail = (
                str(exc)
                if isinstance(exc, CoverageError)
                else "Runner unavailable, timed out or returned unreadable evidence."
            )
            return [result("Isolated " + kind + " suite", "error", detail)]
        finally:
            subprocess.run(
                [docker, "--context", "default", "rm", "-f", name],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
