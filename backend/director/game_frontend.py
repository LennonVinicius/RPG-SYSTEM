"""Serve the built local RPG shell without adding a new persistence layer."""
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse

router = APIRouter()
DIST = Path(__file__).resolve().parents[2] / "frontend" / "game" / "dist"


def built() -> bool:
    return (DIST / "index.html").is_file()


@router.get("/game", include_in_schema=False)
def game_redirect():
    return RedirectResponse("/game/")


@router.get("/game/{path:path}", include_in_schema=False)
def game(path: str):
    if not built():
        raise HTTPException(503, "Frontend não compilado. Execute npm ci e npm run build em frontend/game.")
    # Serve files only within the generated bundle; use SPA fallback exclusively
    # for known navigation prefixes, never arbitrary filesystem paths.
    if path.startswith(("assets/", "art/")):
        candidate = (DIST / path).resolve()
        if not candidate.is_relative_to((DIST / path.split('/')[0]).resolve()) or not candidate.is_file():
            raise HTTPException(404)
        return FileResponse(candidate, headers={"Cache-Control": "no-cache", "Referrer-Policy": "no-referrer"})
    if path and path.split("/", 1)[0] not in {"play", "campaigns", "library", "settings", "session"}:
        raise HTTPException(404)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
