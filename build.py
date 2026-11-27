from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

base = Path(__file__).resolve().parent
with ZipFile(base / "Benchslip.pyz", "w") as archive:
    for file in sorted((base / "app").glob("*.py")):
        archive.writestr(
            ZipInfo(file.name), file.read_bytes(), compress_type=ZIP_DEFLATED
        )
