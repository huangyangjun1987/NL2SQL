"""按 session 隔离的滑动窗口对话记忆 -> LangChain BaseMessage 列表。"""

from __future__ import annotations

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.config import get_settings
from app.db import session_store


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 20] + "\n...[truncated]"


async def build_chat_history(session_id: str, *, exclude_last: int = 0) -> list[BaseMessage]:
    settings = get_settings()
    rows = await session_store.load_recent_messages_for_memory(
        session_id,
        max_messages=settings.memory_max_messages,
        exclude_last=exclude_last,
    )
    messages: list[BaseMessage] = []
    for row in rows:
        role = row["role"]
        content = _truncate(row["content"], settings.memory_max_chars_per_message)
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))
    return messages
