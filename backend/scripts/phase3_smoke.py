"""Phase 3 冒烟：会话 CRUD + 消息列表（不调用 LLM，快速）。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.main import app


def main() -> None:
    with TestClient(app) as client:
        r = client.post("/api/sessions", json={"title": "冒烟会话"})
        assert r.status_code == 200, r.text
        sid = r.json()["id"]
        assert r.json()["title"] == "冒烟会话"

        r2 = client.get("/api/sessions")
        assert r2.status_code == 200
        assert any(x["id"] == sid for x in r2.json()["items"])

        r3 = client.get(f"/api/sessions/{sid}/messages")
        assert r3.status_code == 200
        assert r3.json()["items"] == []

        r4 = client.put(f"/api/sessions/{sid}", json={"title": "改名"})
        assert r4.status_code == 200
        assert r4.json()["title"] == "改名"

        r5 = client.delete(f"/api/sessions/{sid}")
        assert r5.status_code == 204

        r6 = client.get(f"/api/sessions/{sid}/messages")
        assert r6.status_code == 404

    print("ok phase3_smoke sessions+messages")


if __name__ == "__main__":
    main()
