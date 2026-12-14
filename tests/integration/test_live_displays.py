from fastapi.testclient import TestClient
from sqlalchemy import text
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app

BASE = "/api/v1/director"


def auth(token):
    return {"Authorization": "Bearer " + token}


def new(client):
    r = client.post(BASE + "/sessions", json={})
    assert r.status_code == 201
    return r.json()


def master_client(settings):
    return TestClient(create_app(settings), base_url="http://localhost", client=("127.0.0.1", 12345))


def publish(client, session, targets, **snapshot):
    return client.put(BASE + "/displays", headers=auth(session["master_token"]), json={"targets": targets, "snapshot": snapshot})


def view(client, session, target):
    return client.get(BASE + "/display/" + target, headers=auth(session["viewers"][target]))


def test_independent_persistent_displays(tmp_path):
    settings = Settings(tmp_path / "live.sqlite3")
    upgrade_database(settings)
    with master_client(settings) as client:
        session = new(client)
        assert publish(client, session, ["tv"], scene="bakery", kind="shop", line="Olá!").status_code == 200
        assert publish(client, session, ["projector"], scene="forest", kind="map", line="PRIVATE DRAFT").status_code == 200
    with TestClient(create_app(settings)) as remote:
        tv = view(remote, session, "tv").json()
        projector = view(remote, session, "projector").json()
        assert tv == {"revision": 1, "snapshot": {"scene": "bakery", "kind": "shop", "light": "day", "line": "Olá!"}}
        assert projector["snapshot"]["scene"] == "forest"
        assert projector["snapshot"]["line"] == ""
        assert projector["revision"] == 1


def test_viewer_permissions_and_session_isolation(tmp_path):
    settings = Settings(tmp_path / "live.sqlite3")
    upgrade_database(settings)
    with master_client(settings) as client:
        a, b = new(client), new(client)
        assert publish(client, a, ["tv"], scene="bakery", kind="shop").status_code == 200
        viewer = auth(a["viewers"]["tv"])
        assert client.get(BASE + "/display/projector", headers=viewer).status_code == 401
        assert client.get(BASE + "/displays", headers=viewer).status_code == 401
        assert client.put(BASE + "/displays", headers=viewer, json={"targets": ["tv"], "snapshot": {}}).status_code == 401
        assert client.delete(BASE + "/sessions/current", headers=viewer).status_code == 401
        assert view(client, b, "tv").json()["snapshot"]["kind"] == "blank"
        assert client.get(BASE + "/display/tv").status_code == 401
        with client.app.state.engine.connect() as conn:
            assert conn.execute(text("SELECT master_hash FROM director_sessions WHERE id=:id"), {"id": a["id"]}).scalar_one() != a["master_token"]


def test_atomic_hide_and_revocation(tmp_path):
    settings = Settings(tmp_path / "live.sqlite3")
    upgrade_database(settings)
    with master_client(settings) as client:
        session = new(client)
        assert publish(client, session, ["tv", "projector"], kind="shop", line="Published").status_code == 200
        assert publish(client, session, ["tv", "projector"], kind="blank").status_code == 200
        for t in ("tv", "projector"):
            assert view(client, session, t).json()["snapshot"]["kind"] == "blank"
            assert view(client, session, t).json()["revision"] == 2
        assert client.delete(BASE + "/sessions/current", headers=auth(session["master_token"])).status_code == 200
        assert view(client, session, "tv").status_code == 401
        assert client.get(BASE + "/displays", headers=auth(session["master_token"])).status_code == 401


def test_validation_and_no_private_fields(tmp_path):
    settings = Settings(tmp_path / "live.sqlite3")
    upgrade_database(settings)
    with master_client(settings) as client:
        session = new(client)
        assert publish(client, session, ["tv"], kind="secret").status_code == 422
        assert publish(client, session, ["tv"], private_notes="hidden").status_code == 422
        assert publish(client, session, ["tv", "tv"], kind="shop").status_code == 422
        assert publish(client, session, ["tv"], line="x" * 501).status_code == 422
        assert view(client, session, "tv").json()["revision"] == 0
        assert view(client, session, "tv").headers["cache-control"] == "no-store"


def test_creation_requires_loopback_and_local_origin(tmp_path):
    settings = Settings(tmp_path / "live.sqlite3")
    upgrade_database(settings)
    with TestClient(create_app(settings), base_url="http://localhost", client=("192.168.1.9", 12345)) as remote:
        assert remote.post(BASE + "/sessions", json={}).status_code == 403
    with master_client(settings) as client:
        assert client.post(BASE + "/sessions", json={}, headers={"Host": "evil.example"}).status_code == 403
        assert client.post(BASE + "/sessions", json={}, headers={"Origin": "http://evil.example"}).status_code == 403
        assert client.get("/master").status_code == 200
        assert client.get("/display/tv").status_code == 200
        assert client.get("/live/assets/live.js").status_code == 200


def test_upgrade_keeps_existing_metadata(tmp_path):
    from alembic import command
    from backend.core.database import make_engine, migration_config
    settings = Settings(tmp_path / "old.sqlite3")
    engine = make_engine(settings)
    try:
        with engine.begin() as conn:
            cfg = migration_config()
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "0001_foundation")
            conn.execute(text("INSERT INTO app_metadata VALUES ('old','preserved')"))
        upgrade_database(settings)
        with engine.connect() as conn:
            assert conn.execute(text("SELECT value FROM app_metadata WHERE key='old'")).scalar_one() == "preserved"
    finally:
        engine.dispose()
