"""HTTP / SSE 契约用的 Pydantic 模型。"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class SessionCreate(BaseModel):
    title: Optional[str] = None


class SessionUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class SessionOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class SessionsListResponse(BaseModel):
    items: list[SessionOut]


class AgentStep(BaseModel):
    """SQL Agent 中间步骤（用于前端展示思考/执行过程）。"""

    tool: Optional[str] = None
    tool_input: Optional[Any] = None
    log: Optional[str] = None
    observation: Optional[str] = None


class MessageOut(BaseModel):
    id: str
    session_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    created_at: str
    chart_config: Optional[dict[str, Any]] = None
    sql_query: Optional[str] = None
    query_result: Optional[Any] = None
    reasoning: Optional[str] = None
    agent_steps: Optional[list[AgentStep]] = None


class MessagesListResponse(BaseModel):
    items: list[MessageOut]


class ChatStreamRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)
    client_message_id: Optional[str] = Field(default=None, max_length=128)
    thinking: bool = Field(
        default=False,
        description="是否开启模型深度思考（返回 reasoning_content）。",
    )


class HealthDetail(BaseModel):
    detail: str
