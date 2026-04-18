import { create } from 'zustand'
import type { EChartsOption } from 'echarts'
import type {
  AgentStep,
  ChartConfig,
  ChartDataPreview,
  Message,
  Session,
  SqlResultPayload,
  SSEEnvelope,
} from '../types'
import {
  consumeChatSseStream,
  createSessionApi,
  deleteSessionApi,
  fetchMessages,
  fetchSessions,
  postChatStream,
  updateSessionApi,
} from '../services/api'

let streamAbort: AbortController | null = null

const THINKING_LS_KEY = 'chatbi:thinkingEnabled'
const THINKING_PANEL_LS_KEY = 'chatbi:thinkingPanelOpen'

function readBool(key: string, fallback: boolean): boolean {
  if (typeof window === 'undefined') return fallback
  try {
    const v = window.localStorage.getItem(key)
    if (v == null) return fallback
    return v === '1' || v === 'true'
  } catch {
    return fallback
  }
}

function writeBool(key: string, v: boolean): void {
  if (typeof window === 'undefined') return
  try {
    window.localStorage.setItem(key, v ? '1' : '0')
  } catch {
    /* ignore */
  }
}

function nowIso(): string {
  return new Date().toISOString()
}

export function chartTitleFromOption(option: EChartsOption): string {
  const raw = option && typeof option === 'object' && 'title' in option ? option.title : undefined
  if (typeof raw === 'string') return raw
  if (raw && typeof raw === 'object' && 'text' in raw && typeof (raw as { text?: unknown }).text === 'string') {
    return (raw as { text: string }).text
  }
  return '图表'
}

function sqlResultToDataPreview(qr: unknown): ChartDataPreview | undefined {
  if (!qr || typeof qr !== 'object') return undefined
  const rows = (qr as SqlResultPayload).rows
  if (!Array.isArray(rows) || rows.length === 0) return undefined
  const first = rows[0]
  if (first != null && typeof first === 'object' && !Array.isArray(first)) {
    const cols = Object.keys(first as Record<string, unknown>)
    return {
      columns: cols,
      rows: rows.map((r) =>
        cols.map((c) => (r as Record<string, unknown>)[c] as unknown),
      ) as unknown[][],
    }
  }
  if (Array.isArray(first)) {
    const len = (first as unknown[]).length
    return {
      columns: Array.from({ length: len }, (_, i) => `c${i}`),
      rows: rows as unknown[][],
    }
  }
  return undefined
}

function normalizeChartConfig(raw: unknown): EChartsOption | null {
  if (raw == null || raw === '') return null
  if (typeof raw === 'string') {
    try {
      const o = JSON.parse(raw) as unknown
      if (o && typeof o === 'object' && !Array.isArray(o)) return o as EChartsOption
    } catch {
      return null
    }
    return null
  }
  if (typeof raw === 'object' && !Array.isArray(raw)) return raw as EChartsOption
  return null
}

/** 判断 option.series 是否有可绘制数据。 */
function hasPlottableSeries(option: EChartsOption | null): boolean {
  if (!option) return false
  const s = (option as unknown as { series?: unknown }).series
  if (Array.isArray(s) && s.length > 0) {
    return s.some((it) => {
      if (!it || typeof it !== 'object') return false
      const data = (it as { data?: unknown }).data
      return Array.isArray(data) && data.length > 0
    })
  }
  const ds = (option as unknown as { dataset?: unknown }).dataset
  if (ds && typeof ds === 'object' && !Array.isArray(ds)) {
    const src = (ds as { source?: unknown }).source
    if (Array.isArray(src) && src.length > 1) return true
  }
  if (Array.isArray(ds) && ds.length > 0) {
    const first = ds[0]
    if (first && typeof first === 'object') {
      const src = (first as { source?: unknown }).source
      if (Array.isArray(src) && src.length > 1) return true
    }
  }
  return false
}

