"""Download the race history database.

Run `python -m briefing.data` once before using the lookups. The database comes
from F1DB (https://github.com/f1db/f1db), licensed CC BY 4.0. The version and
its checksum are pinned so that every run and every test sees the same data.
"""

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

VERSION = "v2026.23.0"
SHA256 = "07ab1ff7725546e0dccb656f374ba4503ec27d66ed4d257d377866a240d993bc"
URL = f"https://github.com/f1db/f1db/releases/download/{VERSION}/f1db-sqlite.zip"

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / f"f1db-{VERSION}.db"


def download(path: Path = DB_PATH) -> Path:
    """Fetch the pinned database unless it is already there."""
    if path.exists():
        return path
    with urllib.request.urlopen(URL, timeout=120) as response:
        archive = response.read()
    digest = hashlib.sha256(archive).hexdigest()
    if digest != SHA256:
        raise RuntimeError(f"Checksum mismatch for {URL}: got {digest}")
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        partial.write_bytes(bundle.read("f1db.db"))
    partial.replace(path)
    return path


if __name__ == "__main__":
    print(download())
