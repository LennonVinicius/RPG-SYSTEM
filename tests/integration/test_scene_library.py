from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app

BASE = "/api/v1/director"


def client(settings):
    return TestClient(create_app(settings), base_url="http://localhost", client=("127.0.0.1", 12345))


def headers(token):
    return {"Authorization": "Bearer " + token}


def setup(tmp_path):
    s = Settings(tmp_path / "scenes.sqlite3")
    upgrade_database(s)
    return s


def test_catalog_crud_duplicate_and_restart(tmp_path):
    settings = setup(tmp_path)
    with client(settings) as c:
        session = c.post(BASE + "/sessions", json={}).json()
        auth = headers(session["master_token"])
        seeds = c.get(BASE + "/scenes", headers=auth).json()
        assert len(seeds) == 12
        body = {"name": "Padaria experimental", "region": "Reino Doce", "kind": "shop", "npc": "Padeiro", "items": ["Pão · 3"]}
        created = c.post(BASE + "/scenes", headers=auth, json=body)
        assert created.status_code == 201
        scene = created.json()
        path = BASE + "/scenes/" + scene["id"]
        copied = c.post(path + "/duplicate", headers=auth).json()
        assert copied["id"] != scene["id"] and copied["items"] == scene["items"]
        body.update(name="Padaria reformada", revision=1, items=["Cookie · 2"])
        assert c.put(path, headers=auth, json=body).json()["revision"] == 2
        assert c.put(path, headers=auth, json=body).status_code == 409
        assert c.delete(BASE + "/sessions/current", headers=auth).status_code == 200
    with client(settings) as c:
        new = c.post(BASE + "/sessions", json={}).json()
        rows = {r["id"]: r for r in c.get(BASE + "/scenes", headers=headers(new["master_token"])).json()}
        assert rows[scene["id"]]["name"] == "Padaria reformada"
        assert rows[copied["id"]]["items"] == ["Pão · 3"]


def test_publication_is_frozen_and_independent(tmp_path):
    with client(setup(tmp_path)) as c:
        session = c.post(BASE + "/sessions", json={}).json()
        auth = headers(session["master_token"])
        path = BASE + "/scenes/bakery"
        pub = {"revision": 1, "targets": ["tv"], "kind": "shop"}
        assert c.post(path + "/publish", headers=auth, json=pub).status_code == 200
        def view(target):
            return c.get(BASE + "/display/" + target, headers=headers(session["viewers"][target])).json()
        original = view("tv")
        assert original["snapshot"]["content"]["npc"] == "Biscoitão"
        assert original["snapshot"]["content"]["items"] == ["Pão · 3", "Cookie · 2"]
        assert c.put(path, headers=auth, json={"name": "Nova padaria", "region": "Reino Doce", "revision": 1}).status_code == 200
        assert view("tv") == original
        assert c.post(path + "/publish", headers=auth, json=pub).status_code == 409
        assert c.post(path + "/publish", headers=auth, json={"revision": 2, "targets": ["projector"], "kind": "map"}).status_code == 200
        assert view("tv") == original
        assert view("projector")["snapshot"]["content"] == {"name": "Nova padaria", "npc": "", "items": []}
        assert view("projector")["snapshot"]["line"] == ""


def test_catalog_permissions_validation_and_pages(tmp_path):
    with client(setup(tmp_path)) as c:
        session = c.post(BASE + "/sessions", json={}).json()
        auth = headers(session["master_token"])
        viewer = headers(session["viewers"]["tv"])
        assert c.get(BASE + "/scenes", headers=viewer).status_code == 401
        assert c.post(BASE + "/scenes", headers=viewer, json={"name": "X", "region": "Y"}).status_code == 401
        assert c.post(BASE + "/scenes", headers=auth, json={"name": " ", "region": "Y"}).status_code == 422
        assert c.post(BASE + "/scenes", headers=auth, json={"name": "X", "region": "Y", "secret": "hidden"}).status_code == 422
        assert c.post(BASE + "/scenes/missing/duplicate", headers=auth).status_code == 404
        assert c.get("/studio/scenes").status_code == 200
        assert c.get("/live/assets/scenes.js").status_code == 200
        assert c.get(BASE + "/scenes", headers={**auth, "Host": "evil.example"}).status_code == 403
