---
name: ChatBI 系统规划
overview: 基于 LangChain + FastAPI + React 构建智能数据分析系统（ChatBI），通过阿里云百炼 Qwen3 大模型将用户自然语言转化为 SQL 查询，并在前端实时渲染可视化图表。分为 4 个 Phase 渐进式交付；Phase 1–4 已全部落地。
todos:
  - id: p1-backend-init
    content: "Phase1: 后端初始化 - 创建目录结构、requirements.txt、FastAPI 入口、配置管理、CORS、健康检查接口"
    status: completed
  - id: p1-backend-run
    content: "Phase1: 后端启动验证 - pip install + uvicorn 启动，访问 /api/health 和 /docs 验证运行正常"
    status: completed
  - id: p1-frontend-init
    content: "Phase1: 前端初始化 - Vite + React + TypeScript 脚手架创建，安装核心依赖"
    status: completed
  - id: p1-frontend-run
    content: "Phase1: 前端启动验证 - npm run dev 启动，浏览器访问验证页面渲染正常"
    status: completed
  - id: p1-proxy
    content: "Phase1: 前后端代理配置 - Vite proxy 代理 /api 到后端 8000 端口，验证跨域通信"
    status: completed
  - id: p2-types
    content: "Phase2: 类型与状态基础 - TypeScript 类型定义 + Zustand store 搭建"
    status: completed
  - id: p2-layout
    content: "Phase2: 三栏整体布局 - App.tsx 三栏框架（左250px/中自适应/右400px）"
    status: completed
  - id: p2-sidebar
    content: "Phase2: 左侧会话管理面板 UI - 新建会话、会话列表、选中态、重命名/删除"
    status: completed
  - id: p2-chatarea
    content: "Phase2: 中间问答对话区 UI - 消息气泡、Markdown渲染、输入框、状态提示"
    status: completed
  - id: p2-chartpanel
    content: "Phase2: 右侧图表面板 UI - ECharts 图表卡片、图表历史列表、SQL/数据展示"
    status: completed
  - id: p2-mock
    content: "Phase2: Mock 数据联调 - 用本地 Mock 数据验证所有 UI 组件交互正常"
    status: completed
  - id: p3-llm
    content: "Phase3: 大模型接入 - OpenAI 兼容模式接入阿里云百炼 Qwen3，流式输出验证"
    status: completed
  - id: p3-db
    content: "Phase3: 数据库模块 - 业务数据库连接 + 会话存储数据库初始化（SQLite3）"
    status: completed
  - id: p3-session-api
    content: "Phase3: 会话管理 API - 会话 CRUD 接口 + 消息持久化存储"
    status: completed
  - id: p3-memory
    content: "Phase3: 上下文记忆 - 滑动窗口历史记忆，按 session_id 隔离"
    status: completed
  - id: p3-sql-agent
    content: "Phase3: SQL Agent - LangChain SQLDatabaseToolkit 自然语言转 SQL 查询"
    status: completed
  - id: p3-chart-gen
    content: "Phase3: 图表生成 - LLM 分析查询结果自动生成 ECharts option JSON"
    status: completed
  - id: p3-sse
    content: "Phase3: SSE 流式接口 - chat stream 端点，多事件类型推送"
    status: completed
  - id: p4-sse-client
    content: "Phase4: 前端 SSE 客户端 - fetch + ReadableStream 对接后端流式接口"
    status: completed
  - id: p4-session-bindapi
    content: "Phase4: 会话管理对接 - 前端会话 CRUD 绑定后端真实 API"
    status: completed
  - id: p4-chat-bindapi
    content: "Phase4: 对话功能对接 - 消息发送/接收、流式渲染、上下文记忆验证"
    status: completed
  - id: p4-chart-bindapi
    content: "Phase4: 图表渲染对接 - 后端图表 JSON 驱动前端 ECharts 实时渲染"
    status: completed
  - id: p4-e2e
    content: "Phase4: 端到端测试 - 完整流程验证：提问 -> SQL生成 -> 查询 -> 回答 -> 图表"
    status: completed
isProject: false
---