/** 从 query_result.rows 兜底生成柱状图，用于历史里被存成空图的消息。 */
function buildFallbackBarFromRows(
  title: string,
  rows: unknown[],
): EChartsOption | null {
  const categories: string[] = []
  const values: number[] = []
  for (const item of rows.slice(0, 50)) {
    if (item && typeof item === 'object' && !Array.isArray(item)) {
      const rec = item as Record<string, unknown>
      const keys = Object.keys(rec)
      if (keys.length === 1 && keys[0] === 'row') continue
      if (keys.length >= 2) {
        categories.push(String(rec[keys[0]]))
        const v = Number(rec[keys[1]])
        values.push(Number.isFinite(v) ? v : 0)
        continue
      }
    }
    if (Array.isArray(item) && item.length >= 2) {
      categories.push(String(item[0]))
      const v = Number(item[1])
      values.push(Number.isFinite(v) ? v : 0)
    }
  }
  if (categories.length === 0) return null
  return {
    title: { text: (title || '统计结果').slice(0, 80) },
    tooltip: { trigger: 'axis' },
    grid: { left: 48, right: 24, top: 40, bottom: 48 },
    xAxis: { type: 'category', data: categories, axisLabel: { rotate: 30 } },
    yAxis: { type: 'value' },
    series: [
      { type: 'bar', name: '数值', data: values, itemStyle: { color: '#38bdf8' } },
    ],
  } as EChartsOption
}

function extractRowsForFallback(qr: unknown): unknown[] {
  if (!qr) return []
  if (Array.isArray(qr)) return qr
  if (typeof qr === 'object') {
    const rows = (qr as { rows?: unknown }).rows
    if (Array.isArray(rows)) return rows
  }
  return []
}

function coerceRenderableOption(
  option: EChartsOption | null,
  qr: unknown,
  titleHint: string,
): EChartsOption | null {
  if (hasPlottableSeries(option)) return option
  const rows = extractRowsForFallback(qr)
  if (rows.length === 0) return null
  const title =
    (option &&
      typeof option === 'object' &&
      (option as { title?: { text?: string } | string }).title &&
      typeof (option as { title?: { text?: string } }).title === 'object'
      ? ((option as { title?: { text?: string } }).title?.text ?? '')
      : '') || titleHint
  return buildFallbackBarFromRows(title, rows)
}

/** 从历史 assistant 消息的 chart_config 还原图表面板列表 */
export function chartsFromMessages(messages: Message[]): ChartConfig[] {
  const out: ChartConfig[] = []
  for (const m of messages) {
    if (m.role !== 'assistant') continue
    const rawOpt = normalizeChartConfig(m.chart_config)
    const titleHint =
      (messages.find(
        (x) =>
          x.role === 'user' &&
          new Date(x.created_at).getTime() <= new Date(m.created_at).getTime(),
      )?.content ?? '').slice(0, 80) || '统计结果'
    const finalOpt = coerceRenderableOption(rawOpt, m.query_result, titleHint)
    if (!finalOpt) continue
    out.push({
      id: `chart-${m.id}`,
      session_id: m.session_id,
      title: chartTitleFromOption(finalOpt),
      option: finalOpt,
      sql: m.sql_query ?? undefined,
      data_preview: sqlResultToDataPreview(m.query_result),
      created_at: m.created_at,
    })
  }
  return out.sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  )
}

function thinkingLabel(payload: { stage?: string; message?: string } | undefined): string {
  if (!payload) return '处理中…'
  if (payload.message) return payload.message
  const map: Record<string, string> = {
    analyzing_schema: '正在分析数据库与上下文…',
    generating_sql: '正在生成 SQL…',
    executing: '正在执行查询…',
    generating_answer: '正在生成回答…',
    generating_chart: '正在生成图表…',
  }
  return (payload.stage && map[payload.stage]) || payload.stage || '处理中…'
}

