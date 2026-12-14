from fastapi.testclient import TestClient
from sqlalchemy import text
from backend.core.config import Settings
from backend.core.database import make_engine, upgrade_database
from backend.main import create_app


def test_missing_database_is_not_ready(tmp_path):
    settings = Settings(tmp_path / "missing" / "bebox.sqlite3")
    with TestClient(create_app(settings)) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
    assert not settings.database.exists()


def test_migration_and_restart_preserve_data(tmp_path):
    settings = Settings(tmp_path / "data" / "bebox.sqlite3")
    upgrade_database(settings)
    with TestClient(create_app(settings)) as client:
        assert client.get("/health/ready").json() == {"status": "ready"}
        with client.app.state.engine.begin() as connection:
            connection.execute(text("INSERT INTO app_metadata VALUES ('test', 'saved')"))
    upgrade_database(settings)
    with TestClient(create_app(settings)) as client:
        assert client.get("/health/ready").status_code == 200
        with client.app.state.engine.connect() as connection:
            assert connection.execute(text("SELECT value FROM app_metadata WHERE key='test'")).scalar_one() == "saved"


def test_sqlite_foreign_keys_enabled(tmp_path):
    engine = make_engine(Settings(tmp_path / "test.sqlite3"))
    try:
        with engine.connect() as connection:
            assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
    finally:
        engine.dispose()


def test_invalid_database_has_generic_error(tmp_path):
    path = tmp_path / "bad.sqlite3"
    path.write_text("not a database")
    with TestClient(create_app(Settings(path))) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "not_ready"}
