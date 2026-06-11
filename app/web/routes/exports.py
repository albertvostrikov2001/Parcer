"""Export history and download routes."""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import exports as exports_repo
from app.db.session import get_session
from app.utils.files import human_size
from app.web.deps import CurrentUser, templates

router = APIRouter()


@router.get("/exports", response_class=HTMLResponse)
async def exports_page(
    request: Request,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    items = await exports_repo.list_exports(session, limit=200)
    rows = [
        {
            "export": e,
            "exists": os.path.exists(e.file_path),
            "size": human_size(e.file_size),
            "name": os.path.basename(e.file_path),
        }
        for e in items
    ]
    return templates.TemplateResponse(
        request,
        "exports.html",
        {"user": user, "exports": rows, "active": "exports"},
    )


@router.get("/exports/{export_id}/download")
async def download_export(
    export_id: int,
    user: str = CurrentUser,
    session: AsyncSession = Depends(get_session),
):
    export = await exports_repo.get_export(session, export_id)
    if export is None or not os.path.exists(export.file_path):
        return RedirectResponse(url="/exports", status_code=303)
    return FileResponse(
        export.file_path,
        filename=os.path.basename(export.file_path),
        media_type="application/octet-stream",
    )
