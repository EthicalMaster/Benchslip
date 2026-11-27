import argparse
import json
import sqlite3
import sys
from pathlib import Path

from engine import CoverageError, run
from planning import plan as project_plan
from records import brief, differences, html_report, records, sarif, save


def main():
    parser = argparse.ArgumentParser(prog="Benchslip")
    subs = parser.add_subparsers(dest="action")
    subs.add_parser("gui")
    subs.add_parser("history")
    plan = subs.add_parser("plan")
    plan.add_argument("project", type=Path)
    scan = subs.add_parser("scan")
    scan.add_argument("project", type=Path)
    scan.add_argument(
        "--profile", choices=("quick", "standard", "release"), default="quick"
    )
    scan.add_argument("--node", help="absolute path to approved Node executable")
    scan.add_argument("--ruff", help="absolute path to approved Ruff executable")
    scan.add_argument("--bandit", help="approved Bandit executable")
    scan.add_argument("--vulture", help="approved Vulture executable")
    review = subs.add_parser("review", help="Owner review of an existing release run")
    review.add_argument("id")
    review.add_argument("project", type=Path)
    review.add_argument("--junit", required=True)
    review.add_argument("--security-evidence", required=True)
    review.add_argument("--deployment-evidence", required=True)
    review.add_argument(
        "--accept-reviewed-snapshot",
        action="store_true",
        required=True,
        help="Confirm evidence covers this exact source and accept remaining risks",
    )
    export = subs.add_parser("export")
    export.add_argument("id")
    export.add_argument(
        "--format", choices=("brief", "json", "diff", "sarif", "html"), default="brief"
    )
    args = parser.parse_args()
    if args.action in (None, "gui"):
        import tkinter

        from desktop import launch

        try:
            launch()
        except tkinter.TclError:
            raise CoverageError(
                "Desktop display unavailable. Use plan, scan or history from the CLI."
            ) from None
        return 0
    if args.action == "plan":
        print(json.dumps(project_plan(args.project), indent=2))
    elif args.action == "scan":
        r = run(
            args.project,
            args.profile,
            args.node,
            args.ruff,
            notify=lambda s: print(s, file=sys.stderr),
            bandit=args.bandit,
            vulture=args.vulture,
        )
        save(r, args.project)
        print(json.dumps(r, indent=2))
        return {"eligible": 0, "blocked": 1, "incomplete": 2}[r["decision"]]
    elif args.action == "history":
        for r in records():
            print(r["id"], r["started"], r["profile"], r["decision"])
    else:
        history = records()
        r = next((v for v in history if v["id"] == args.id), None)
        if r is None:
            raise CoverageError("Unknown run ID.")
        if args.action == "review":
            from review import reviewed

            r = reviewed(
                r,
                args.project,
                args.junit,
                args.security_evidence,
                args.deployment_evidence,
            )
            save(r, args.project)
            print(json.dumps(r, indent=2))
            return {"eligible": 0, "blocked": 1, "incomplete": 2}[r["decision"]]
        if args.format == "diff":
            previous = next(
                (
                    v
                    for v in history[history.index(r) + 1 :]
                    if (v["project"], v["profile"], v["policy"])
                    == (r["project"], r["profile"], r["policy"])
                ),
                None,
            )
            if previous is None:
                raise CoverageError("No earlier matching run.")
            print(json.dumps(differences(r, previous), indent=2))
        elif args.format == "sarif":
            print(json.dumps(sarif(r), indent=2))
        elif args.format == "html":
            print(html_report(r))
        else:
            print(brief(r) if args.format == "brief" else json.dumps(r, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (CoverageError, OSError, sqlite3.Error, ValueError, ImportError) as error:
        print(
            str(error)
            if isinstance(error, CoverageError)
            else "Local operation failed. Check paths, permissions and installed components.",
            file=sys.stderr,
        )
        sys.exit(2)