# ChatBI 智能数据分析系统 - 系统模块规划

## 整体架构

```mermaid
graph TB
  subgraph frontendLayer [前端 React]
    ChatSidebar["左侧: 会话管理面板"]
    ChatArea["中间: 问答对话区"]
    ChartPanel["右侧: 可视化图表"]
  end

  subgraph backendLayer [后端 FastAPI]
    APIRouter["API 路由层"]
    SessionMgr["会话管理模块"]
    MemoryMgr["上下文记忆模块"]
    SQLAgent["SQL Agent 模块"]
    ChartGen["图表配置生成模块"]
  end

  subgraph modelLayer [大模型层]
    Qwen3["阿里云百炼 Qwen3"]
  end

  subgraph dataLayer [数据层]
    BizDB["业务数据库 SQLite3"]
    SessionDB["会话存储 SQLite3"]
  end

  ChatSidebar -->|"会话CRUD"| APIRouter
  ChatArea -->|"SSE流式请求"| APIRouter
  APIRouter --> SessionMgr
  APIRouter --> SQLAgent
  SessionMgr --> MemoryMgr
  SQLAgent --> MemoryMgr
  SQLAgent --> Qwen3
  SQLAgent --> BizDB
  SQLAgent --> ChartGen
  ChartGen --> Qwen3
  SessionMgr --> SessionDB
  APIRouter -->|"SSE流式推送"| ChatArea
  APIRouter -->|"图表配置JSON"| ChartPanel
```

## 项目目录结构

```
fufan_vibecoding_ChatBI/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI 入口
│   │   ├── config.py               # 配置管理（API Key、数据库路径等）
│   │   ├── api/
│   │   │   ├── chat.py             # 聊天相关接口（SSE 流式）
│   │   │   └── session.py          # 会话管理接口（CRUD）
│   │   ├── core/
│   │   │   ├── llm.py              # Qwen3 大模型初始化
│   │   │   ├── sql_agent.py        # LangChain SQL Agent
│   │   │   ├── chart_generator.py  # 图表配置生成器
│   │   │   └── memory.py           # 上下文记忆管理
│   │   ├── models/
│   │   │   └── schemas.py          # Pydantic 数据模型
│   │   ├── db/
│   │   │   ├── session_store.py    # 会话持久化存储
│   │   │   └── business_db.py      # 业务数据库连接
│   │   └── data/
│   │       ├── business.db         # 业务数据 SQLite 文件
│   │       └── sessions.db         # 会话数据 SQLite 文件
│   ├── requirements.txt
│   └── .env                        # 环境变量（API Key）
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   ├── components/
│   │   │   ├── ChatSidebar/        # 左侧会话管理
│   │   │   ├── ChatArea/           # 中间问答区域
│   │   │   └── ChartPanel/         # 右侧图表展示
│   │   ├── services/
│   │   │   └── api.ts              # API 请求封装（含SSE）
│   │   ├── stores/
│   │   │   └── chatStore.ts        # 状态管理（Zustand）
│   │   └── types/
│   │       └── index.ts            # TypeScript 类型定义
│   ├── package.json
│   └── vite.config.ts
└── README.md
```

---

## Phase 1: 前后端基础框架搭建与运行验证

> 目标：前后端项目从零初始化，确保各自能独立启动运行，并打通代理通信。

### 1.1 后端初始化

- 创建 `backend/` 目录结构（`app/main.py`, `app/config.py`, `app/api/`, `app/core/`, `app/models/`, `app/db/`, `app/data/`）
- 编写 `requirements.txt`，锁定核心依赖版本：
  - `fastapi`, `uvicorn[standard]`, `langchain`, `langchain-openai`, `langchain-community`, `sse-starlette`, `pydantic`, `aiosqlite`, `python-dotenv`
- 编写 `app/main.py`：FastAPI 应用实例、CORS 中间件、健康检查路由 `GET /api/health`
- 编写 `app/config.py`：通过 `python-dotenv` 加载 `.env` 中的配置
- 创建 `.env` 模板文件（含 `DASHSCOPE_API_KEY` 占位）

