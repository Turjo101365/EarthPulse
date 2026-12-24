"""The web pages."""

import os

from fastapi import APIRouter
from fastapi.responses import FileResponse

from ..core.paths import FRONTEND_DIR

router = APIRouter()


@router.api_route("/", methods=["GET", "HEAD"])
async def serve_index():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Frontend not found, please check frontend/index.html"}


@router.api_route("/impact", methods=["GET", "HEAD"])
@router.api_route("/analytics", methods=["GET", "HEAD"])
async def serve_impact_page():
    page_path = os.path.join(FRONTEND_DIR, "impact.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@router.api_route("/architecture", methods=["GET", "HEAD"])
async def serve_architecture_page():
    page_path = os.path.join(FRONTEND_DIR, "architecture.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@router.api_route("/rl", methods=["GET", "HEAD"])
async def serve_rl_page():
    page_path = os.path.join(FRONTEND_DIR, "rl.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@router.api_route("/grafana", methods=["GET", "HEAD"])
async def serve_grafana_page():
    # The Grafana Ops page was retired; send old links to the Response AI page.
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/#rl")


@router.api_route("/langsmith", methods=["GET", "HEAD"])
async def serve_langsmith_page():
    page_path = os.path.join(FRONTEND_DIR, "langsmith.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
