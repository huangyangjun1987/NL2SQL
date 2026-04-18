"""根据查询结果生成 ECharts option JSON。"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage


SYSTEM_PROMPT = """You are a data visualization expert. Given the user's question, the SQL executed,
and structured/tabular query results, produce ONE valid JSON object: an Apache ECharts option (version 5+).

Rules:
- Output ONLY raw JSON, no markdown fences, no commentary before or after the JSON.
- Choose a sensible chart: bar, line, pie, or scatter based on data shape.
- MUST include a non-empty "series" array with at least one series that has a "data" array (or use dataset+encode if you prefer, but the chart must actually plot the given numbers).
- Use keys: title, tooltip, legend (if needed), xAxis/yAxis as appropriate.
- For aggregated results (e.g. region + SUM), use type:'bar' with category axis = dimension names, value axis = numeric totals.
- Keep the option self-contained; do not reference external URLs.
- If the result is truly empty, return title.text explaining briefly and series: [].
"""


def _content_to_str(content: Any) -> str:
    """兼容 LangChain / 百炼返回的 AIMessage.content（str 或 content block 列表）。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                t = block.get("text")
                if isinstance(t, str):
                    parts.append(t)
                elif isinstance(block.get("content"), str):
                    parts.append(block["content"])
        return "".join(parts)
    if content is None:
        return ""
    return str(content)


def _strip_json_fence(text: str) -> str:
    t = text.strip()
    m = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", t, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return t


def _extract_first_json_object(text: str) -> Optional[str]:
    """从模型可能夹带的说明文字中截取第一个完整 JSON 对象子串。"""
    s = text.strip()
    start = s.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(s)):
        ch = s[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[start : i + 1]
    return None


def _series_has_plottable_data(option: dict[str, Any]) -> bool:
    series = option.get("series")
    if isinstance(series, list) and len(series) > 0:
        for s in series:
            if not isinstance(s, dict):
                continue
            data = s.get("data")
            if isinstance(data, list) and len(data) > 0:
                return True
            if s.get("type") == "pie" and isinstance(data, list) and len(data) > 0:
                return True
            if s.get("encode") and (option.get("dataset") or option.get("datasets")):
                return True
    ds = option.get("dataset")
    if isinstance(ds, dict) and isinstance(ds.get("source"), list) and len(ds["source"]) > 1:
        return True
    if isinstance(ds, list) and len(ds) > 0:
        first = ds[0]
        if isinstance(first, dict):
            src = first.get("source")
            if isinstance(src, list) and len(src) > 1:
                return True
    return False


def build_fallback_bar_option(
    title_hint: str,
    rows: list[Any],
    *,
    max_points: int = 50,
) -> dict[str, Any]:
    """用聚合查询的常见两行结构生成可渲染的柱状图（region + 数值等）。"""
    categories: list[str] = []
    values: list[float] = []
    for item in rows[:max_points]:
        if isinstance(item, dict):
            if set(item.keys()) == {"row"}:
                continue
            vals = list(item.values())
            keys = list(item.keys())
            if len(keys) >= 2:
                categories.append(str(item[keys[0]]))
                try:
                    values.append(float(item[keys[1]]))
                except (TypeError, ValueError):
                    values.append(0.0)
            elif len(keys) == 1:
                categories.append(str(keys[0]))
                try:
                    values.append(float(vals[0]))
                except (TypeError, ValueError):
                    values.append(0.0)
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            categories.append(str(item[0]))
            try:
                values.append(float(item[1]))
            except (TypeError, ValueError):
                values.append(0.0)
    if not categories:
        return {
            "title": {"text": title_hint[:60] or "查询结果"},
            "tooltip": {"trigger": "axis"},
            "xAxis": {"type": "category", "data": []},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "data": []}],
        }
    return {
        "title": {"text": title_hint[:80] or "统计结果"},
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 48, "right": 24, "top": 40, "bottom": 48},
        "xAxis": {"type": "category", "data": categories, "axisLabel": {"rotate": 30}},
        "yAxis": {"type": "value"},
        "series": [{"type": "bar", "name": "数值", "data": values, "itemStyle": {"color": "#38bdf8"}}],
    }


def merge_bar_fallback_if_needed(
    option: dict[str, Any],
    rows: list[Any],
    title_hint: str,
) -> dict[str, Any]:
    """若 LLM 返回的 option 无法实际绘图且 rows 非空，用兜底柱状图。"""
    if rows and isinstance(option, dict) and not _series_has_plottable_data(option):
        return build_fallback_bar_option(title_hint, rows)
    return option


async def generate_chart_option(
    llm: BaseChatModel,
    *,
    user_question: str,
    sql: str,
    result_summary: str,
    result_rows: Optional[list[Any]] = None,
) -> dict[str, Any]:
    rows_json = ""
    if result_rows:
        try:
            rows_json = json.dumps(result_rows, ensure_ascii=False, default=str)[:10000]
        except TypeError:
            rows_json = str(result_rows)[:10000]
    human = (
        f"User question:\n{user_question}\n\nSQL:\n{sql}\n\n"
        f"Structured rows (JSON array, use for axes/series):\n{rows_json or '(none)'}\n\n"
        f"Raw query result text (may repeat):\n{result_summary[:8000]}"
    )
    msg = await llm.ainvoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=human)])
    raw_full = _content_to_str(msg.content)
    raw = _strip_json_fence(raw_full)
    option: dict[str, Any]
    try:
        option = json.loads(raw)
    except json.JSONDecodeError:
        sub = _extract_first_json_object(raw) or _extract_first_json_object(raw_full)
        if sub:
            try:
                option = json.loads(sub)
            except json.JSONDecodeError:
                option = {}
        else:
            option = {}
    if not isinstance(option, dict):
        option = {}
    if not option:
        option = {
            "title": {"text": "图表生成失败（JSON 解析错误）"},
            "tooltip": {"trigger": "axis"},
            "xAxis": {"type": "category", "data": []},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "data": []}],
        }
    return option