### 1.2 后端启动验证

- `pip install -r requirements.txt` 安装依赖
- `uvicorn app.main:app --reload --port 8000` 启动
- 验证点：`GET /api/health` 返回 200，`/docs` Swagger 文档页可访问

### 1.3 前端初始化

- 使用 `npm create vite@latest frontend -- --template react-ts` 创建脚手架
- 安装核心依赖：`echarts`, `echarts-for-react`, `zustand`, `react-markdown`, `lucide-react`
- 清理默认文件，建立 `components/`, `services/`, `stores/`, `types/` 目录结构

### 1.4 前端启动验证

- `npm run dev` 启动开发服务器
- 浏览器访问确认页面正常渲染

### 1.5 前后端代理联通

- `vite.config.ts` 配置 proxy：`/api` -> `http://localhost:8000`
- 前端写一个简单的 `fetch("/api/health")` 调用验证代理通信正常

```mermaid
graph LR
  FE["React Dev Server :5173"] -->|"/api/* proxy"| BE["FastAPI :8000"]
  BE -->|"200 OK"| FE
```

---

## Phase 2: 前端 UI 研发

> 目标：完成全部前端 UI 组件开发，使用 Mock 数据驱动所有交互，不依赖后端。

### 2.1 类型定义与状态管理基础

- `types/index.ts`：定义 `Session`, `Message`, `ChartConfig`, `SSEEvent` 等核心类型
- `stores/chatStore.ts`：Zustand store，管理 `sessions`, `currentSessionId`, `messages`, `charts`, `isStreaming` 等状态
- 提供 Mock 数据工厂函数，供 UI 开发阶段使用

### 2.2 三栏整体布局

- `App.tsx`：CSS Grid / Flexbox 三栏布局
  - 左栏：250px 固定宽度，可折叠
  - 中栏：flex-grow 自适应
  - 右栏：400px 固定宽度，可折叠
- 全局样式：深色/浅色主题基础变量

### 2.3 左侧 -- 会话管理面板 (`ChatSidebar/`)

- 顶部"新建会话"按钮
- 会话列表：按时间倒序排列
- 每个会话项：标题、创建时间、悬浮操作菜单（重命名 / 删除）
- 当前选中项高亮样式
- 空状态提示

### 2.4 中间 -- 问答对话区 (`ChatArea/`)

- 消息列表容器：自动滚动到底部
- 用户消息：右侧对齐气泡
- AI 回复：左侧对齐气泡，支持 `react-markdown` 渲染
- 状态指示器：显示 Agent 当前阶段（"正在分析表结构..." / "正在执行查询..." / "正在生成图表..."）
- 底部输入区：文本输入框 + 发送按钮，Enter 发送 / Shift+Enter 换行
- 欢迎页面：无消息时显示引导语和示例问题

### 2.5 右侧 -- 可视化图表面板 (`ChartPanel/`)

- 使用 `echarts-for-react` 渲染 ECharts 图表
- 图表卡片组件：标题、图表区域、展开/折叠 SQL 和数据表格
- 图表历史列表：当前会话中产生的所有图表，从新到旧排列
- 空状态提示："暂无图表，发送查询后将在此展示"

### 2.6 Mock 数据联调

- 编写 Mock 数据（模拟会话列表、消息流、图表配置）
- 所有 UI 组件通过 Zustand store 消费 Mock 数据
- 验证全部交互流程：新建会话 -> 发送消息 -> 显示 AI 回复 -> 渲染图表

---

## Phase 3: 后端接口实际研发

> 目标：实现全部后端业务逻辑和 API 接口，每个模块可独立通过 Swagger / curl 测试。

### 3.1 大模型接入 (`core/llm.py`)

```python
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    model=os.getenv("LLM_MODEL", "qwen3-max"),
    streaming=True,
)
```

- 通过 OpenAI 兼容模式接入，社区支持好、切换模型方便
- 验证点：调用 LLM 获得流式响应

#### 3.1.1 百炼 Qwen（OpenAI 兼容）— LangChain 消息字段规范

