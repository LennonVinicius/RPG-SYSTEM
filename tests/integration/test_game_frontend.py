from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.director import game_frontend
from test_world_clock import client


def test_game_shell_and_files(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<h1>Bebox test shell</h1>")
    (dist / "art").mkdir()
    (dist / "art" / "sample.webp").write_bytes(b"sample")
    monkeypatch.setattr(game_frontend, "DIST", dist)
    settings = Settings(tmp_path / "game.db")
    upgrade_database(settings)
    with client(settings) as c:
        assert c.get("/", follow_redirects=False).headers["location"] == "/game/"
        for route in ("/game/", "/game/play", "/game/campaigns/test/heroes", "/game/session/test/map", "/game/session/test/presentation"):
            assert c.get(route).text == "<h1>Bebox test shell</h1>"
        assert c.get("/game/art/sample.webp").content == b"sample"
        assert c.get("/game/art/missing.webp").status_code == 404
        assert c.get("/game/unknown").status_code == 404
        assert c.get("/operator/desk").status_code == 200
        assert c.get("/live/assets/desk-game.css").status_code == 200
        assert c.get("/health/live").json() == {"status": "ok"}


def test_missing_build_preserves_real_operator(tmp_path, monkeypatch):
    monkeypatch.setattr(game_frontend, "DIST", tmp_path / "missing")
    settings = Settings(tmp_path / "game.db")
    upgrade_database(settings)
    with client(settings) as c:
        assert c.get("/", follow_redirects=False).headers["location"] == "/operator/desk"
        assert c.get("/game/").status_code == 503
