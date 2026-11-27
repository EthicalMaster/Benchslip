"""Parse external diagnostics into bounded, source-free records."""

import json
import re
from pathlib import Path


def bandit_check(exe, data, work, path, execute, add):
    # Fixed filename keeps all machine-generated path strings out of reports.
    staged = Path(work, "source.py")
    staged.write_bytes(data)
    proc = execute([exe, "-q", "-f", "json", "source.py"], b"", work)
    try:
        payload = json.loads(proc.stdout)
        issues = payload["results"]
        if (
            payload["errors"] != []
            or not isinstance(issues, list)
            or len(issues) > 1000
            or proc.returncode != int(bool(issues))
        ):
            raise ValueError()
        parsed = []
        for issue in issues:
            rule, severity, line = (
                issue["test_id"],
                issue["issue_severity"],
                issue["line_number"],
            )
            if (
                not re.fullmatch(r"B\d{3}", rule)
                or severity not in {"LOW", "MEDIUM", "HIGH"}
                or type(line) is not int
                or line < 1
            ):
                raise ValueError()
            parsed.append((rule, severity, line))
    except (TypeError, KeyError, ValueError, RecursionError):
        add(
            "Bandit",
            "error",
            "Unsupported or partial Bandit output.",
            path,
            code=proc.returncode,
        )
        return
    for rule, severity, line in parsed:
        add(
            "Bandit",
            "fail",
            "Bandit severity " + severity + ". Review the flagged line.",
            path,
            line,
            rule,
            proc.returncode,
        )
    if not parsed:
        add("Bandit", "pass", "No diagnostics.", path, code=0)


def vulture_check(exe, data, work, path, execute, add):
    Path(work, "source.py").write_bytes(data)
    proc = execute([exe, "--min-confidence", "100", "source.py"], b"", work)
    if proc.returncode == 0 and not proc.stdout.strip() and not proc.stderr.strip():
        add(
            "Vulture",
            "pass",
            "No 100%-confidence candidates in this file.",
            path,
            code=0,
        )
        return
    lines = proc.stdout.splitlines()
    if proc.returncode == 3 and 0 < len(lines) <= 1000:
        found = [
            re.fullmatch(rb"source\.py:(\d+): .+ \(100% confidence\)", line)
            for line in lines
        ]
        if all(found):
            for match in found:
                add(
                    "Vulture",
                    "manual",
                    "Review dead-code candidate before any change.",
                    path,
                    int(match[1]),
                    "candidate",
                    3,
                )
            return
    add(
        "Vulture",
        "error",
        "Unexpected Vulture status or output.",
        path,
        code=proc.returncode,
    )
