"""Reject network drives and Windows reparse points before opening child paths."""

import os
from pathlib import Path


def local_path(value):
    path = Path(os.path.abspath(value))
    if os.name != "nt":
        return path
    import ctypes

    if path.drive.startswith("\\\\") or ctypes.windll.kernel32.GetDriveTypeW(
        path.anchor
    ) not in (2, 3, 6):
        raise ValueError("Choose a local disk.")
    for item in (*reversed(path.parents), path):
        try:
            attributes = item.lstat().st_file_attributes
        except FileNotFoundError:
            break
        if attributes & 1024:
            raise ValueError("Choose a path without reparse points.")
    return path
