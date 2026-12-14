"""Local SQLite snapshots; never overwrite a destination."""
from contextlib import closing
from pathlib import Path
import os
import sqlite3
import tempfile
import time


def backup_database(source: Path, destination: Path) -> None:
    source = source.resolve(strict=True)
    destination = destination.absolute()
    if not source.is_file():
        raise ValueError("Source must be a database file")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Backup destination already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".bebox-backup-", dir=destination.parent)
    os.close(fd)
    temporary = Path(name)
    deadline = time.monotonic() + 30

    def progress(status, remaining, total):
        if time.monotonic() > deadline:
            raise TimeoutError("Database backup exceeded 30 seconds")

    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5)) as original:
            with closing(sqlite3.connect(temporary)) as copy:
                original.backup(copy, pages=128, progress=progress, sleep=0.1)
                if copy.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise ValueError("Backup integrity check failed")
        with temporary.open("r+b") as handle:
            os.fsync(handle.fileno())
        # Atomic no-clobber publication on filesystems supporting hard links.
        # Fail safely instead of overwriting or publishing an incomplete backup.
        os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
