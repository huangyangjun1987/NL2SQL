"""阿里云百炼 Qwen（OpenAI 兼容）ChatOpenAI 封装。

说明：
- Qwen3 系列（如 qwen3-max）通过 OpenAI 兼容接口时，可在请求体里传
  `extra_body={"enable_thinking": True}` 让模型返回 reasoning（思考过程）。
- langchain-openai 的 ChatOpenAI 支持 `extra_body` / `model_kwargs`，在 stream
  返回的 chunk 里，reasoning 增量一般位于 `additional_kwargs.reasoning_content`。
"""

from __future__ import annotations

from typing import Any

from langchain_openai import ChatOpenAI

from app.config import get_settings


def get_chat_llm(
    *,
    streaming: bool = False,
    temperature: float = 0.0,
    enable_thinking: bool = False,
) -> ChatOpenAI:
    settings = get_settings()

    extra_body: dict[str, Any] = {}
    if enable_thinking:
        # DashScope / Qwen3 OpenAI 兼容模式：开启深度思考，流式下回 reasoning_content。
        extra_body["enable_thinking"] = True

    return ChatOpenAI(
        api_key=settings.dashscope_api_key or None,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        streaming=streaming,
        temperature=temperature,
        extra_body=extra_body or None,
    )
