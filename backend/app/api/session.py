"""会话与历史消息 REST API。"""

from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Query

from app.db import session_store
from app.models.schemas import (
    MessageOut,
    MessagesListResponse,
    SessionCreate,
    SessionOut,
    SessionsListResponse,
    SessionUpdate,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("", response_model=SessionOut)
async def create_session(
    body: SessionCreate = Body(default_factory=SessionCreate),
) -> SessionOut:
    row = await session_store.create_session(body.title)
    return SessionOut(**row)


@router.get("", response_model=SessionsListResponse)
async def list_sessions_api() -> SessionsListResponse:
    rows = await session_store.list_sessions()
    return SessionsListResponse(items=[SessionOut(**r) for r in rows])


@router.put("/{session_id}", response_model=SessionOut)
async def rename_session(session_id: str, body: SessionUpdate) -> SessionOut:
    row = await session_store.update_session_title(session_id, body.title)
    if not row:
        raise HTTPException(status_code=404, detail="会话不存在")
    return SessionOut(**row)


@router.delete("/{session_id}", status_code=204)
async def delete_session(session_id: str) -> None:
    ok = await session_store.delete_session(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="会话不存在")


@router.get("/{session_id}/messages", response_model=MessagesListResponse)
async def get_messages(
    session_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    before_id: str | None = Query(default=None),
) -> MessagesListResponse:
    sess = await session_store.get_session(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="会话不存在")
    rows = await session_store.list_messages(session_id, limit=limit, before_id=before_id)
    items = [MessageOut.model_validate(r) for r in rows]
    return MessagesListResponse(items=items)