> 依据 `ChatOpenAI` + `https://dashscope.aliyuncs.com/compatible-mode/v1` 实测（如 `qwen3-max`）。**Phase 3 实现 LLM 封装、Agent 工具链、SSE 拆包时必须遵守**，以保证参数与元数据读写一致、可回归。

**环境与配置**

- API Key：使用环境变量 `DASHSCOPE_API_KEY`（代码中禁止硬编码密钥）。
- `base_url`：固定为 `https://dashscope.aliyuncs.com/compatible-mode/v1`。
- `model`：由环境变量 `LLM_MODEL`（或 `Settings.llm_model`）指定；须为当前百炼账号已开通的模型名（如 `qwen3-max`）；业务层只读配置，不魔法字符串散落。

**普通对话 — `stream()`（无工具）**

- 单块 `AIMessageChunk` 常见顶层字段：`content`、`id`、`response_metadata`、`additional_kwargs`、`tool_calls`、`tool_call_chunks`、`invalid_tool_calls`、`usage_metadata` 等。
- **正文**：逐块累加 `content`（字符串增量）；合并多块时使用 LangChain 的 chunk 合并语义（`+`）得到完整 `content`。
- **结束信号**：最后一包或靠后数据包携带 `response_metadata`，至少包含：
  - `finish_reason`（如 `"stop"`）
  - `model_name`（如 `"qwen3-max"`）
- **用量**：流式场景下合并后的 `usage_metadata` **可能为 `null`**（以服务端是否推送 usage 为准）。若产品需要 token 统计，应对照 `response_metadata.token_usage`（若存在）或改用非流式/回调接口补充统计，**禁止**假定流末一定有 `usage_metadata`。

**函数调用 — `invoke()` / `ainvoke()` + `bind_tools()`**

- 当模型选择仅调用工具、不产出自然语言时：**`content` 可能为空字符串 `""`**，**不得以 `content` 是否为空判断调用失败**；应以 **`tool_calls` 是否非空** 为准。
- **`tool_calls`（首选消费字段）**：`list[dict]`，元素规范字段：
  - `name`：`str`，工具名
  - `args`：`dict`，已由 LangChain 解析的 JSON 参数（业务逻辑只读此字段）
  - `id`：`str`，工具调用 id，写入下游 `ToolMessage.tool_call_id` 时必须一致
  - `type`：`"tool_call"`
- **`additional_kwargs.tool_calls`**：OpenAI 原始形态（保留 `function.name`、`function.arguments` 字符串、`id`、`index`）。**业务编排优先使用上一项 `tool_calls`**；仅在排查兼容问题时读原始字段。
- **`response_metadata`**：须识别并允许透传/记录：
  - `finish_reason`：工具调用时为 `"tool_calls"`
  - `model_name`、`id`（chatcmpl 类）、`token_usage`（`prompt_tokens` / `completion_tokens` / `total_tokens` 等）
- **`usage_metadata`**：LangChain 归一化用量（`input_tokens` / `output_tokens` / `total_tokens`、`input_token_details.cache_read` 等），与 `response_metadata.token_usage` 可能并存，**持久化任选其一为主、避免重复相加**。

**函数调用 — `stream()` + `bind_tools()`**

- **分片参数**：`function.arguments` 按块到达时，中间块可能出现 **`invalid_tool_calls`**（无法单独解析的片段），属正常现象；**禁止**将单块 `invalid_tool_calls` 当作致命错误。
- **合并结果**：全部 chunk 合并后，应得到完整 `tool_calls[].args` 与合法 JSON。
- **工具调用 id（强制规范）**：合并流式 chunk 时，**可能出现同一 `id` 被拼接重复**（字符串重复两次）。Phase 3 实现要求：
  - 向模型回传 `ToolMessage` 时 **`tool_call_id` 必须以「首个已携带完整 `id` 的块」为准**，或对 `id` 做规范化（例如 detect 重复后缀并去重）；**禁止**直接使用合并后已明显重复的 `id` 字符串而不校验。
  - **推荐路径**：需要稳定工具闭环时，对「工具决策 + 参数」优先使用 **`ainvoke`/`invoke`**；若必须流式 UX，可对「是否调用工具」走流式、**执行工具前**用一次非流式或首包 id 锚定。

