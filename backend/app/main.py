"""FastAPI 应用入口：注册中间件、健康检查与路由。"""

from __future__ import annotations

import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, session
from app.config import get_settings
from app.db import session_store
from app.db.business_db import ensure_business_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_business_database()
    await session_store.init_session_database()
    yield


settings = get_settings()

app = FastAPI(
    title="ChatBI Backend",
    description="ChatBI 智能数据分析助手后端 API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(session.router)
app.include_router(chat.router)


@app.get("/api/health", tags=["system"])
async def health_check() -> dict:
    """健康检查接口，前端和运维探活使用。"""
    s = get_settings()
    db_path = s.business_db_abspath.resolve()
    tables: list[str] = []
    if db_path.is_file():
        conn = sqlite3.connect(str(db_path))
        try:
            tables = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY 1"
                )
            ]
        finally:
            conn.close()
    return {
        "status": "ok",
        "service": "chatbi-backend",
        "version": app.version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "business_db_path": s.business_db_path,
        "business_db_resolved": str(db_path),
        "business_db_tables": tables,
        "os_env_business_db_path": os.environ.get("BUSINESS_DB_PATH"),
    }


@app.get("/", tags=["system"])
async def root() -> dict:
    return {
        "message": "ChatBI Backend is running.",
        "docs": "/docs",
        "health": "/api/health",
    }
