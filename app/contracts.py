"""Offline checks for published OpenAPI JSON and npm lockfile root declarations."""

import json
from pathlib import PurePosixPath


def verify(files, add):
    for path, data in files.items():
        name = PurePosixPath(path).name
        if name not in {"openapi.json", "swagger.json", "package-lock.json"}:
            continue
        try:
            doc = json.loads(data)
            if not isinstance(doc, dict):
                raise ValueError
        except (ValueError, UnicodeError, RecursionError):
            add(
                "JSON manifest",
                "fail",
                "Expected a JSON object.",
                path,
                rule="json-object",
            )
            continue
        if name == "package-lock.json":
            pkg = str(PurePosixPath(path).with_name("package.json"))
            if pkg not in files:
                add("npm lockfile", "skip", "No sibling package.json to compare.", path)
                continue
            try:
                declarations = json.loads(files[pkg])
                root = doc.get("packages", {}).get("")
                if (
                    doc.get("lockfileVersion") not in (2, 3)
                    or not isinstance(root, dict)
                    or not isinstance(declarations, dict)
                ):
                    raise ValueError
            except (ValueError, UnicodeError, AttributeError, RecursionError):
                add(
                    "npm lockfile",
                    "skip",
                    "Expected v2/v3 root package metadata and a readable manifest.",
                    path,
                )
                continue
            fields = (
                "dependencies",
                "devDependencies",
                "optionalDependencies",
                "peerDependencies",
            )
            mismatched = [
                key for key in fields if declarations.get(key, {}) != root.get(key, {})
            ]
            add(
                "npm lockfile",
                "fail" if mismatched else "pass",
                "Root declarations differ: " + ", ".join(mismatched)
                if mismatched
                else "Root dependency declarations agree.",
                path,
                rule="root-declarations",
            )
            continue
        version = doc.get("openapi")
        if not isinstance(version, str) or not version.startswith(("3.0.", "3.1.")):
            add(
                "OpenAPI structure",
                "skip",
                "This check supports OpenAPI 3.0 and 3.1 JSON.",
                path,
            )
            continue
        paths = doc.get("paths")
        if paths is None and version.startswith("3.1."):
            add("OpenAPI structure", "skip", "No paths section to check.", path)
            continue
        if not isinstance(paths, dict):
            add(
                "OpenAPI structure",
                "fail",
                "Expected a paths object.",
                path,
                rule="paths-object",
            )
            continue
        ids = set()
        problems = []
        methods = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
        count = 0
        for route, item in paths.items():
            if route.startswith("x-"):
                continue
            if not route.startswith("/") or not isinstance(item, dict):
                problems.append("Invalid path entry: " + route)
                continue
            for verb in methods.intersection(item):
                operation = item[verb]
                count += 1
                if not isinstance(operation, dict):
                    problems.append(verb.upper() + " " + route + " must be an object.")
                    continue
                if "operationId" in operation:
                    key = operation["operationId"]
                    if not isinstance(key, str) or key in ids:
                        problems.append(
                            "Invalid or duplicate operationId at "
                            + verb.upper()
                            + " "
                            + route
                        )
                    else:
                        ids.add(key)
        if problems:
            add(
                "OpenAPI structure",
                "fail",
                problems[0][:240],
                path,
                rule="path-operations",
            )
        else:
            add(
                "OpenAPI structure",
                "pass" if count else "skip",
                f"{count} inline operations checked for path shape and unique operation IDs.",
                path,
            )
