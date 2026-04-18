"""SSE 流式对话：SQL Agent + 总结流式输出 + 图表生成。"""

from __future__ import annotations

import asyncio
import ast
import json
from collections.abc import AsyncIterator
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.core.chart_generator import generate_chart_option, merge_bar_fallback_if_needed
from app.core.llm import get_chat_llm
from app.core.memory import build_chat_history
from app.core.sql_agent import get_sql_agent_executor, run_sql_agent_sync
from app.db import session_store
from app.models.schemas import ChatStreamRequest

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _format_sql_result_payload(
    raw: Optional[str], max_rows: int
) -> tuple[list[Any], int, bool]:
    if not raw:
        return [], 0, False
    text = raw.strip()
    try:
        parsed = ast.literal_eval(text)
    except (ValueError, SyntaxError, MemoryError):
        parsed = None
    rows: list[Any] = []
    total = 0
    truncated = False
    if isinstance(parsed, (list, tuple)):
        total = len(parsed)
        slice_ = list(parsed[:max_rows])
        truncated = total > max_rows
        for item in slice_:
            if isinstance(item, (list, tuple)):
                rows.append(list(item))
            elif isinstance(item, dict):
                rows.append(item)
            else:
                rows.append([item])
    else:
        lines = [ln for ln in text.splitlines() if ln.strip()]
        total = len(lines)
        truncated = total > max_rows
        rows = [{"row": ln} for ln in lines[:max_rows]]
    return rows, total, truncated


def _steps_to_payload(intermediate_steps: list[Any]) -> list[dict[str, Any]]:
    """把 AgentExecutor 的 intermediate_steps 降维成可序列化的 JSON 列表。"""
    out: list[dict[str, Any]] = []
    for action, observation in intermediate_steps:
        tool = getattr(action, "tool", None)
        tool_input = getattr(action, "tool_input", None)
        log = getattr(action, "log", None)
        obs_str = observation if isinstance(observation, str) else str(observation)
        out.append(
            {
                "tool": tool,
                "tool_input": tool_input,
                "log": log.strip() if isinstance(log, str) else log,
                "observation": obs_str[:4000] if isinstance(obs_str, str) else obs_str,
            }
        )
    return out