**与 SSE（3.7）的映射约束**

- 推送给前端的 **`token` 事件** payload：仅承载模型自然语言增量，来源为流式 **`content`** 非空块。
- 若后续增加 **`tool_call` / `tool_result` 类 SSE 事件**：`tool_call_id` 与 `name` / `args` 必须与上述 LangChain 字段一致，且遵循本节 **id 去重** 规范，避免前端与后端会话存储不一致。

### 3.2 数据库模块 (`db/`)

- `business_db.py`：`SQLDatabase.from_uri("sqlite:///app/data/business.db")` 连接业务库
- `session_store.py`：异步 SQLite 操作，管理 `sessions` 和 `messages` 两张表
- 初始化脚本：创建示例业务数据（如销售数据表），方便测试
- 表结构：
  - `sessions`：id, title, created_at, updated_at
  - `messages`：id, session_id, role, content, chart_config, sql_query, query_result, created_at

### 3.3 会话管理 API (`api/session.py`)

- `POST /api/sessions` - 创建会话
- `GET /api/sessions` - 获取会话列表
- `PUT /api/sessions/{id}` - 重命名会话
- `DELETE /api/sessions/{id}` - 删除会话
- `GET /api/sessions/{id}/messages` - 获取会话历史消息

### 3.4 上下文记忆 (`core/memory.py`)

- 基于 session_id 加载最近 N 条历史消息构建 LangChain message history
- 多会话独立隔离
- 滑动窗口策略，防止 token 超限

### 3.5 SQL Agent (`core/sql_agent.py`)

- 使用 `SQLDatabaseToolkit` + `create_sql_agent` 构建 Agent
- 只读限制：仅允许 `SELECT` 语句
- Agent 流程：获取表结构 -> 识别相关表 -> 生成 SQL -> 校验 -> 执行 -> 返回结果

### 3.6 图表配置生成 (`core/chart_generator.py`)

- 输入：用户问题 + SQL 查询结果
- LLM 分析数据特征，自动选择图表类型（柱状图/折线图/饼图/散点图）
- 输出：标准 ECharts option JSON
- 通过 Prompt Engineering 确保输出格式稳定

### 3.7 SSE 流式聊天接口 (`api/chat.py`)

- `POST /api/chat/{session_id}/stream` - 核心对话接口
- SSE 事件类型：
  - `thinking` - Agent 思考状态
  - `sql` - 生成的 SQL 语句
  - `sql_result` - 查询结果数据
  - `token` - 流式文字回答
  - `chart` - ECharts 图表配置 JSON
  - `error` - 错误信息
  - `done` - 完成信号
- 验证点：curl 请求流式接口，逐事件接收完整数据

---

## Phase 4: 前后端联调

> 目标：前端去掉 Mock，对接后端真实 API，完成端到端完整流程验证。

### 4.1 SSE 客户端实现 (`services/api.ts`)

- 使用 `fetch` + `ReadableStream` 建立 SSE 连接
- 解析 `data:` 事件流，按 `type` 字段分发处理
- 支持 `AbortController` 中断请求
- 错误重试与异常处理

### 4.2 会话管理对接

- `ChatSidebar` 绑定真实 API：创建/列表/重命名/删除
- 切换会话时从后端加载历史消息
- Zustand store actions 调用 `services/api.ts` 替代 Mock

### 4.3 对话功能对接

- 用户发送消息 -> 调用 `POST /api/chat/{session_id}/stream`
- 流式接收 SSE 事件，实时更新消息列表
- `thinking` 事件 -> 更新状态指示器
- `token` 事件 -> 逐字追加 AI 回复
- `sql` 事件 -> 在消息中展示 SQL 代码块
- 上下文记忆验证：连续多轮对话测试

### 4.4 图表渲染对接

- `chart` 事件 -> 将 ECharts option JSON 推入 ChartPanel
- 实时渲染图表，自动添加到图表历史列表
- 验证图表类型自动匹配的准确性

### 4.5 端到端测试

