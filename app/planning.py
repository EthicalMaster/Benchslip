import json
from collections import Counter
from pathlib import Path

from engine import MARKERS, SUFFIX, CoverageError, snapshot
from local_paths import local_path


def plan(root):
    root = local_path(root)
    if not root.is_dir():
        raise CoverageError("Select an existing project directory.")
    files = snapshot(root.resolve())
    counts = Counter(
        Path(p).suffix.lower() for p in files if Path(p).suffix.lower() in SUFFIX
    )
    stacks = set()
    if ".py" in counts:
        stacks.add("Python")
    if counts.keys() & {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx"}:
        stacks.add("JavaScript / TypeScript")
    warnings = []
    for path, data in files.items():
        name = Path(path).name
        if name in {"Dockerfile", "compose.yaml", "docker-compose.yml"}:
            stacks.add("Docker")
        if name == "package.json":
            try:
                pkg = json.loads(data)
                deps = set(pkg.get("dependencies", {})) | set(
                    pkg.get("devDependencies", {})
                )
                for key, label in (
                    ("next", "Next.js"),
                    ("react", "React"),
                    ("vite", "Vite"),
                ):
                    if key in deps:
                        stacks.add(label)
            except (TypeError, AttributeError, ValueError, RecursionError):
                warnings.append("Invalid package metadata: " + path)
        if name == "requirements.txt" and any(
            line.lower().split(b"==")[0].strip() == b"fastapi"
            for line in data.splitlines()
        ):
            stacks.add("FastAPI")
    return {
        "stacks": sorted(stacks),
        "sources": dict(counts),
        "markers": [p for p in files if Path(p).name in MARKERS],
        "warnings": warnings,
        "permissions": "Read-only source snapshot. No project scripts, installs, network or model calls.",
        "quick": "Python compile-only and/or Node syntax on plain JavaScript. JSX/TS and Docker remain incomplete.",
        "standard": "Quick plus Ruff, Bandit and Vulture for Python. Supply approved executable paths.",
        "release": "Standard plus required functional, dependency/security, deployment and owner evidence.",
    }
