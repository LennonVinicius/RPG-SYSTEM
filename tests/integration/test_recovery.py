import sqlite3
from contextlib import closing
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from backend.core.backup import backup_database
from backend.core.config import Settings
from backend.core.database import make_engine, upgrade_database
from backend.main import create_app


def test_migration_ddl_rolls_back(tmp_path):
    engine = make_engine(Settings(tmp_path / "rollback.sqlite3"))
    try:
        with pytest.raises(RuntimeError):
            with engine.begin() as connection:
                connection.execute(text("CREATE TABLE rollback_me (id INTEGER)"))
                raise RuntimeError("abort")
        with engine.connect() as connection:
            assert connection.execute(text("SELECT name FROM sqlite_master WHERE name='rollback_me'")).first() is None
    finally:
        engine.dispose()


def test_ready_rejects_missing_table_with_current_revision(tmp_path):
    settings = Settings(tmp_path / "bebox.sqlite3")
    upgrade_database(settings)
    with closing(sqlite3.connect(settings.database)) as db:
        db.execute("DROP TABLE app_metadata")
        db.commit()
    with TestClient(create_app(settings)) as client:
        assert client.get("/health/ready").status_code == 503


def test_backup_preserves_committed_wal_data_and_can_be_opened(tmp_path):
    source = tmp_path / "source.sqlite3"
    target = tmp_path / "backups" / "saved.sqlite3"
    upgrade_database(Settings(source))
    with closing(sqlite3.connect(source)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        db.execute("INSERT INTO app_metadata VALUES ('campaign', 'saved')")
        db.commit()
        backup_database(source, target)
        db.execute("UPDATE app_metadata SET value='new' WHERE key='campaign'")
        db.commit()
    with TestClient(create_app(Settings(target))) as client:
        assert client.get("/health/ready").status_code == 200
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT value FROM app_metadata").fetchone() == ("saved",)


def test_backup_does_not_overwrite(tmp_path):
    source = tmp_path / "source.sqlite3"
    target = tmp_path / "target.sqlite3"
    upgrade_database(Settings(source))
    target.write_bytes(b"keep me")
    with pytest.raises(FileExistsError):
        backup_database(source, target)
    assert target.read_bytes() == b"keep me"
    with pytest.raises(FileExistsError):
        backup_database(source, source)


def test_invalid_source_leaves_no_backup(tmp_path):
    source = tmp_path / "bad.sqlite3"
    source.write_bytes(b"bad database")
    target = tmp_path / "backup.sqlite3"
    with pytest.raises(sqlite3.DatabaseError):
        backup_database(source, target)
    assert not target.exists()
    assert not list(tmp_path.glob(".bebox-backup-*"))