完整流程验证：

```mermaid
sequenceDiagram
  participant U as 用户
  participant FE as React前端
  participant API as FastAPI
  participant Agent as SQLAgent
  participant LLM as Qwen3
  participant DB as SQLite3

  U->>FE: 输入自然语言问题
  FE->>API: POST /api/chat/{session_id}/stream
  API->>API: 加载会话历史记忆
  API->>Agent: 传入问题+上下文
  Agent->>LLM: 分析问题生成SQL
  API-->>FE: SSE thinking
  Agent->>DB: 执行SQL查询
  API-->>FE: SSE sql
  DB-->>Agent: 返回查询结果
  API-->>FE: SSE sql_result
  Agent->>LLM: 基于结果生成回答
  LLM-->>Agent: 流式tokens
  API-->>FE: SSE token x N
  Agent->>LLM: 生成ECharts配置
  API-->>FE: SSE chart
  API-->>FE: SSE done
  API->>API: 保存消息到会话存储
  FE->>FE: 渲染文字+图表
```

测试场景：
- 新建会话 -> 发送数据查询问题 -> 确认 SQL 执行正确 -> 图表正确渲染
- 多轮追问验证上下文记忆
- 切换会话验证历史加载
- 异常输入验证错误处理

---

## 接口规范（HTTP / SSE）

> 本节为前后端与 Agent 实现的**契约**：路径、方法、请求/响应形状、SSE 帧格式与事件 `type` 枚举。实现以 `app/main.py` 及后续 `api/*.py` 为准；OpenAPI 文档位于 `GET /docs`。

### 环境与 Base URL

| 项 | 开发约定 |
|----|----------|
| 后端 Origin | `http://127.0.0.1:8000`（或 `APP_HOST`/`APP_PORT`） |
| 前端代理 | Vite 将 `/api` 代理到上述后端（Phase 1 已配置） |
| API 前缀 | 业务接口统一以 `/api` 开头（健康检查为 `/api/health`） |
| 字符编码 | 请求/响应 JSON 均为 UTF-8 |
| 鉴权 | 当前 Phase 无用户鉴权；后续若增加，在本节追加 `Authorization` 约定 |

### 通用响应与错误

- **成功**：HTTP 2xx，Body 为 JSON（具体字段见各接口）。
- **校验错误**：HTTP **422**，FastAPI 默认 `{"detail": [...] }`。
- **业务/未找到**：HTTP **404** / **400** 等，Body 建议统一为 `{"detail": "可读说明"}` 或 `{"error": {"code": "...", "message": "..."}}`（Phase 3 选定一种后全文一致）。
- **服务端异常**：HTTP **500**，Body 含 `detail` 或 `message`，**不得**返回堆栈或密钥。

### REST：系统

| 方法 | 路径 | 说明 | 响应 Body（示例字段） |
|------|------|------|------------------------|
| `GET` | `/api/health` | 探活 | `{"status":"ok","service":"chatbi-backend","version":"0.1.0","timestamp":"<ISO8601 UTC>"}` |
| `GET` | `/` | 根信息 | `{"message":"...","docs":"/docs","health":"/api/health"}` |

### REST：会话与消息（`api/session.py` 规划）

| 方法 | 路径 | 说明 | 请求 Body | 响应 Body（约定） |
|------|------|------|-----------|-------------------|
| `POST` | `/api/sessions` | 创建会话 | 可选：`{"title": "新会话"}`；缺省时由服务端生成默认标题 | `{"id": "<uuid>","title":"...","created_at":"...","updated_at":"..."}` |
| `GET` | `/api/sessions` | 会话列表 | — | `{"items": [ Session, ... ]}` 或 `[ Session, ... ]`（Phase 3 选定一种并写死） |
| `PUT` | `/api/sessions/{session_id}` | 重命名 | `{"title": "新标题"}` | 更新后的 `Session` 对象 |
| `DELETE` | `/api/sessions/{session_id}` | 删除会话及关联消息（级联） | — | `204 No Content` 或 `{"ok": true}` |
| `GET` | `/api/sessions/{session_id}/messages` | 历史消息 | 可选 Query：`limit`、`before_id`（分页策略 Phase 3 定稿） | `{"items": [ Message, ... ]}`；单条 `Message` 至少含：`id`, `session_id`, `role`（`user`/`assistant`/`system`）, `content`, `created_at`；若存在图表/SQL 附加字段：`chart_config`, `sql_query`, `query_result`（与 3.2 表结构一致） |

