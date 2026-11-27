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
    subs.add_parser("dashboard")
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
    track = subs.add_parser(
        "track", help="Refresh a local folder or a public GitHub repository"
    )
    track.add_argument("source")
    track.add_argument(
        "--suite-image", help="Installed Docker image ID for a reviewed local suite"
    )
    track.add_argument("--suite-kind", choices=("python", "node"), default="python")
    track.add_argument("--watch", action="store_true")
    track.add_argument("--interval", type=int, default=60)
    track.add_argument(
        "--profile", choices=("quick", "standard", "release"), default="quick"
    )
    for name in ("node", "ruff", "bandit", "vulture"):
        track.add_argument("--" + name)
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
    replay = subs.add_parser(
        "keploy", help="Attach an owner-verified Keploy JUnit export to a run"
    )
    replay.add_argument("id")
    replay.add_argument("--junit", required=True)
    replay.add_argument(
        "--snapshot", required=True, help="Confirmed source digest for the replay"
    )
    export = subs.add_parser("export")
    export.add_argument("id")
    export.add_argument(
        "--format",
        choices=("brief", "simplicity", "json", "diff", "sarif", "html"),
        default="brief",
    )
    args = parser.parse_args()
    if args.action in (None, "dashboard"):
        from dashboard import launch

        launch()
        return 0
    if args.action == "gui":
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
    elif args.action == "track":
        import time
        from tracking import refresh

        if args.interval < 10:
            raise CoverageError("Use a refresh interval of at least 10 seconds.")
        first = True
        while True:
            try:
                report = refresh(
                    args.source,
                    args.profile,
                    changed_only=not first,
                    suite_image=args.suite_image,
                    suite_kind=args.suite_kind,
                    **{
                        k: getattr(args, k)
                        for k in ("node", "ruff", "bandit", "vulture")
                    },
                )
                if report:
                    print(json.dumps(report), flush=True)
                first = False
                if not args.watch:
                    return {"eligible": 0, "blocked": 1, "incomplete": 2}[
                        report["decision"]
                    ]
            except (CoverageError, OSError, ValueError, sqlite3.Error) as exc:
                if not args.watch:
                    raise
                print("Refresh failed:", exc, file=sys.stderr, flush=True)
            time.sleep(args.interval)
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
        if args.action == "keploy":
            from integrations import attach_keploy
            from review import read_evidence

            imported = attach_keploy(r, read_evidence(args.junit), args.snapshot)
            save(imported, None)
            print(json.dumps(imported, indent=2))
            return {"eligible": 0, "blocked": 1, "incomplete": 2}[imported["decision"]]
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
        elif args.format == "simplicity":
            from integrations import simplicity_prompt

            print(simplicity_prompt(r))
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
