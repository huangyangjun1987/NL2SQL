"""LangChain SQLDatabaseToolkit + tool-calling SQL Agent。"""

from __future__ import annotations

from typing import Any, Optional

from langchain.agents import AgentExecutor
from langchain_community.agent_toolkits import create_sql_agent
from langchain_community.agent_toolkits.sql.prompt import SQL_FUNCTIONS_SUFFIX, SQL_PREFIX
from langchain_community.utilities import SQLDatabase
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.config import get_settings


READ_ONLY_EXTRA = (
    "\nIMPORTANT: You MUST only run read-only SELECT queries. "
    "Never use INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE, or PRAGMA that writes."
)

_sql_agent_executor: AgentExecutor | None = None
_sql_agent_db_path: str | None = None


def _build_prompt(dialect: str, top_k: int) -> ChatPromptTemplate:
    prefix = (SQL_PREFIX + READ_ONLY_EXTRA).format(dialect=dialect, top_k=top_k)
    return ChatPromptTemplate.from_messages(
        [
            ("system", prefix),
            MessagesPlaceholder("chat_history", optional=True),
            ("human", "{input}"),
            ("assistant", SQL_FUNCTIONS_SUFFIX),
            MessagesPlaceholder("agent_scratchpad"),
        ]
    )


def get_sql_agent_executor() -> AgentExecutor:
    """返回进程内单例 AgentExecutor（共享 LLM 与 SQLDatabase）。

    当 `BUSINESS_DB_PATH` 变更时自动重建，避免仍绑定旧库的 schema / 工具。
    """
    global _sql_agent_executor, _sql_agent_db_path
    settings = get_settings()
    path_key = str(settings.business_db_abspath.resolve())
    if _sql_agent_executor is not None and _sql_agent_db_path == path_key:
        return _sql_agent_executor

    _sql_agent_executor = None
    from app.core.llm import get_chat_llm
    from app.db.business_db import get_sql_database

    llm = get_chat_llm(streaming=False)
    db = get_sql_database()
    top_k = settings.sql_top_k
    prompt = _build_prompt(db.dialect, top_k)
    _sql_agent_executor = create_sql_agent(
        llm,
        db=db,
        agent_type="tool-calling",
        prompt=prompt,
        verbose=False,
        max_iterations=settings.sql_agent_max_iterations,
        top_k=top_k,
        agent_executor_kwargs={"return_intermediate_steps": True},
    )
    # 双保险：即便 kwargs 透传路径变化，也确保 executor 返回中间步骤，
    # 以便从 sql_db_query 工具调用中捕获最终 SQL 与原始结果。
    _sql_agent_executor.return_intermediate_steps = True
    _sql_agent_db_path = path_key
    return _sql_agent_executor


def extract_last_query_from_steps(intermediate_steps: list) -> tuple[Optional[str], Optional[str]]:
    """从 Agent 中间步骤提取最后一次 sql_db_query 的 SQL 与原始结果文本。"""
    last_sql: Optional[str] = None
    last_obs: Optional[str] = None
    for action, observation in intermediate_steps:
        tool = getattr(action, "tool", None)
        if tool == "sql_db_query":
            tool_input = getattr(action, "tool_input", None)
            if isinstance(tool_input, dict):
                q = tool_input.get("query") or tool_input.get("sql") or tool_input.get("input")
                if isinstance(q, str) and q.strip():
                    last_sql = q.strip()
            elif isinstance(tool_input, str) and tool_input.strip():
                last_sql = tool_input.strip()
            last_obs = observation if isinstance(observation, str) else str(observation)
    return last_sql, last_obs


def run_sql_agent_sync(
    executor: AgentExecutor,
    user_input: str,
    chat_history: list,
) -> dict[str, Any]:
    """同步执行 Agent（在线程池中调用），返回 output 与 SQL 轨迹。"""
    result = executor.invoke(
        {
            "input": user_input,
            "chat_history": chat_history,
        }
    )
    steps = result.get("intermediate_steps") or []
    sql_used, raw_result = extract_last_query_from_steps(steps)
    return {
        "output": result.get("output") or "",
        "sql": sql_used,
        "raw_result": raw_result,
        "intermediate_steps": steps,
    }