**`Session` 最小字段**：`id`, `title`, `created_at`, `updated_at`。

### SSE：流式对话（`api/chat.py` 规划）

| 项 | 约定 |
|----|------|
| 方法 / 路径 | `POST /api/chat/{session_id}/stream` |
| `Content-Type`（响应） | `text/event-stream`；可选用 `Cache-Control: no-cache`，`Connection: keep-alive` |
| 请求 Body | `{"message": "<用户本轮输入>", "client_message_id": "<可选，前端幂等/重试>"}` |
| 中止 | 客户端断开连接或 `AbortController` 中断 `fetch`；服务端应取消下游 LLM/DB 任务 |

**事件帧格式（每行一条事件）**

- 遵循 [SSE](https://html.spec.whatwg.org/multipage/server-sent-events.html)：每事件可含多行，以**空行**结束一条事件。
- **数据行**：`data: <JSON>\n\n`  
  其中 `<JSON>` 为 UTF-8 JSON 对象，**必须**含字段 **`type`**（字符串，事件类型）。其余字段放在 **`payload`** 对象内（推荐）或与 `type` 平级（若平级，前端解析器须与后端一致）。

**`type` 枚举与 `payload` 约定（与 3.7 对齐）**

| `type` | 说明 | `payload` 建议字段 |
|--------|------|---------------------|
| `thinking` | Agent 阶段提示 | `stage`（如 `analyzing_schema` / `generating_sql` / `executing`）、`message`（可选，人类可读） |
| `sql` | 模型或 Agent 产出的 SQL | `sql`（string） |
| `sql_result` | 只读查询结果摘要 | `rows`（数组，行对象或数组）、`row_count`（number，可选）、`truncated`（boolean，可选） |
| `token` | assistant 自然语言增量 | `delta`（string，**增量**）；或 `text`（若采用全量替换须文档注明，默认增量） |
| `chart` | ECharts option | `option`（object，合法 ECharts option JSON） |
| `error` | 可恢复或不可恢复错误 | `code`（string，可选）、`message`（string） |
| `done` | 本轮结束 | 可选 `payload`: `{"usage": {...}}` 或空对象；之后服务端应关闭流 |

**与 LangChain / 百炼的映射（实现约束）**

- `token` 事件仅来源于流式 **`AIMessageChunk.content`** 非空增量（见 **3.1.1**）。
- 若通过 SSE 暴露工具阶段：事件中的 `tool_call_id`、`name`、参数 JSON 须与 **`AIMessage.tool_calls`** 一致，并遵守 **3.1.1** 中 **`tool_call_id` 去重/锚定** 规范。

### CORS

- 允许来源来自环境变量 `CORS_ORIGINS`（逗号分隔），与 `Settings` 一致；生产环境须收紧，禁止 `*` 携带凭证。

---

## 关键依赖清单

### 后端 (`requirements.txt`)
- `fastapi`, `uvicorn[standard]` - Web 框架
- `langchain`, `langchain-openai`, `langchain-community` - LLM 框架
- `sse-starlette` - SSE 支持
- `pydantic`, `python-dotenv` - 配置与校验
- `aiosqlite` - 异步 SQLite 驱动

### 前端 (`package.json`)
- `react`, `react-dom` - UI 框架
- `vite` - 构建工具
- `echarts`, `echarts-for-react` - 图表渲染
- `zustand` - 状态管理
- `react-markdown` - Markdown 渲染
- `lucide-react` - 图标库

## 后续扩展点（当前不实现）

- 用户认证与权限管理
- 多数据库源支持（MySQL / PostgreSQL）
- 图表导出（PNG/PDF）
- 数据表预览与数据字典管理
- 对话分享功能
