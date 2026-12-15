"""Synthetic, browser-local UX preview; never connects to campaign data."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from pathlib import Path

router = APIRouter(prefix="/demo", include_in_schema=False)
ROOT = Path(__file__).resolve().parents[2] / "frontend" / "demo"
VIEWS = {"map", "shop", "scene", "dialogue", "combat", "document", "blank"}


def page():
    return FileResponse(ROOT / "index.html", headers={"Cache-Control": "no-store"})


@router.get("")
def home():
    return RedirectResponse("/demo/master")


@router.get("/master")
def master():
    return page()


@router.get("/display/{target}")
def display(target: str):
    if target not in {"tv", "projector"}:
        raise HTTPException(404)
    return page()


@router.get("/view/{kind}")
def view(kind: str):
    if kind not in VIEWS:
        raise HTTPException(404)
    return page()


@router.get("/assets/{name}")
def asset(name: str):
    if name not in {"app.js", "style.css"}:
        raise HTTPException(404)
    return FileResponse(ROOT / name, headers={"Cache-Control": "no-store"})
