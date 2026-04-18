"""打印 app/data 下 SQLite 的表与样例行（一次性脚本）。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "app" / "data"


def dump_db(path: Path) -> None:
    print("===", path.name, "exists=", path.exists(), "===")
    if not path.exists():
        return
    conn = sqlite3.connect(str(path))
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [r[0] for r in cur.fetchall()]
        print("tables:", tables)
        for t in tables:
            if str(t).startswith("sqlite_"):
                continue
            n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            print(f"  [{t}] rows:", n)
            cols = [d[1] for d in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
            print("  columns:", cols)
            for row in conn.execute(f'SELECT * FROM "{t}" LIMIT 30').fetchall():
                print("   ", row)
    finally:
        conn.close()


def main() -> None:
    for name in ("business.db", "sessions.db"):
        dump_db(ROOT / name)


if __name__ == "__main__":
    main()
