from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

base = Path(__file__).resolve().parent
with ZipFile(base / "Benchslip.pyz", "w") as archive:
    for file in sorted((base / "app").rglob("*")):
        if not file.is_file() or "__pycache__" in file.parts:
            continue
        archive.writestr(
            ZipInfo(file.relative_to(base / "app").as_posix()), file.read_bytes(), compress_type=ZIP_DEFLATED
        )
