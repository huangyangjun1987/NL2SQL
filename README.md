# ChatBI 智能数据分析助手

基于 **LangChain + FastAPI + React** 构建的自然语言驱动数据分析系统。用户通过对话提问，后端由阿里云百炼 Qwen3 大模型生成 SQL、查询业务库并自动生成 ECharts 图表配置，前端实时渲染。

> 当前进度：**Phase 1** 前后端基础框架搭建完成。

## 目录结构

```
fufan_vibecoding_ChatBI/
├── backend/           # FastAPI + LangChain 后端
│   ├── app/
│   │   ├── main.py            # FastAPI 入口（CORS、/api/health）
│   │   ├── config.py          # pydantic-settings 统一配置
│   │   ├── api/               # 路由层（Phase 3 起实现）
│   │   ├── core/              # LLM / SQL Agent / 图表生成
│   │   ├── models/            # Pydantic schemas
│   │   ├── db/                # 业务库 + 会话存储
│   │   └── data/              # SQLite 数据文件目录
│   ├── requirements.txt
│   ├── .env.example
│   └── .env
├── frontend/          # Vite + React + TypeScript 前端
│   ├── src/
│   │   ├── App.tsx            # Phase 1 健康检查演示页
│   │   ├── main.tsx
│   │   ├── components/        # (Phase 2) UI 组件
│   │   ├── services/          # (Phase 4) API 与 SSE 封装
│   │   ├── stores/            # (Phase 2) Zustand store
│   │   └── types/             # (Phase 2) TypeScript 类型
│   ├── vite.config.ts         # /api -> http://localhost:8000 代理
│   └── package.json
└── README.md
```

## Phase 1 本地启动

### 1. 后端（推荐 Python 3.12；须与 LangChain SQL Agent 兼容）

```bash
cd backend
# Windows（已安装 py 启动器时推荐固定 3.12）
py -3.12 -m venv .venv
# 或未安装 py：使用本机 python3.12 可执行文件
# python3.12 -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt

# 复制 .env 模板并填写 DashScope API Key（后续 Phase 使用）
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

验证点：

- `GET http://localhost:8000/api/health` 返回 `{"status":"ok", ...}`
- Swagger 文档：`http://localhost:8000/docs`

### 2. 前端（Node.js 18+）

```bash
cd frontend
npm install
npm run dev
```

浏览器访问 `http://localhost:5173/` 可看到 Phase 1 演示页，页面会自动调用 `/api/health` 验证代理联通。

## 技术栈

### 后端

- FastAPI 0.115 · uvicorn
- LangChain 0.3 · langchain-openai · langchain-community
- sse-starlette · pydantic v2 · pydantic-settings
- aiosqlite · python-dotenv

### 前端

- React 19 · TypeScript · Vite 8
- echarts + echarts-for-react
- zustand · react-markdown · lucide-react

## 环境变量

参考 `backend/.env.example`：

| 变量 | 说明 |
|---|---|
| `DASHSCOPE_API_KEY` | 阿里云百炼 API Key（Phase 3 起必需） |
| `LLM_BASE_URL` | OpenAI 兼容模式网关，默认指向百炼 |
| `LLM_MODEL` | 模型名，默认 `qwen3-plus` |
| `APP_HOST` / `APP_PORT` | 后端监听地址/端口 |
| `BUSINESS_DB_PATH` / `SESSION_DB_PATH` | SQLite 文件路径（相对 `backend/`） |
| `CORS_ORIGINS` | 允许的前端来源，逗号分隔 |

## 后续阶段

- **Phase 2** 前端 UI 研发（三栏布局、会话管理、对话区、图表面板、Mock 联调）
- **Phase 3** 后端业务接口（大模型、数据库、会话 API、记忆、SQL Agent、图表生成、SSE）
- **Phase 4** 前后端联调与端到端测试
