"""Universal VTT interchange: normalize grid coordinates to the exported image."""
import base64
import binascii
import io
import json
import math
from PIL import Image, UnidentifiedImageError

MAX_IMAGE = 64 * 1024 * 1024
MAX_INPUT = 90 * 1024 * 1024
MAX_PIXELS = 100_000_000


def parse_uvtt(raw: bytes):
    """Return verified original bytes, extension, dimensions and private geometry."""
    def number(value):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("Coordenada inválida")
        return float(value)

    def xy(value):
        return number(value["x"]), number(value["y"])

    def rows(value, limit):
        if not isinstance(value, list) or len(value) > limit:
            raise ValueError("Geometria acima do limite")
        return value

    try:
        data = json.loads(raw)
        version = number(data["format"])
        if not 0 < version <= 1.0:
            raise ValueError("Versão Universal VTT não suportada")
        resolution = data["resolution"]
        ox, oy = xy(resolution["map_origin"])
        columns, rows_count = xy(resolution["map_size"])
        ppg = number(resolution["pixels_per_grid"])
        if not 1 <= columns <= 500 or not 1 <= rows_count <= 500 or not 1 <= ppg <= 16384:
            raise ValueError("Dimensões da grade inválidas")
        encoded = data["image"]
        if not isinstance(encoded, str) or len(encoded) > (MAX_IMAGE * 4 // 3 + 4):
            raise ValueError("Imagem incorporada acima de 64 MB")
        image = base64.b64decode(encoded, validate=True)
        if len(image) > MAX_IMAGE:
            raise ValueError("Imagem incorporada acima de 64 MB")
        with Image.open(io.BytesIO(image)) as im:
            ext = {"PNG": "png", "WEBP": "webp", "JPEG": "jpg"}.get(im.format)
            width, height = im.size
            if not ext or max(width, height) > 16384 or width * height > MAX_PIXELS or getattr(im, "is_animated", False):
                raise ValueError("Imagem estática inválida ou acima do limite")
            im.verify()
        # Do not silently stretch misaligned geometry or bake crop margins into the grid.
        if abs(width - columns * ppg) > 2 or abs(height - rows_count * ppg) > 2:
            raise ValueError("Imagem e grade não coincidem. Exporte novamente sem margens.")
        def point(value):
            x, y = xy(value)
            x, y = (x - ox) / columns, (y - oy) / rows_count
            if not -.001 <= x <= 1.001 or not -.001 <= y <= 1.001:
                raise ValueError("Geometria fora do mapa. Exporte sem recorte adicional.")
            return {"x": round(max(0, min(1, x)), 7), "y": round(max(0, min(1, y)), 7)}

        def polylines(key):
            result = []
            for line in rows(data.get(key, []), 12000):
                pts = [point(p) for p in rows(line, 1024)]
                result.extend([{"a": a, "b": b} for a, b in zip(pts, pts[1:]) if a != b])
                if len(result) > 12000:
                    raise ValueError("Geometria acima do limite")
            return result

        walls = polylines("line_of_sight")
        objects = polylines("objects_line_of_sight")
        portals = []
        for i, portal in enumerate(rows(data.get("portals", []), 512)):
            bounds = rows(portal["bounds"], 2)
            if len(bounds) != 2 or type(portal["closed"]) is not bool:
                raise ValueError("Passagem inválida")
            a, b = map(point, bounds)
            if a == b:
                raise ValueError("Passagem sem comprimento")
            portals.append({"id": str(i + 1), "a": a, "b": b, "position": point(portal["position"]),
                            "closed": portal["closed"], "freestanding": portal.get("freestanding") is True})
        lights = []
        for light in rows(data.get("lights", []), 512):
            color = light.get("color", "ffffffff")
            if not isinstance(color, str) or len(color.removeprefix("#")) not in (6, 8) or any(c not in "0123456789abcdefABCDEF" for c in color.removeprefix("#")):
                raise ValueError("Cor de luz inválida")
            reach = number(light["range"])
            intensity = number(light.get("intensity", 1))
            if not 0 <= reach <= 500 or not 0 <= intensity <= 100:
                raise ValueError("Luz inválida")
            lights.append({"position": point(light["position"]), "range": reach, "color": color, "intensity": intensity, "shadows": light.get("shadows") is True})
        meta = {"columns": columns, "rows": rows_count, "pixelsPerGrid": ppg, "walls": walls, "objects": objects,
                "portals": portals, "lights": lights, "bakedLighting": data.get("environment", {}).get("baked_lighting") is True}
        return image, ext, width, height, meta
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError, OverflowError, RecursionError, binascii.Error,
            UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Arquivo Universal VTT inválido ou incompatível") from exc
