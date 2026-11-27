"""Import explicitly attributed replay evidence without retaining request payloads."""

import copy
import hashlib
import uuid
from datetime import UTC, datetime
from xml.etree.ElementTree import ParseError

from engine import CoverageError, decision, result
from review import junit


def attach_keploy(report, data, expected_snapshot, *, generic=False):
    if not expected_snapshot or report["snapshot"] != expected_snapshot:
        raise CoverageError(
            "Select the report for the snapshot that produced this replay."
        )
    if not 0 < len(data) <= 2 * 1024 * 1024:
        raise CoverageError("Select a JUnit XML file smaller than 2 MiB.")
    try:
        cases = []
        status, summary = junit(data, cases if generic else None)
    except (ValueError, ParseError, CoverageError) as exc:
        raise CoverageError(
            "Unsupported replay XML. Export Keploy's JUnit report and check its totals."
        ) from exc
    updated = copy.deepcopy(report)
    updated.update(
        id=uuid.uuid4().hex,
        parent=report["id"],
        started=datetime.now(UTC).isoformat(),
        previous=report.get("previous"),
    )
    evidence = result(
        "JUnit suite · imported" if generic else "Keploy replay · imported",
        status,
        summary,
    )
    evidence["evidence_sha256"] = hashlib.sha256(data).hexdigest()
    evidence["attribution"] = "Owner associated this export with this snapshot."
    updated["checks"].append(evidence)
    for name, outcome in cases:
        updated["checks"].append(result("Imported test", outcome, name, rule=name))
    updated["decision"] = decision(updated["checks"])
    return updated


def simplicity_prompt(report):
    from records import brief

    return (
        brief(report)
        + """
    
Simplicity review (inspired by DietrichGebert/ponytail)
Start with the highest-impact confirmed failure. Identify the existing function or library that already owns the behavior.
Describe the smallest change that fixes it and the regression test that demonstrates it.
For suspected dead or duplicate code, check callers, public interfaces, configuration, and dynamic use before proposing deletion.
List optional cleanup separately. Apply only the requested correction and report the verified outcome.
"""
    )
