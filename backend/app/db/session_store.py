"""会话与消息的异步 SQLite 持久化。"""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

import aiosqlite

from app.config import get_settings


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@asynccontextmanager
async def _session_db() -> AsyncIterator[aiosqlite.Connection]:
    settings = get_settings()
    settings.session_db_abspath.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(str(settings.session_db_abspath)) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        db.row_factory = aiosqlite.Row
        yield db


async def init_session_database() -> None:
    async with _session_db() as db:
        await db.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                chart_config TEXT,
                sql_query TEXT,
                query_result TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_messages_session_created
            ON messages (session_id, created_at);
            """
        )
        # 历史库升级：为旧 messages 表补齐 reasoning / agent_steps 列。
        cur = await db.execute("PRAGMA table_info(messages)")
        cols = {row[1] for row in await cur.fetchall()}
        if "reasoning" not in cols:
            await db.execute("ALTER TABLE messages ADD COLUMN reasoning TEXT")
        if "agent_steps" not in cols:
            await db.execute("ALTER TABLE messages ADD COLUMN agent_steps TEXT")
        await db.commit()


async def create_session(title: Optional[str] = None) -> dict[str, Any]:
    sid = str(uuid.uuid4())
    now = _utc_now_iso()
    t = title.strip() if title else "新会话"
    if not t:
        t = "新会话"
    async with _session_db() as db:
        await db.execute(
            "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?,?,?,?)",
            (sid, t, now, now),
        )
        await db.commit()
    return {"id": sid, "title": t, "created_at": now, "updated_at": now}


async def list_sessions() -> list[dict[str, Any]]:
    async with _session_db() as db:
        cur = await db.execute(
            "SELECT id, title, created_at, updated_at FROM sessions ORDER BY updated_at DESC"
        )
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_session(session_id: str) -> Optional[dict[str, Any]]:
    async with _session_db() as db:
        cur = await db.execute(
            "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ?",
            (session_id,),
        )
        row = await cur.fetchone()
    return dict(row) if row else None


async def update_session_title(session_id: str, title: str) -> Optional[dict[str, Any]]:
    now = _utc_now_iso()
    async with _session_db() as db:
        cur = await db.execute(
            "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
            (title, now, session_id),
        )
        if cur.rowcount == 0:
            await db.rollback()
            return None
        await db.commit()
        cur2 = await db.execute(
            "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ?",
            (session_id,),
        )
        row = await cur2.fetchone()
    return dict(row) if row else None


async def delete_session(session_id: str) -> bool:
    async with _session_db() as db:
        cur = await db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        await db.commit()
        return cur.rowcount > 0


async def add_message(
    session_id: str,
    role: str,
    content: str,
    *,
    sql_query: Optional[str] = None,
    query_result: Any = None,
    chart_config: Optional[dict] = None,
    reasoning: Optional[str] = None,
    agent_steps: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    mid = str(uuid.uuid4())
    now = _utc_now_iso()
    qj = json.dumps(query_result, ensure_ascii=False) if query_result is not None else None
    cj = (
        json.dumps(chart_config, ensure_ascii=False, default=str)
        if chart_config is not None
        else None
    )
    sj = (
        json.dumps(agent_steps, ensure_ascii=False, default=str)
        if agent_steps
        else None
    )
    async with _session_db() as db:
        await db.execute(
            """
            INSERT INTO messages
            (id, session_id, role, content, chart_config, sql_query, query_result,
             reasoning, agent_steps, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)
            """,
            (mid, session_id, role, content, cj, sql_query, qj, reasoning, sj, now),
        )
        await db.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (now, session_id),
        )
        await db.commit()
    return {
        "id": mid,
        "session_id": session_id,
        "role": role,
        "content": content,
        "created_at": now,
        "sql_query": sql_query,
        "query_result": query_result,
        "chart_config": chart_config,
        "reasoning": reasoning,
        "agent_steps": agent_steps,
    }


async def list_messages(
    session_id: str,
    *,
    limit: int = 100,
    before_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 500))
    async with _session_db() as db:
        if before_id:
            cur = await db.execute(
                """
                SELECT m.created_at FROM messages m WHERE m.id = ? AND m.session_id = ?
                """,
                (before_id, session_id),
            )
            anchor = await cur.fetchone()
            if not anchor:
                return []
            anchor_ts = anchor["created_at"]
            cur = await db.execute(
                """
                SELECT id, session_id, role, content, chart_config, sql_query, query_result,
                       reasoning, agent_steps, created_at
                FROM messages
                WHERE session_id = ? AND created_at < ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (session_id, anchor_ts, limit),
            )
        else:
            cur = await db.execute(
                """
                SELECT id, session_id, role, content, chart_config, sql_query, query_result,
                       reasoning, agent_steps, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (session_id, limit),
            )
        rows = await cur.fetchall()

    items: list[dict[str, Any]] = []
    for r in reversed(rows):
        d = dict(r)
        if d.get("chart_config"):
            try:
                d["chart_config"] = json.loads(d["chart_config"])
            except json.JSONDecodeError:
                d["chart_config"] = None
        if d.get("query_result"):
            try:
                d["query_result"] = json.loads(d["query_result"])
            except json.JSONDecodeError:
                pass
        if d.get("agent_steps"):
            try:
                d["agent_steps"] = json.loads(d["agent_steps"])
            except json.JSONDecodeError:
                d["agent_steps"] = None
        items.append(d)
    return items


async def load_recent_messages_for_memory(
    session_id: str,
    max_messages: int,
    *,
    exclude_last: int = 0,
) -> list[dict[str, Any]]:
    """返回按时间正序的最近若干条（仅用于构建 LLM 上下文）。

    exclude_last: 去掉时间轴末尾若干条（例如刚写入的用户消息，避免与本轮 input 重复）。
    """
    max_messages = max(1, min(max_messages, 200))
    exclude_last = max(0, min(exclude_last, 50))
    take = max_messages + exclude_last
    async with _session_db() as db:
        cur = await db.execute(
            """
            SELECT role, content FROM messages
            WHERE session_id = ? AND role IN ('user', 'assistant')
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (session_id, take),
        )
        rows = await cur.fetchall()
    chronological = [dict(r) for r in reversed(rows)]
    if exclude_last and len(chronological) > exclude_last:
        return chronological[:-exclude_last]
    if exclude_last:
        return []
    return chronological
