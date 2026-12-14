from fastapi.testclient import TestClient
from backend.main import create_app


def test_demo_pages_and_assets():
    with TestClient(create_app()) as client:
        for route in ["/demo/master", "/demo/display/tv", "/demo/display/projector", "/demo/view/map", "/demo/view/shop", "/demo/view/scene"]:
            response = client.get(route)
            assert response.status_code == 200
            assert "Bebox RPG" in response.text
        assert client.get("/demo/assets/app.js").status_code == 200
        assert client.get("/demo/assets/style.css").status_code == 200


def test_demo_rejects_unknown_routes():
    with TestClient(create_app()) as client:
        for route in ["/demo/display/private", "/demo/view/secret", "/demo/assets/config.py"]:
            assert client.get(route).status_code == 404
