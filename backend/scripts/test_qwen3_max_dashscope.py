"""
DashScope 兼容 OpenAI 协议：测试 qwen3-max 的流式输出与函数调用返回结构。

注意：本文件按调试要求内联了 API Key；请勿提交到公开仓库，用毕请轮换密钥并改为环境变量。
"""
from __future__ import annotations

import json
import sys
from typing import Any

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

# 显式测试凭据（仅本地调试）
API_KEY = "sk-edecb96689f94aabb29e1ed83b993a01"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
MODEL_NAME = "qwen3-max"


def _dump(obj: Any, limit: int = 4000) -> str:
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


@tool
def get_city_temperature(city: str, unit: str = "C") -> str:
    """查询城市气温（演示用，返回固定字符串）。"""
    return json.dumps({"city": city, "temperature": 22, "unit": unit, "condition": "晴"}, ensure_ascii=False)


def build_llm() -> ChatOpenAI:
    return ChatOpenAI(
        api_key=API_KEY,
        base_url=BASE_URL,
        model=MODEL_NAME,
        temperature=0.1,
    )


def test_stream_plain() -> None:
    print("\n" + "=" * 60)
    print("1) 普通对话 — stream() 逐块字段")
    print("=" * 60)
    llm = build_llm()
    chunks: list[AIMessageChunk] = []
    for i, chunk in enumerate(llm.stream([HumanMessage(content="用不超过20字介绍你自己。")])):
        chunks.append(chunk)
        md = chunk.model_dump()
        print(f"\n--- chunk #{i} type={type(chunk).__name__} ---")
        print("top-level keys:", sorted(md.keys()))
        # 流式里常见：content / tool_calls / additional_kwargs / response_metadata / id / usage_metadata
        for key in ("content", "tool_calls", "tool_call_chunks", "additional_kwargs", "response_metadata", "usage_metadata", "id"):
            if key in md and md[key] not in (None, "", [], {}):
                print(f"  [{key}]: {_dump(md[key], 1200)}")

    merged = chunks[0] if chunks else None
    for c in chunks[1:]:
        merged = merged + c  # type: ignore[operator]
    if merged is not None:
        print("\n--- merge(all chunks) ---")
        print(_dump(merged, 5000))


def test_invoke_tool_call() -> None:
    print("\n" + "=" * 60)
    print("2) 函数调用 — invoke() 最终 AIMessage 字段")
    print("=" * 60)
    llm = build_llm().bind_tools([get_city_temperature])
    messages = [HumanMessage(content="北京今天气温多少？请调用工具查询。")]
    ai: AIMessage = llm.invoke(messages)  # type: ignore[assignment]
    print("AIMessage type:", type(ai).__name__)
    md = ai.model_dump()
    print("top-level keys:", sorted(md.keys()))
    print("\n[tool_calls] raw:")
    print(_dump(md.get("tool_calls"), 4000))
    print("\n[additional_kwargs]:")
    print(_dump(md.get("additional_kwargs"), 4000))
    print("\n[response_metadata]:")
    print(_dump(md.get("response_metadata"), 4000))
    print("\n[usage_metadata]:")
    print(_dump(md.get("usage_metadata"), 2000))
    print("\n[content]:")
    print(repr(md.get("content")))

    if ai.tool_calls:
        tc0 = ai.tool_calls[0]
        print("\n--- first tool_call Python view ---")
        print("keys:", tc0.keys() if isinstance(tc0, dict) else getattr(tc0, "keys", lambda: [])())
        print(_dump(tc0, 2000))

        tool_name = tc0["name"] if isinstance(tc0, dict) else tc0["name"]
        tool_id = tc0["id"] if isinstance(tc0, dict) else tc0["id"]
        tool_args = tc0["args"] if isinstance(tc0, dict) else tc0["args"]
        tool_result = get_city_temperature.invoke(tool_args)  # type: ignore[arg-type]
        follow = llm.invoke(
            [
                *messages,
                ai,
                ToolMessage(content=str(tool_result), tool_call_id=tool_id, name=tool_name),
            ]
        )
        print("\n--- follow-up assistant (after ToolMessage) ---")
        print(_dump(follow, 4000))


def test_stream_with_tools() -> None:
    print("\n" + "=" * 60)
    print("3) 函数调用 — stream() 含 tool_calls 时的块结构")
    print("=" * 60)
    llm = build_llm().bind_tools([get_city_temperature])
    chunks: list[AIMessageChunk] = []
    for i, chunk in enumerate(
        llm.stream([HumanMessage(content="查一下上海气温，必须调用工具。")])
    ):
        chunks.append(chunk)
        md = chunk.model_dump()
        interesting = {k: md[k] for k in md if md[k] not in (None, "", [], {})}
        if not interesting:
            print(f"\n--- chunk #{i} (empty payload) ---")
            continue
        print(f"\n--- chunk #{i} ---")
        print(_dump(interesting, 2500))

    merged = chunks[0] if chunks else None
    for c in chunks[1:]:
        merged = merged + c  # type: ignore[operator]
    if merged is not None:
        print("\n--- merged stream message ---")
        print(_dump(merged, 6000))


def print_observed_summary() -> None:
    """根据本次联调归纳的字段行为（以 DashScope compatible-mode + LangChain 为准）。"""
    print("\n" + "=" * 60)
    print("观察摘要（便于接入 ChatBI）")
    print("=" * 60)
    print(
        """
1) 普通流式 stream()
   - 多数块仅有 content 增量；首块常带稳定 id（如 run--...）。
   - 结束块出现 response_metadata：finish_reason（如 stop）、model_name（qwen3-max）。
   - 合并后 usage_metadata 可能仍为 null（取决于服务端是否在流里回传 usage）。

2) 非流式 invoke() + bind_tools
   - 纯工具调用时 content 常为空字符串。
   - tool_calls：已解析结构，元素含 name / args(dict) / id / type（tool_call）。
   - additional_kwargs.tool_calls：OpenAI 原始列表（function.name、function.arguments 字符串、id、index）。
   - response_metadata：含 token_usage、model_name、finish_reason=tool_calls 等。
   - usage_metadata：LangChain 归一化用量（input_tokens / output_tokens / total_tokens 等）。

3) 流式 stream() + bind_tools
   - 参数 JSON 分片到达时，中间块可能出现 invalid_tool_calls（args 片段无法单独解析，属正常现象）。
   - 合并所有 AIMessageChunk 后，args 会拼成合法 JSON；但当前 LangChain 对「分片里的 tool id」
     合并可能出现 id 字符串重复拼接（例如同一 id 出现两次连在一起）。若用流式做工具执行，
     建议：以首块携带的完整 id 为准，或改用语义完整的 ainvoke，或对 id 做去重规范化。

4) Windows 终端若中文乱码：运行前执行 chcp 65001，或设置环境变量 PYTHONIOENCODING=utf-8。
"""
    )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    test_stream_plain()
    test_invoke_tool_call()
    test_stream_with_tools()
    print_observed_summary()
    print("\n全部测试跑完。")


if __name__ == "__main__":
    main()
