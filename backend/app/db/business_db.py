"""业务 SQLite：表结构初始化与 LangChain SQLDatabase 封装。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from langchain_community.utilities import SQLDatabase

from app.config import get_settings


SALES_DDL = """
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    region TEXT NOT NULL,
    product TEXT NOT NULL,
    amount REAL NOT NULL,
    sale_date TEXT NOT NULL
);
"""


def _sqlite_uri_for_path(path) -> str:
    resolved = path.resolve()
    return f"sqlite:///{resolved.as_posix()}"


def ensure_business_database(path: Path | None = None) -> None:
    """若库或表不存在则创建，并写入示例销售数据（幂等）。

    :param path: 业务库绝对路径；默认取当前配置 `BUSINESS_DB_PATH`。
    """
    target = (path or get_settings().business_db_abspath).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        existing_tables = {row[0] for row in cur.fetchall()}
        # 多表 demo 库（ecom/hr/edu/retail 等）：已有业务表且无 legacy `sales` 时，跳过
        # 单表 `sales` 注入，避免污染 schema、干扰 SQL Agent。
        if existing_tables and "sales" not in existing_tables:
            return

        conn.execute(SALES_DDL)
        cur = conn.execute("SELECT COUNT(*) FROM sales")
        count = cur.fetchone()[0]
        if count == 0:
            samples = [
                ("华东", "笔记本电脑", 12999.0, "2025-01-12"),
                ("华东", "显示器", 2199.0, "2025-02-03"),
                ("华北", "笔记本电脑", 9999.0, "2025-02-18"),
                ("华北", "键盘", 399.0, "2025-03-01"),
                ("华南", "手机", 4599.0, "2025-03-15"),
                ("华南", "耳机", 899.0, "2025-03-20"),
                ("西南", "平板电脑", 3299.0, "2025-04-02"),
                ("西南", "笔记本电脑", 8799.0, "2025-04-10"),
            ]
            conn.executemany(
                "INSERT INTO sales (region, product, amount, sale_date) VALUES (?,?,?,?)",
                samples,
            )
        conn.commit()
    finally:
        conn.close()


_sql_database_holder: tuple[str, SQLDatabase] | None = None


def get_sql_database() -> SQLDatabase:
    """返回与当前 `BUSINESS_DB_PATH` 对应的 SQLDatabase。

    切换业务库路径后会丢弃旧连接、重新打开新库（避免 lru_cache 永远钉死首库）。
    """
    global _sql_database_holder
    path = get_settings().business_db_abspath.resolve()
    key = str(path)
    if _sql_database_holder is not None and _sql_database_holder[0] == key:
        return _sql_database_holder[1]

    ensure_business_database(path)
    uri = _sqlite_uri_for_path(path)
    db = SQLDatabase.from_uri(
        uri,
        sample_rows_in_table_info=2,
        view_support=False,
    )
    _sql_database_holder = (key, db)
    return db
