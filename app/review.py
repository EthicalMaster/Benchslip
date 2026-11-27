"""Bind owner-reviewed, local evidence to a release run without executing it."""

import copy
import hashlib
import json
import stat
import uuid
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from engine import CoverageError, decision, snapshot, source_digest
from local_paths import local_path


def read_evidence(path):
    path = local_path(path)
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or getattr(info, "st_file_attributes", 0) & 1024
    ):
        raise CoverageError("Evidence must be a local regular file.")
    with path.open("rb") as stream:
        data = stream.read(2 * 1024 * 1024 + 1)
    if not data.strip() or len(data) > 2 * 1024 * 1024:
        raise CoverageError("Evidence is empty or exceeds 2 MiB.")
    return data


def junit(data, case_results=None):
    # Accept UTF-8 only. Reject declarations that can define expanding entities.
    text = data.decode("utf-8-sig")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper() or "\x00" in text:
        raise CoverageError("Unsupported XML declaration or encoding.")
    tree = ET.fromstring(text)
    if tree.tag not in {"testsuites", "testsuite"}:
        raise CoverageError("Expected a JUnit testsuite or testsuites.")
    for parent in tree.iter():
        if parent.tag in {"testsuite", "testsuites"} and any(
            c.tag
            not in {"testsuite", "testcase", "properties", "system-out", "system-err"}
            for c in parent
        ):
            raise CoverageError("Unsupported suite-level result.")
    # Bound work on deeply nested, synthetic or malformed XML.
    stack = [(tree, 0)]
    while stack:
        element, depth = stack.pop()
        if depth > 24:
            raise CoverageError("JUnit nesting limit exceeded.")
        stack.extend((child, depth + 1) for child in element)
    cases = list(tree.iter("testcase"))
    failed = sum(any(c.tag in {"failure", "error"} for c in case) for case in cases)
    skipped = sum(case.find("skipped") is not None for case in cases)
    if any(
        c.tag
        not in {"failure", "error", "skipped", "system-out", "system-err", "properties"}
        for case in cases
        for c in case
    ):
        raise CoverageError("Unsupported testcase status.")
    for case in cases:
        label = case.get("status", "").lower()
        if label in {"disabled", "notrun", "skipped"}:
            if case.find("skipped") is None:
                skipped += 1
        elif label not in {"", "run", "passed", "pass", "completed"}:
            raise CoverageError("Unknown JUnit testcase status.")
    # Summary-only or inconsistent counts must never produce a pass.
    for suite in [tree, *tree.iterfind(".//testsuite")]:
        contained = list(suite.iter("testcase"))
        for attr, actual in (
            ("tests", len(contained)),
            ("failures", sum(c.find("failure") is not None for c in contained)),
            ("errors", sum(c.find("error") is not None for c in contained)),
            ("skipped", sum(c.find("skipped") is not None for c in contained)),
        ):
            if attr in suite.attrib and int(suite.attrib[attr]) != actual:
                raise CoverageError("JUnit totals disagree with testcase elements.")
    if case_results is not None:
        for case in cases:
            name = ".".join(filter(None, [case.get("classname"), case.get("name")]))[
                :240
            ]
            if case.find("failure") is not None or case.find("error") is not None:
                outcome = "fail"
            elif case.find("skipped") is not None or case.get("status", "").lower() in {
                "disabled",
                "notrun",
                "skipped",
            }:
                outcome = "skip"
            else:
                outcome = "pass"
            case_results.append((name or "Unnamed test", outcome))
    status = "fail" if failed else "skip" if skipped or not cases else "pass"
    return (
        status,
        f"Owner-supplied JUnit: {len(cases)} cases, {failed} failed, {skipped} skipped.",
    )


def receipt(data, category, snapshot_id):
    try:
        item = json.loads(data)
        if (
            not isinstance(item, dict)
            or item.get("category") != category
            or item.get("snapshot") != snapshot_id
            or item.get("outcome") not in {"pass", "fail", "incomplete"}
            or not isinstance(item.get("basis"), str)
            or not item["basis"].strip()
        ):
            raise ValueError()
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return "error", "Invalid receipt, wrong category or different source digest."
    if item["outcome"] == "pass":
        return "attested", "Owner attested external evidence for this source digest."
    return (
        "fail" if item["outcome"] == "fail" else "manual"
    ), "Owner reported " + item["outcome"] + "."


def reviewed(original, root, junit_file, security_file, deployment_file):
    root = local_path(root).resolve(strict=True)
    if original["profile"] != "release" or original.get("parent"):
        raise CoverageError("Select an original release scan.")
    files = snapshot(root)
    if "source_snapshot" in original:
        from inventory import manifest_digest, local_manifest

        current_snapshot = manifest_digest(local_manifest(root, files))
    else:
        current_snapshot = source_digest(files)
    if (
        hashlib.sha256(bytes(root)).hexdigest()[:20] != original["project"]
        or current_snapshot != original["snapshot"]
    ):
        raise CoverageError(
            "Folder or source snapshot differs. Run a new release scan."
        )
    report = copy.deepcopy(original)
    inputs = {
        "Functional regression": junit_file,
        "Dependency and secrets review": security_file,
        "Build and deployment rehearsal": deployment_file,
    }
    for row in report["checks"]:
        label = row["check"]
        if label in inputs:
            data = read_evidence(inputs[label])
            row["evidence_sha256"] = hashlib.sha256(data).hexdigest()
            if label == "Functional regression":
                try:
                    row["status"], row["detail"] = junit(data)
                except (ET.ParseError, ValueError, UnicodeError, CoverageError):
                    row.update(
                        status="error", detail="Invalid or unsupported JUnit evidence."
                    )
            else:
                row["status"], row["detail"] = receipt(
                    data, label, original["snapshot"]
                )
        elif label == "Owner review":
            row.update(
                status="attested",
                detail="Owner explicitly accepted residual risk for this snapshot.",
            )
    report.update(
        id=uuid.uuid4().hex,
        parent=original["id"],
        started=datetime.now(UTC).isoformat(),
        decision=decision(report["checks"]),
    )
    return report
