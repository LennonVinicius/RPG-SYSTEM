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


def restore_database(source: Path, destination: Path) -> None:
    """Recover a trusted local backup into a NEW file, with fresh pairing required.

    Never replace the active database or migrate the original. A failed
    validation publishes nothing. The caller chooses the restored file at
    the next startup by setting BEBOX_DATABASE.
    """
    from backend.core.config import Settings
    from backend.core.database import make_engine, schema_ready

    source = source.resolve(strict=True)
    destination = destination.absolute()
    # Existing journal files may belong to another database at this path.
    def assert_unused():
        for candidate in (destination, *(Path(str(destination)+s) for s in ('-wal','-shm','-journal'))):
            if candidate.exists() or candidate.is_symlink():
                raise FileExistsError("Restore destination or sidecar already exists")
    assert_unused()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bebox-restore-", dir=destination.parent) as directory:
        staging = Path(directory) / "restore.sqlite3"
        backup_database(source, staging)
        engine = make_engine(Settings(staging))
        try:
            if not schema_ready(engine):
                raise ValueError("Backup does not match the installed Bebox schema")
        finally:
            engine.dispose()
        with closing(sqlite3.connect(staging, timeout=5)) as copy:
            copy.execute("PRAGMA foreign_keys=ON")
            copy.execute("PRAGMA secure_delete=ON")
            if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Backup integrity check failed")
            if copy.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("Backup has inconsistent references")
            with copy:
                # Campaign sessions are NOT director sessions. Keep the world,
                # pending action, events, combat state and campaign chronology.
                copy.execute("DELETE FROM director_sessions")
                copy.execute("UPDATE world_guided_play SET session_id=NULL,credential_hash=?,revision=revision+1", ("0"*64,))
                if copy.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise ValueError("Restored references are inconsistent")
            # Publish a self-contained database, without WAL sidecars.
            if copy.execute("PRAGMA journal_mode=DELETE").fetchone()[0].lower() != "delete":
                raise ValueError("Could not finalize restored database")
            copy.execute("VACUUM")
            if copy.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("Restored database integrity check failed")
        with staging.open("r+b") as handle:
            os.fsync(handle.fileno())
        assert_unused()
        os.link(staging, destination)