async def _event_gen(
    session_id: str,
    user_text: str,
    request: Request,
    *,
    thinking_enabled: bool = False,
) -> AsyncIterator[dict[str, str]]:
    settings = get_settings()

    def pack(obj: dict[str, Any]) -> dict[str, str]:
        return {"data": json.dumps(obj, ensure_ascii=False)}

    if not settings.dashscope_api_key.strip():
        yield pack(
            {
                "type": "error",
                "payload": {
                    "code": "missing_api_key",
                    "message": "未配置 DASHSCOPE_API_KEY，无法调用大模型。",
                },
            }
        )
        yield pack({"type": "done", "payload": {}})
        return

    yield pack(
        {
            "type": "thinking",
            "payload": {
                "stage": "analyzing_schema",
                "message": "正在分析数据库与上下文…",
            },
        }
    )

    # 本轮用户消息已写入 DB；Agent 的 {input} 即本轮问题，故从记忆中排除最后一条 user，避免重复。
    chat_history = await build_chat_history(session_id, exclude_last=1)
    executor = get_sql_agent_executor()

    try:
        agent_out = await asyncio.to_thread(
            run_sql_agent_sync,
            executor,
            user_text,
            chat_history,
        )
    except Exception as exc:  # noqa: BLE001
        yield pack(
            {
                "type": "error",
                "payload": {"code": "agent_error", "message": str(exc)[:2000]},
            }
        )
        yield pack({"type": "done", "payload": {}})
        return

    sql_used = agent_out.get("sql")
    raw_result = agent_out.get("raw_result")
    agent_text = agent_out.get("output") or ""
    intermediate_steps = agent_out.get("intermediate_steps") or []
    steps_payload = _steps_to_payload(intermediate_steps)

    if steps_payload:
        yield pack({"type": "agent_step", "payload": {"steps": steps_payload}})

    if sql_used:
        yield pack({"type": "sql", "payload": {"sql": sql_used}})

    max_rows = settings.sse_sql_result_max_rows
    rows, row_count, truncated = _format_sql_result_payload(raw_result, max_rows)
    yield pack(
        {
            "type": "sql_result",
            "payload": {"rows": rows, "row_count": row_count, "truncated": truncated},
        }
    )

    yield pack(
        {
            "type": "thinking",
            "payload": {"stage": "generating_answer", "message": "正在生成回答…"},
        }
    )

    summary_llm = get_chat_llm(
        streaming=True,
        temperature=0.2,
        enable_thinking=thinking_enabled,
    )
    summary_system = (
        "你是 ChatBI 数据分析助手。根据用户问题、SQL 执行结果与 Agent 草稿回答，"
        "用简洁、专业的中文给出最终回答；不要编造数据中不存在的数字。"
        "若结果为空或执行失败，如实说明。"
    )
    summary_human = (
        f"用户问题：\n{user_text}\n\n"
        f"执行的 SQL（若有）：\n{sql_used or '（无）'}\n\n"
        f"查询原始结果摘要：\n{(raw_result or '')[:8000]}\n\n"
        f"Agent 草稿：\n{agent_text[:4000]}"
    )
    messages = [
        SystemMessage(content=summary_system),
        HumanMessage(content=summary_human),
    ]

    full_answer = ""
    full_reasoning = ""
    try:
        async for chunk in summary_llm.astream(messages):
            if await request.is_disconnected():
                break
            reasoning_delta = ""
            extra = getattr(chunk, "additional_kwargs", None) or {}
            if isinstance(extra, dict):
                rc = extra.get("reasoning_content")
                if isinstance(rc, str) and rc:
                    reasoning_delta = rc
            if reasoning_delta:
                full_reasoning += reasoning_delta
                yield pack(
                    {"type": "reasoning", "payload": {"delta": reasoning_delta}}
                )
            delta = chunk.content
            if isinstance(delta, str) and delta:
                full_answer += delta
                yield pack({"type": "token", "payload": {"delta": delta}})
    except Exception as exc:  # noqa: BLE001
        yield pack(
            {
                "type": "error",
                "payload": {"code": "llm_stream_error", "message": str(exc)[:2000]},
            }
        )
        if not full_answer:
            full_answer = agent_text or "回答生成失败。"

    yield pack(
        {
            "type": "thinking",
            "payload": {"stage": "generating_chart", "message": "正在生成图表配置…"},
        }
    )

    chart_llm = get_chat_llm(streaming=False, temperature=0.1)
    chart_option: dict[str, Any] | None = None
    try:
        chart_option = await generate_chart_option(
            chart_llm,
            user_question=user_text,
            sql=sql_used or "",
            result_summary=(raw_result or "")[:12000],
            result_rows=rows,
        )
        chart_option = merge_bar_fallback_if_needed(
            chart_option,
            rows,
            user_text[:120],
        )
        yield pack({"type": "chart", "payload": {"option": chart_option}})
    except Exception as exc:  # noqa: BLE001
        yield pack(
            {
                "type": "error",
                "payload": {"code": "chart_error", "message": str(exc)[:1000]},
            }
        )

    stored_result: dict[str, Any] = {
        "rows": rows,
        "row_count": row_count,
        "truncated": truncated,
    }
    await session_store.add_message(
        session_id,
        "assistant",
        full_answer,
        sql_query=sql_used,
        query_result=stored_result,
        chart_config=chart_option,
        reasoning=full_reasoning or None,
        agent_steps=steps_payload or None,
    )

    yield pack({"type": "done", "payload": {}})


@router.post("/{session_id}/stream")
async def chat_stream(
    session_id: str,
    body: ChatStreamRequest,
    request: Request,
) -> EventSourceResponse:
    sess = await session_store.get_session(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="会话不存在")

    await session_store.add_message(session_id, "user", body.message)

    gen = _event_gen(
        session_id,
        body.message.strip(),
        request,
        thinking_enabled=bool(body.thinking),
    )
    return EventSourceResponse(gen, media_type="text/event-stream")
