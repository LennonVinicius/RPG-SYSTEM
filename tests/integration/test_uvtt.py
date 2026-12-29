import base64
import io
import json
from PIL import Image
from backend.core.config import Settings
from backend.core.database import upgrade_database
from test_world_clock import client, BASE

PATH = BASE + "/workbench"


def fixture():
    buf = io.BytesIO()
    Image.new("RGB", (1000, 800), "darkgreen").save(buf, "PNG")
    image = buf.getvalue()
    def pt(x, y): return {"x": x, "y": y}
    return {"format": 0.3, "resolution": {"map_origin": pt(2, 3), "map_size": pt(10, 8), "pixels_per_grid": 100},
            "line_of_sight": [[pt(7, 3), pt(7, 11)]],
            "objects_line_of_sight": [[pt(3, 4), pt(4, 4)]],
            "portals": [{"position": pt(7, 7), "bounds": [pt(7, 6), pt(7, 8)], "closed": True, "freestanding": False}],
            "environment": {"baked_lighting": True}, "lights": [{"position": pt(4, 5), "range": 3, "intensity": .8, "color": "ffffffff", "shadows": True}],
            "image": base64.b64encode(image).decode()}, image


def test_private_import_preserves_image_and_coordinates(tmp_path):
    settings = Settings(tmp_path / "uvtt.sqlite")
    upgrade_database(settings)
    data, image = fixture()
    with client(settings) as c:
        keys = c.post(BASE + "/sessions", json={}).json()
        h = {"Authorization": "Bearer " + keys["master_token"]}
        v = {"Authorization": "Bearer " + keys["viewers"]["projector"]}
        assert c.post(PATH + "/uvtt", json=data).status_code == 401
        assert c.post(PATH + "/uvtt", json=data, headers=v).status_code == 401
        assert c.post(PATH + "/uvtt", json=data, headers=h | {"Origin": "https://other.invalid"}).status_code == 403
        result = c.post(PATH + "/uvtt", json=data, headers=h)
        assert result.status_code == 201, result.text
        value = result.json()
        assert c.get(value["url"]).content == image
        assert value["uvtt"]["walls"] == [{"a": {"x": .5, "y": 0}, "b": {"x": .5, "y": 1}}]
        assert value["uvtt"]["portals"][0]["position"] == {"x": .5, "y": .5}
        assert value["uvtt"]["columns"] == 10 and value["uvtt"]["rows"] == 8
        assert value["uvtt"]["bakedLighting"] and value["uvtt"]["lights"][0]["position"] == {"x": .2, "y": .25}
        for invalid in ({}, data | {"image": "garbage"}, data | {"resolution": data["resolution"] | {"pixels_per_grid": 99}}, data | {"line_of_sight": [[{"x": 900, "y": 3}, {"x": 8, "y": 4}]]}):
            assert c.post(PATH + "/uvtt", json=invalid, headers=h).status_code == 422
        assert c.post(PATH + "/uvtt", content=b'{"format":NaN}', headers=h).status_code == 422
        assert len(list((tmp_path / "uvtt.sqlite.maps").iterdir())) == 1
