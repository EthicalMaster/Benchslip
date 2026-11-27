"""Content hashes for change tracking beyond the set of supported parsers."""

import hashlib
import json
import os
import stat
from pathlib import Path, PurePosixPath

from engine import IGNORE, CoverageError

MAX_BYTES = 192 * 1024**2


def visible(parts):
    return not any(
        p.lower() in IGNORE or (p.startswith(".") and p != ".github")
        for p in parts[:-1]
    ) and not (
        parts[-1].lower().startswith(".env")
        or PurePosixPath(parts[-1]).suffix.lower() in {".key", ".pem", ".p12", ".pfx"}
    )


def local_manifest(root, files):
    hashes = {p: hashlib.sha256(data).hexdigest() for p, data in files.items()}
    total = entries = 0

    def fail(error):
        raise error

    for folder, dirs, names in os.walk(root, onerror=fail):
        entries += len(dirs) + len(names)
        if entries > 30000:
            raise CoverageError("Change inventory exceeds the entry limit.")
        dirs[:] = [
            d
            for d in dirs
            if d.lower() not in IGNORE
            and (d == ".github" or not d.startswith("."))
            and not Path(folder, d).is_symlink()
            and not getattr(Path(folder, d).lstat(), "st_file_attributes", 0) & 1024
        ]
        for name in names:
            path = Path(folder, name)
            rel = path.relative_to(root)
            if rel.as_posix() in hashes or not visible(rel.parts):
                continue
            info = path.lstat()
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or getattr(info, "st_file_attributes", 0) & 1024
            ):
                continue
            total += info.st_size
            if total > MAX_BYTES:
                raise CoverageError(
                    "Change inventory exceeds 192 MiB. Select a smaller project folder."
                )
            with path.open("rb") as stream:
                digest = hashlib.sha256()
                remaining = info.st_size
                while remaining:
                    data = stream.read(min(65536, remaining))
                    if not data:
                        raise CoverageError("File changed during inventory. Retry.")
                    digest.update(data)
                    remaining -= len(data)
                if stream.read(1):
                    raise CoverageError("File changed during inventory. Retry.")
            hashes[rel.as_posix()] = digest.hexdigest()
    return hashes


def manifest_digest(files):
    return hashlib.sha256(
        json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
