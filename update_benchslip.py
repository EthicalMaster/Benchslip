"""Update the current Benchslip installation from GitHub or a full Git bundle."""

import argparse
import subprocess
import sys
from pathlib import Path

UPSTREAM = "https://github.com/EthicalMaster/Benchslip.git"


def git(*args, check=True):
    return subprocess.run(["git", *args], check=check, capture_output=True, text=True)


def update(source):
    root = Path.cwd()
    if not all((root / f).is_file() for f in ("Benchslip.pyz", "Start-Benchslip.cmd")):
        raise ValueError("Open the folder containing Start-Benchslip.cmd and retry.")
    existing = git("rev-parse", "--show-toplevel", check=False)
    if (
        existing.returncode == 0
        and Path(existing.stdout.strip()).resolve() != root.resolve()
    ):
        raise ValueError("This folder belongs to another Git checkout.")
    if existing.returncode:
        git("init", "-b", "main")
    git("fetch", "--no-tags", "--", source, "refs/heads/main")
    target = git("rev-parse", "FETCH_HEAD").stdout.strip()
    ancestors = git("rev-list", "--first-parent", target).stdout.splitlines()
    if "78485ce98f9501ba71169207d4ec511a3c7ebad3" not in ancestors:
        raise ValueError(
            "The update does not descend from the published Benchslip release."
        )
    head = git("rev-parse", "--verify", "HEAD", check=False)
    if head.returncode:
        if git("ls-files").stdout:
            raise ValueError(
                "The existing repository has staged files. Finish that work before updating."
            )
        package = git("hash-object", "Benchslip.pyz").stdout.strip()
        for commit in ancestors:
            blob = git("rev-parse", "--verify", commit + ":Benchslip.pyz", check=False)
            if blob.returncode == 0 and blob.stdout.strip() == package:
                git("reset", "--mixed", commit)
                break
        else:
            raise ValueError(
                "Installed package is unknown. Existing files are preserved."
            )
    elif git("merge-base", "--is-ancestor", "HEAD", target, check=False).returncode:
        old_tree = git("rev-parse", "HEAD^{tree}").stdout.strip()
        match = next(
            (
                c
                for c in ancestors
                if git("rev-parse", c + "^{tree}").stdout.strip() == old_tree
            ),
            None,
        )
        if match is None:
            raise ValueError(
                "Local history has diverged. Existing commits are preserved."
            )
        git("switch", "-c", "benchslip-updates", match)
    if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        raise ValueError(
            "Local tracked files differ. Review git status before updating."
        )
    # Git refuses an untracked-file collision. Explicitly protect ignored files too.
    git("merge", "--ff-only", "--no-overwrite-ignore", target)
    print("Benchslip is current at " + target[:10] + ". Open Start-Benchslip.cmd.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        update(str(args.bundle.resolve(strict=True)) if args.bundle else UPSTREAM)
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.stderr.strip() or "Git could not complete the update.")
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
