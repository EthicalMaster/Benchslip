"""Run a reviewed local fixture suite in an already-installed Docker image."""

import os
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

from engine import CoverageError, result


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
        "node": ["node", "--test"],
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
            output = (out.stdout + out.stderr).decode("utf-8", "replace")
            count = re.search(
                r"Ran (\d+) tests? in" if kind == "python" else r"(?:#|ℹ) tests (\d+)",
                output,
            )
            if out.returncode not in (0, 1) or not count:
                status, detail = (
                    "error",
                    "Runner unavailable or test count could not be verified.",
                )
            elif out.returncode == 0 and re.search(
                r"(?:skipped=|(?:#|ℹ) skipped )[1-9]", output
            ):
                status, detail = "skip", "Suite contains skipped tests."
            elif not int(count[1]):
                status, detail = "skip", "No tests discovered."
            else:
                status = "pass" if out.returncode == 0 else "fail"
                detail = f"{count[1]} tests discovered. Runner exit {out.returncode}."
            return result(
                "Isolated " + kind + " suite", status, detail, code=out.returncode
            )
        except (OSError, subprocess.TimeoutExpired, CoverageError):
            return result(
                "Isolated " + kind + " suite",
                "error",
                "Runner timed out or exceeded its output limit.",
            )
        finally:
            subprocess.run(
                [docker, "--context", "default", "rm", "-f", name],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
