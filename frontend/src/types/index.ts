import type { EChartsOption } from 'echarts'

/** 与后端 MessageOut.role 一致 */
export type MessageRole = 'user' | 'assistant' | 'system'

/** 对齐后端 SessionOut */
export interface Session {
  id: string
  title: string
  created_at: string
  updated_at: string
}

/** SQL Agent 中间步骤（与后端 AgentStep 对齐） */
export interface AgentStep {
  tool?: string | null
  tool_input?: unknown
  log?: string | null
  observation?: string | null
}

/** 对齐后端 MessageOut */
export interface Message {
  id: string
  session_id: string
  role: MessageRole
  content: string
  created_at: string
  chart_config?: Record<string, unknown> | null
  sql_query?: string | null
  /** 对齐后端：多为 { rows, row_count?, truncated? } 或历史结构 */
  query_result?: unknown
  /** 模型 reasoning_content 累积文本 */
  reasoning?: string | null
  /** SQL Agent 思考与执行步骤 */
  agent_steps?: AgentStep[] | null
}

/** 对齐后端 SessionsListResponse */
export interface SessionsListResponse {
  items: Session[]
}

/** 对齐后端 MessagesListResponse */
export interface MessagesListResponse {
  items: Message[]
}

/** 对齐后端 ChatStreamRequest */
export interface ChatStreamRequest {
  message: string
  client_message_id?: string | null
  /** 是否启用深度思考（reasoning_content） */
  thinking?: boolean
}

/** SSE sql_result.payload 常见形状 */
export interface SqlResultPayload {
  rows: unknown[]
  row_count?: number
  truncated?: boolean
}

export interface ChartDataPreview {
  columns: string[]
  rows: unknown[][]
}

/** 前端图表面板用（由 chart SSE / 历史消息拼装，字段名与后端 JSON 风格一致） */
export interface ChartConfig {
  id: string
  session_id: string
  title: string
  option: EChartsOption
  sql?: string
  data_preview?: ChartDataPreview
  created_at: string
}

export type SSEEventType =
  | 'thinking'
  | 'sql'
  | 'sql_result'
  | 'token'
  | 'reasoning'
  | 'agent_step'
  | 'chart'
  | 'error'
  | 'done'

/** 后端 SSE 每帧：`data: {"type":"...","payload":{...}}` */
export type SSEEnvelope =
  | { type: 'thinking'; payload?: { stage?: string; message?: string } }
  | { type: 'sql'; payload?: { sql: string } }
  | { type: 'sql_result'; payload?: SqlResultPayload }
  | { type: 'token'; payload?: { delta?: string; text?: string } }
  | { type: 'reasoning'; payload?: { delta?: string } }
  | { type: 'agent_step'; payload?: { steps: AgentStep[] } }
  | { type: 'chart'; payload?: { option: EChartsOption } }
  | { type: 'error'; payload?: { code?: string; message: string } }
  | { type: 'done'; payload?: Record<string, unknown> }