interface ChatState {
  sessions: Session[]
  currentSessionId: string | null
  messagesBySession: Record<string, Message[]>
  chartsBySession: Record<string, ChartConfig[]>
  isStreaming: boolean
  isHydrating: boolean
  agentStage: string | null
  bootstrapError: string | null
  streamError: string | null
  sidebarLeftCollapsed: boolean
  sidebarRightCollapsed: boolean
  /** 是否启用模型深度思考（reasoning_content） */
  thinkingEnabled: boolean
  /** 每条消息的思考过程面板默认折叠 / 展开 */
  thinkingPanelOpen: boolean

  toggleSidebarLeft: () => void
  toggleSidebarRight: () => void
  setThinkingEnabled: (v: boolean) => void
  toggleThinkingPanel: () => void
  /** 启动时拉会话列表并加载当前会话消息 */
  bootstrap: () => Promise<void>
  createSession: () => Promise<void>
  selectSession: (id: string) => Promise<void>
  renameSession: (id: string, title: string) => Promise<void>
  deleteSession: (id: string) => Promise<void>
  sendMessage: (text: string) => Promise<void>
  cancelStream: () => void
}

export const useChatStore = create<ChatState>((set, get) => ({
  sessions: [],
  currentSessionId: null,
  messagesBySession: {},
  chartsBySession: {},
  isStreaming: false,
  isHydrating: false,
  agentStage: null,
  bootstrapError: null,
  streamError: null,
  sidebarLeftCollapsed: false,
  sidebarRightCollapsed: false,
  thinkingEnabled: readBool(THINKING_LS_KEY, false),
  thinkingPanelOpen: readBool(THINKING_PANEL_LS_KEY, true),

  toggleSidebarLeft: () => set((s) => ({ sidebarLeftCollapsed: !s.sidebarLeftCollapsed })),
  toggleSidebarRight: () => set((s) => ({ sidebarRightCollapsed: !s.sidebarRightCollapsed })),
  setThinkingEnabled: (v: boolean) => {
    writeBool(THINKING_LS_KEY, v)
    set({ thinkingEnabled: v })
  },
  toggleThinkingPanel: () => {
    const next = !get().thinkingPanelOpen
    writeBool(THINKING_PANEL_LS_KEY, next)
    set({ thinkingPanelOpen: next })
  },

  cancelStream: () => {
    streamAbort?.abort()
    streamAbort = null
    set({ isStreaming: false, agentStage: null })
  },

  bootstrap: async () => {
    set({ bootstrapError: null })
    try {
      const sessions = await fetchSessions()
      set({ sessions })
      const cur = get().currentSessionId
      if (sessions.length === 0) {
        set({
          currentSessionId: null,
          messagesBySession: {},
          chartsBySession: {},
        })
        return
      }
      const pick =
        cur && sessions.some((s) => s.id === cur) ? cur : sessions[0].id
      await get().selectSession(pick)
    } catch (e) {
      set({
        bootstrapError: e instanceof Error ? e.message : String(e),
      })
    }
  },

  createSession: async () => {
    try {
      const s = await createSessionApi({})
      set((state) => ({
        sessions: [s, ...state.sessions.filter((x) => x.id !== s.id)],
        currentSessionId: s.id,
        messagesBySession: { ...state.messagesBySession, [s.id]: [] },
        chartsBySession: { ...state.chartsBySession, [s.id]: [] },
        bootstrapError: null,
      }))
    } catch (e) {
      set({
        bootstrapError: e instanceof Error ? e.message : String(e),
      })
    }
  },

  selectSession: async (id: string) => {
    if (!get().sessions.some((s) => s.id === id)) return
    get().cancelStream()
    set({ currentSessionId: id, isHydrating: true, streamError: null })
    try {
      const msgs = await fetchMessages(id)
      const charts = chartsFromMessages(msgs)
      set((state) => ({
        messagesBySession: { ...state.messagesBySession, [id]: msgs },
        chartsBySession: { ...state.chartsBySession, [id]: charts },
      }))
    } catch (e) {
      set({
        streamError: e instanceof Error ? e.message : String(e),
      })
    } finally {
      set({ isHydrating: false })
    }
  },

  renameSession: async (id: string, title: string) => {
    const trimmed = title.trim()
    if (!trimmed) return
    try {
      const updated = await updateSessionApi(id, trimmed)
      set((state) => ({
        sessions: state.sessions.map((s) => (s.id === id ? updated : s)),
        bootstrapError: null,
      }))
    } catch (e) {
      set({
        bootstrapError: e instanceof Error ? e.message : String(e),
      })
    }
  },

  deleteSession: async (id: string) => {
    const { sessions, currentSessionId, messagesBySession, chartsBySession } = get()
    try {
      await deleteSessionApi(id)
    } catch (e) {
      set({
        bootstrapError: e instanceof Error ? e.message : String(e),
      })
      return
    }
    const nextSessions = sessions.filter((s) => s.id !== id)
    const restMessages = { ...messagesBySession }
    delete restMessages[id]
    const restCharts = { ...chartsBySession }
    delete restCharts[id]
    let nextCurrent = currentSessionId
    if (currentSessionId === id) {
      nextCurrent = nextSessions[0]?.id ?? null
    }
    set({
      sessions: nextSessions,
      currentSessionId: nextCurrent,
      messagesBySession: restMessages,
      chartsBySession: restCharts,
    })
    if (nextCurrent) {
      await get().selectSession(nextCurrent)
    }
  },

  sendMessage: async (text: string) => {
    const trimmed = text.trim()
    if (!trimmed) return
    if (get().isStreaming) return

    let sessionId = get().currentSessionId
    if (!sessionId) {
      await get().createSession()
      sessionId = get().currentSessionId
    }
    if (!sessionId) return

    get().cancelStream()
    streamAbort = new AbortController()
    const signal = streamAbort.signal

    const pendingUser: Message = {
      id: `pending-user-${crypto.randomUUID()}`,
      session_id: sessionId,
      role: 'user',
      content: trimmed,
      created_at: nowIso(),
    }
    const streamingId = `streaming-${crypto.randomUUID()}`
    const streamingAssistant: Message = {
      id: streamingId,
      session_id: sessionId,
      role: 'assistant',
      content: '',
      created_at: nowIso(),
    }

    set((state) => ({
      isStreaming: true,
      streamError: null,
      agentStage: '连接模型…',
      sessions: state.sessions.map((s) =>
        s.id === sessionId ? { ...s, updated_at: nowIso() } : s,
      ),
      messagesBySession: {
        ...state.messagesBySession,
        [sessionId]: [
          ...(state.messagesBySession[sessionId] ?? []),
          pendingUser,
          streamingAssistant,
        ],
      },
    }))

    const patchAssistant = (patch: Partial<Message>) => {
      set((state) => {
        const list = [...(state.messagesBySession[sessionId!] ?? [])]
        const idx = list.findIndex((m) => m.id === streamingId)
        if (idx === -1) return state
        list[idx] = { ...list[idx], ...patch }
        return { messagesBySession: { ...state.messagesBySession, [sessionId!]: list } }
      })
    }

    const onSse = async (env: SSEEnvelope) => {
      switch (env.type) {
        case 'thinking':
          set({ agentStage: thinkingLabel(env.payload) })
          break
        case 'sql':
          if (env.payload?.sql) patchAssistant({ sql_query: env.payload.sql })
          break
        case 'sql_result':
          if (env.payload) patchAssistant({ query_result: env.payload as unknown })
          break
        case 'token': {
          const delta = env.payload?.delta ?? env.payload?.text ?? ''
          if (delta) {
            set((state) => {
              const list = [...(state.messagesBySession[sessionId!] ?? [])]
              const idx = list.findIndex((m) => m.id === streamingId)
              if (idx === -1) return state
              const m = list[idx]
              list[idx] = { ...m, content: (m.content || '') + delta }
              return { messagesBySession: { ...state.messagesBySession, [sessionId!]: list } }
            })
          }
          break
        }
        case 'reasoning': {
          const delta = env.payload?.delta ?? ''
          if (delta) {
            set((state) => {
              const list = [...(state.messagesBySession[sessionId!] ?? [])]
              const idx = list.findIndex((m) => m.id === streamingId)
              if (idx === -1) return state
              const m = list[idx]
              list[idx] = { ...m, reasoning: (m.reasoning || '') + delta }
              return { messagesBySession: { ...state.messagesBySession, [sessionId!]: list } }
            })
          }
          break
        }
        case 'agent_step': {
          const steps = env.payload?.steps
          if (Array.isArray(steps) && steps.length > 0) {
            patchAssistant({ agent_steps: steps as AgentStep[] })
          }
          break
        }
        case 'chart': {
          const option = env.payload?.option
          if (option && typeof option === 'object') {
            const asst = get().messagesBySession[sessionId!]?.find((m) => m.id === streamingId)
            const renderable =
              coerceRenderableOption(
                option as EChartsOption,
                asst?.query_result,
                trimmed.slice(0, 80),
              ) ?? (option as EChartsOption)
            const chart: ChartConfig = {
              id: `stream-chart-${crypto.randomUUID().slice(0, 8)}`,
              session_id: sessionId!,
              title: chartTitleFromOption(renderable),
              option: renderable,
              sql: asst?.sql_query ?? undefined,
              data_preview: sqlResultToDataPreview(asst?.query_result),
              created_at: nowIso(),
            }
            set((state) => ({
              chartsBySession: {
                ...state.chartsBySession,
                [sessionId!]: [chart, ...(state.chartsBySession[sessionId!] ?? [])],
              },
            }))
            patchAssistant({
              chart_config: renderable as unknown as Record<string, unknown>,
            })
          }
          break
        }
        case 'error': {
          const msg = env.payload?.message ?? '未知错误'
          const code = env.payload?.code ? `[${env.payload.code}] ` : ''
          set({ streamError: `${code}${msg}` })
          patchAssistant({
            content:
              (get().messagesBySession[sessionId!]?.find((m) => m.id === streamingId)?.content ||
                '') + `\n\n**错误** ${code}${msg}`,
          })
          break
        }
        case 'done':
          break
        default:
          break
      }
    }

    try {
      const res = await postChatStream(
        sessionId,
        { message: trimmed, thinking: get().thinkingEnabled },
        { signal },
      )
      if (!res.ok) {
        const t = await res.text()
        throw new Error(`${res.status} ${t}`)
      }
      await consumeChatSseStream(res, onSse)
    } catch (e) {
      if ((e as Error).name === 'AbortError') {
        set({ agentStage: null, isStreaming: false })
        streamAbort = null
        try {
          const msgs = await fetchMessages(sessionId)
          const charts = chartsFromMessages(msgs)
          set((state) => ({
            messagesBySession: { ...state.messagesBySession, [sessionId]: msgs },
            chartsBySession: { ...state.chartsBySession, [sessionId]: charts },
          }))
        } catch {
          /* ignore */
        }
        return
      }
      const msg = e instanceof Error ? e.message : String(e)
      set({ streamError: msg, isStreaming: false, agentStage: null })
      patchAssistant({
        content:
          (get().messagesBySession[sessionId]?.find((m) => m.id === streamingId)?.content || '') +
          `\n\n**请求失败** ${msg}`,
      })
      return
    } finally {
      streamAbort = null
    }

    try {
      const msgs = await fetchMessages(sessionId)
      const charts = chartsFromMessages(msgs)
      const freshSessions = await fetchSessions()
      set((state) => ({
        isStreaming: false,
        agentStage: null,
        streamError: null,
        sessions: freshSessions,
        messagesBySession: { ...state.messagesBySession, [sessionId]: msgs },
        chartsBySession: { ...state.chartsBySession, [sessionId]: charts },
      }))
    } catch {
      set({ isStreaming: false, agentStage: null })
    }
  },
}))

export function sortedSessions(sessions: Session[]): Session[] {
  return [...sessions].sort(
    (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
  )
}
