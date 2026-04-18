"""
使用已配置的百炼 Qwen（OpenAI 兼容）+ LangChain Community 的 SQL 工具，
联调 NL2SQL：打印工具 JSON Schema、以及「工具调用闭环」的真实消息结构。

说明：当前 CPython 3.14 下 ``langchain.chains`` 的 ``Chain`` 与 pydantic v2 存在注解解析冲突，
``create_sql_agent`` / ``AgentExecutor`` 无法导入。本脚本采用与 tool-calling SQL Agent
等价的 ``ChatOpenAI.bind_tools`` + ``AIMessage.tool_calls`` + ``ToolMessage`` 多轮闭环
（业务若在 Python 3.11/3.12 上可直接改用 ``create_sql_agent(..., agent_type=\"tool-calling\")``）。

依赖环境变量（与 backend/app/config.py 一致）：
  DASHSCOPE_API_KEY
可选：LLM_BASE_URL、LLM_MODEL

用法（在 backend 目录）:
  .\\.venv\\Scripts\\python.exe scripts\\test_nl2sql_qwen_dashscope.py
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings  # noqa: E402
from langchain_community.agent_toolkits.sql.prompt import SQL_PREFIX  # noqa: E402
from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit  # noqa: E402
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage  # noqa: E402
from langchain_community.tools.sql_database.tool import (  # noqa: E402
    InfoSQLDatabaseTool,
    ListSQLDatabaseTool,
    QuerySQLDatabaseTool,
)
from langchain_community.utilities import SQLDatabase  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from openai import APIStatusError, AuthenticationError  # noqa: E402


class SQLDatabaseToolkitNoQueryChecker(SQLDatabaseToolkit):
    """与 SQLDatabaseToolkit 相同，但不注册 sql_db_query_checker。

    QuerySQLCheckerTool 会在初始化时导入 ``langchain.chains.llm.LLMChain``，
    在当前环境（CPython 3.14 + langchain 0.3.x + pydantic v2）会触发注解解析错误。
    ChatBI 若在 3.11/3.12 上运行，可改回默认 ``SQLDatabaseToolkit`` 以启用校验工具。
    """

    def get_tools(self):  # type: ignore[override]
        list_sql_database_tool = ListSQLDatabaseTool(db=self.db)
        info_sql_database_tool_description = (
            "Input to this tool is a comma-separated list of tables, output is the "
            "schema and sample rows for those tables. "
            "Be sure that the tables actually exist by calling "
            f"{list_sql_database_tool.name} first! "
            "Example Input: table1, table2, table3"
        )
        info_sql_database_tool = InfoSQLDatabaseTool(
            db=self.db, description=info_sql_database_tool_description
        )
        query_sql_database_tool_description = (
            "Input to this tool is a detailed and correct SQL query, output is a "
            "result from the database. If the query is not correct, an error message "
            "will be returned. If an error is returned, rewrite the query, check the "
            "query, and try again. If you encounter an issue with Unknown column "
            f"'xxxx' in 'field list', use {info_sql_database_tool.name} "
            "to query the correct table fields."
        )
        query_sql_database_tool = QuerySQLDatabaseTool(
            db=self.db, description=query_sql_database_tool_description
        )
        return [
            query_sql_database_tool,
            info_sql_database_tool,
            list_sql_database_tool,
        ]


def _dump(obj: Any, limit: int = 12000) -> str:
    if hasattr(obj, "model_dump"):
        data = obj.model_dump()
    elif hasattr(obj, "dict"):
        data = obj.dict()
    else:
        data = obj
    s = json.dumps(data, ensure_ascii=False, default=str, indent=2)
    if len(s) > limit:
        return s[:limit] + f"\n... (truncated, total {len(s)} chars)"
    return s


def _tool_interface_summary(tools: list) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for t in tools:
        name = getattr(t, "name", "") or ""
        desc = (getattr(t, "description", None) or "")[:400]
        args_schema = getattr(t, "args_schema", None)
        schema: dict[str, Any] | None = None
        if args_schema is not None:
            if hasattr(args_schema, "model_json_schema"):
                schema = args_schema.model_json_schema()
            elif hasattr(args_schema, "schema"):
                schema = args_schema.schema()  # type: ignore[assignment]
        rows.append({"name": name, "description_preview": desc, "args_json_schema": schema})
    return rows


def _run_sql_tool_loop(
    llm: ChatOpenAI,
    tools: list,
    *,
    dialect: str,
    top_k: int,
    user_question: str,
    max_turns: int = 14,
) -> tuple[list[dict[str, Any]], AIMessage]:
    """等价于 tool-calling SQL Agent 的核心循环（无 langchain.agents 依赖）。"""
    system_text = SQL_PREFIX.format(dialect=dialect, top_k=top_k)
    system_text += (
        "\nThere is no separate query-checker tool in this session; "
        "reason carefully before calling sql_db_query. "
        "When finished, answer the user in concise Chinese."
    )
    tool_map = {getattr(t, "name", ""): t for t in tools}
    llm_tools = llm.bind_tools(tools)
    messages: list = [
        SystemMessage(content=system_text),
        HumanMessage(content=user_question),
    ]
    trace: list[dict[str, Any]] = []
    last_ai: AIMessage | None = None
    for turn in range(max_turns):
        ai: AIMessage = llm_tools.invoke(messages)  # type: ignore[assignment]
        last_ai = ai
        trace.append(
            {
                "turn": turn,
                "phase": "model",
                "ai_message_summary": {
                    "content": ai.content,
                    "tool_calls": ai.tool_calls,
                    "additional_kwargs_keys": sorted(
                        (ai.additional_kwargs or {}).keys()
                    ),
                    "response_metadata": ai.response_metadata,
                    "usage_metadata": getattr(ai, "usage_metadata", None),
                },
            }
        )
        messages.append(ai)
        if not ai.tool_calls:
            break
        for tc in ai.tool_calls:
            name = tc["name"]
            args = tc["args"]
            tid = tc["id"]
            if name not in tool_map:
                obs = f"unknown tool: {name}"
            else:
                obs = tool_map[name].invoke(args)
            trace.append(
                {
                    "turn": turn,
                    "phase": "tool",
                    "tool": name,
                    "tool_call_id": tid,
                    "args": args,
                    "observation": str(obs)[:4000],
                }
            )
            messages.append(
                ToolMessage(content=str(obs), tool_call_id=tid, name=name)
            )
    assert last_ai is not None
    return trace, last_ai


def _make_sample_db() -> Path:
    fd, raw = tempfile.mkstemp(suffix="_nl2sql_chatbi.db")
    os.close(fd)
    path = Path(raw)
    conn = sqlite3.connect(str(path))
    conn.execute(
        """
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            product TEXT NOT NULL,
            amount REAL NOT NULL,
            region TEXT NOT NULL
        )
        """
    )
    conn.executemany(
        "INSERT INTO orders (id, product, amount, region) VALUES (?,?,?,?)",
        [
            (1, "Widget A", 120.5, "East"),
            (2, "Widget B", 80.0, "West"),
            (3, "Widget A", 200.0, "East"),
        ],
    )
    conn.commit()
    conn.close()
    return path


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    settings = get_settings()
    if not (settings.dashscope_api_key or "").strip():
        print("缺少 DASHSCOPE_API_KEY，请在 backend/.env 中配置后重试。", file=sys.stderr)
        raise SystemExit(1)

    db_file = _make_sample_db()
    db_uri = f"sqlite:///{db_file.resolve().as_posix()}"

    def _cleanup_db() -> None:
        try:
            db_file.unlink(missing_ok=True)
        except OSError:
            pass

    print("=" * 72)
    print("A) 配置与 ChatOpenAI 构造参数（与业务 config 对齐）")
    print("=" * 72)
    llm_params = {
        "api_key": "***" + settings.dashscope_api_key.strip()[-4:],
        "base_url": settings.llm_base_url,
        "model": settings.llm_model,
        "temperature": 0.0,
    }
    print(json.dumps({**llm_params, "note": "api_key 已脱敏"}, ensure_ascii=False, indent=2))

    llm = ChatOpenAI(
        api_key=settings.dashscope_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        temperature=0.0,
    )

    print("\n" + "=" * 72)
    print("B) SQLDatabase 接口")
    print("=" * 72)
    print("SQLDatabase.from_uri(uri: str, **kwargs) — 本脚本使用:")
    print(json.dumps({"uri": db_uri, "sample_rows": 2}, ensure_ascii=False, indent=2))
    db = SQLDatabase.from_uri(db_uri, sample_rows_in_table_info=2)

    print("\n" + "=" * 72)
    print("C) SQLDatabaseToolkit 构造参数与工具 JSON Schema")
    print("=" * 72)
    print("SQLDatabaseToolkit(db: SQLDatabase, llm: BaseLanguageModel)")
    print("(本脚本: SQLDatabaseToolkitNoQueryChecker — 见文件内类说明)\n")
    toolkit = SQLDatabaseToolkitNoQueryChecker(db=db, llm=llm)
    tools = toolkit.get_tools()
    print(f"dialect={toolkit.dialect!r}, tool_count={len(tools)}")
    print(_dump(_tool_interface_summary(tools), 16000))

    print("\n" + "=" * 72)
    print("D) Tool-calling 闭环接口（本脚本实际使用，替代 AgentExecutor）")
    print("=" * 72)
    loop_doc = {
        "llm_method": "llm.bind_tools(tools).invoke(messages)",
        "messages_initial": [
            "SystemMessage(SQL_PREFIX.format(dialect=..., top_k=...))",
            "HumanMessage(user_question)",
        ],
        "per_turn": "若 AIMessage.tool_calls 非空：按序 ToolMessage(tool_call_id, name, content=工具返回)",
        "termination": "若 tool_calls 为空：AIMessage.content 为最终答复",
        "top_k": 5,
        "max_turns": 14,
    }
    print(json.dumps(loop_doc, ensure_ascii=False, indent=2))

    user_question = "East 区域的订单总金额是多少？只回答数字和一句中文。"
    print("\n" + "=" * 72)
    print("E) 用户问题（HumanMessage.content）")
    print("=" * 72)
    print(json.dumps({"content": user_question}, ensure_ascii=False, indent=2))

    try:
        trace, final_ai = _run_sql_tool_loop(
            llm, tools, dialect=toolkit.dialect, top_k=5, user_question=user_question
        )
    except AuthenticationError as e:
        print("\n" + "=" * 72)
        print("F/G) 模型调用失败（无法打印真实 tool_calls 结构）")
        print("=" * 72)
        print("DashScope 返回鉴权错误，请检查 backend/.env 中 DASHSCOPE_API_KEY 是否有效。")
        print("摘要:", str(e)[:500])
        print(
            "\n在密钥有效时，本段将输出：每轮 AIMessage.tool_calls（name/args/id）"
            "及对应 ToolMessage 的 observation。"
        )
        _cleanup_db()
        raise SystemExit(2) from e
    except APIStatusError as e:
        err_body = str(getattr(e, "body", "") or e)[:800]
        print("\n" + "=" * 72)
        print("F/G) 模型调用失败")
        print("=" * 72)
        if getattr(e, "status_code", None) == 404 and "model" in err_body.lower():
            print(
                "百炼返回模型不可用（常见为 404 model_not_found）。"
                "请在 backend/.env 将 LLM_MODEL 改为当前账号已开通的模型（例如 qwen3-max）。"
            )
        print("摘要:", err_body)
        _cleanup_db()
        raise SystemExit(3) from e

    print("\n" + "=" * 72)
    print("F) 闭环 trace（每轮 model / tool 摘要）")
    print("=" * 72)
    print(_dump(trace, 25000))

    print("\n" + "=" * 72)
    print("G) 最终 AIMessage（无 tool_calls 时即为输出）")
    print("=" * 72)
    print(_dump(final_ai.model_dump(), 8000))

    print("\n" + "=" * 72)
    print("H) 若在 Python 3.11/3.12 使用官方 create_sql_agent（参考）")
    print("=" * 72)
    print(
        _dump(
            {
                "import": "from langchain_community.agent_toolkits import create_sql_agent",
                "signature_essence": {
                    "llm": "BaseLanguageModel（如 ChatOpenAI）",
                    "db": "SQLDatabase | 与 toolkit 二选一",
                    "toolkit": "SQLDatabaseToolkit | 与 db 二选一",
                    "agent_type": '"tool-calling" 推荐',
                    "top_k": "int，写入 SQL_PREFIX 的 {top_k}",
                    "max_iterations": "传入 AgentExecutor",
                    "agent_executor_kwargs": '如 {"return_intermediate_steps": True}',
                    "invoke_input": '{"input": "<用户自然语言>"}',
                    "invoke_output_keys": '["output"] 及可选 intermediate_steps',
                },
                "note": "完整签名见 langchain_community.agent_toolkits.sql.base.create_sql_agent",
            },
            4000,
        )
    )

    _cleanup_db()

    print("\n联调结束。")


if __name__ == "__main__":
    main()
