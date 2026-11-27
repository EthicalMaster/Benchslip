"""Rehearse a ZIP upgrade, a repeated update, and preservation of local edits."""
import io
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    bundle = base / "update.bundle"
    # Name the bundled ref main even when CI checks out a detached commit.
    bare = base / "source.git"
    subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "push", str(bare), "HEAD:refs/heads/main"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "bundle", "create", str(bundle), "refs/heads/main"], cwd=bare, check=True)
    archive = subprocess.check_output(["git","archive","--format=zip","85c63d0"], cwd=root)
    target = base / "existing app"
    zipfile.ZipFile(io.BytesIO(archive)).extractall(target)
    sentinel = target / "my-notes.txt"
    sentinel.write_text("retain")
    command = [sys.executable, str(root / "update_benchslip.py"), str(bundle)]
    subprocess.run(command, cwd=target, check=True)
    assert (target / "Benchslip.pyz").read_bytes() == (root / "Benchslip.pyz").read_bytes()
    subprocess.run(command, cwd=target, check=True)
    assert sentinel.read_text() == "retain"
    readme = target / "README.md"
    readme.write_text("my changes")
    assert subprocess.run(command, cwd=target, capture_output=True).returncode != 0
    assert readme.read_text() == "my changes"
    print("In-place update, repeat run and local edit preservation passed.")
