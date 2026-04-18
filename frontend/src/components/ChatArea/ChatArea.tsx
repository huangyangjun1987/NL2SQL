import { useEffect, useRef, useState, useCallback } from 'react'
import Markdown from 'react-markdown'
import {
  Brain,
  ChevronDown,
  ChevronRight,
  Loader2,
  OctagonX,
  SendHorizontal,
  Sparkles,
  Wrench,
} from 'lucide-react'
import type { AgentStep, Message } from '../../types'
import { useChatStore } from '../../stores/chatStore'

const SAMPLE_QUESTIONS = [
  '各区域销售额总和是多少？',
  '按产品统计销量与金额',
  '华南地区卖了哪些产品？',
]

export function ChatArea() {
  const currentSessionId = useChatStore((s) => s.currentSessionId)
  const messagesBySession = useChatStore((s) => s.messagesBySession)
  const isStreaming = useChatStore((s) => s.isStreaming)
  const isHydrating = useChatStore((s) => s.isHydrating)
  const agentStage = useChatStore((s) => s.agentStage)
  const streamError = useChatStore((s) => s.streamError)
  const thinkingEnabled = useChatStore((s) => s.thinkingEnabled)
  const thinkingPanelOpen = useChatStore((s) => s.thinkingPanelOpen)
  const toggleThinkingPanel = useChatStore((s) => s.toggleThinkingPanel)
  const sendMessage = useChatStore((s) => s.sendMessage)
  const cancelStream = useChatStore((s) => s.cancelStream)

  const [draft, setDraft] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  const messages = currentSessionId ? messagesBySession[currentSessionId] ?? [] : []

  const scrollToBottom = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [messages, isStreaming, agentStage, scrollToBottom])

  const onSend = () => {
    void sendMessage(draft)
    setDraft('')
  }

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      onSend()
    }
  }

  const showWelcome = messages.length === 0 && !isStreaming && !isHydrating

  const composerDisabled = isStreaming || isHydrating

  return (
    <section className="chat-area">
      <header className="chat-area__header">
        <div className="chat-area__brand">
          <Sparkles size={20} className="chat-area__brand-icon" />
          <div>
            <div className="chat-area__brand-title">ChatBI 问答</div>
            <div className="chat-area__brand-sub">后端 API + SSE 流式（Phase 4）</div>
          </div>
        </div>
      </header>

      <div className="chat-area__body">
        {streamError && (
          <div className="chat-inline-error" role="alert">
            {streamError}
          </div>
        )}
        {isHydrating && (
          <div className="chat-inline-hint">
            <Loader2 size={16} className="spin" /> 正在加载历史消息…
          </div>
        )}
        {showWelcome && (
          <div className="chat-welcome">
            <h2 className="chat-welcome__title">开始一次数据分析对话</h2>
            <p className="chat-welcome__desc">
              用中文描述业务问题；将调用后端 SQL Agent 与百炼模型。若无会话可先输入问题，发送时会自动创建会话。
            </p>
            <div className="chat-welcome__samples">
              {SAMPLE_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  className="chip"
                  onClick={() => {
                    void (async () => {
                      const st = useChatStore.getState()
                      if (!st.currentSessionId) await st.createSession()
                      await useChatStore.getState().sendMessage(q)
                    })()
                  }}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="chat-messages">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`msg ${m.role === 'user' ? 'msg--user' : 'msg--assistant'}`}
            >
              <div className="msg__bubble">
                {m.role === 'assistant' ? (
                  <>
                    <ThinkingBlock
                      message={m}
                      defaultOpen={thinkingPanelOpen}
                      onToggleDefault={toggleThinkingPanel}
                      isStreaming={isStreaming}
                      thinkingEnabled={thinkingEnabled}
                    />
                    <div className="md">
                      {m.content ? (
                        <Markdown>{m.content}</Markdown>
                      ) : (
                        <span className="text-muted">…</span>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="msg__text">{m.content}</div>
                )}
                {m.sql_query && (
                  <details className="msg__details">
                    <summary>SQL</summary>
                    <pre className="msg__pre">{m.sql_query}</pre>
                  </details>
                )}
              </div>
            </div>
          ))}
        </div>

        {isStreaming && (
          <div className="agent-status">
            <Loader2 size={18} className="spin" />
            <span>{agentStage ?? '处理中...'}</span>
            <button
              type="button"
              className="btn btn--ghost agent-status__stop"
              title="停止生成"
              onClick={() => cancelStream()}
            >
              <OctagonX size={16} /> 停止
            </button>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      <footer className="chat-area__footer">
        <div className="composer">
          <textarea
            className="composer__input"
            rows={3}
            placeholder={
              composerDisabled
                ? isHydrating
                  ? '加载中…'
                  : '生成中…'
                : '输入问题，Enter 发送，Shift+Enter 换行'
            }
            value={draft}
            disabled={composerDisabled}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
          />
          <button
            type="button"
            className="btn btn--primary composer__send"
            disabled={composerDisabled || !draft.trim()}
            onClick={onSend}
            title="发送"
          >
            <SendHorizontal size={20} />
          </button>
        </div>
      </footer>
    </section>
  )
}

function stringifyToolInput(input: unknown): string {
  if (input == null) return ''
  if (typeof input === 'string') return input
  try {
    return JSON.stringify(input, null, 2)
  } catch {
    return String(input)
  }
}

interface ThinkingBlockProps {
  message: Message
  defaultOpen: boolean
  onToggleDefault: () => void
  isStreaming: boolean
  thinkingEnabled: boolean
}

function ThinkingBlock({
  message,
  defaultOpen,
  onToggleDefault,
  isStreaming,
  thinkingEnabled,
}: ThinkingBlockProps) {
  const reasoning = (message.reasoning ?? '').trim()
  const steps: AgentStep[] = Array.isArray(message.agent_steps) ? message.agent_steps : []
  const hasContent = reasoning.length > 0 || steps.length > 0
  const isStreamingHere = isStreaming && !message.content && hasContent
  if (!hasContent && !isStreamingHere) {
    if (thinkingEnabled && isStreaming && !message.content) {
      return (
        <div className="thinking-block thinking-block--loading">
          <Loader2 size={14} className="spin" />
          <span>推理中…</span>
        </div>
      )
    }
    return null
  }

  const open = defaultOpen
  const stepCount = steps.length
  const labelBits: string[] = []
  if (reasoning) labelBits.push('深度思考')
  if (stepCount > 0) labelBits.push(`${stepCount} 步执行`)
  const headerLabel = labelBits.join(' · ') || '思考过程'

  return (
    <div className={`thinking-block ${open ? 'thinking-block--open' : ''}`}>
      <button
        type="button"
        className="thinking-block__toggle"
        onClick={onToggleDefault}
        title={open ? '折叠思考过程' : '展开思考过程'}
      >
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        <Brain size={14} />
        <span>{headerLabel}</span>
        {isStreamingHere && <Loader2 size={12} className="spin" />}
      </button>
      {open && (
        <div className="thinking-block__body">
          {reasoning && (
            <div className="thinking-block__section">
              <div className="thinking-block__sec-title">
                <Brain size={13} /> 模型推理
              </div>
              <div className="thinking-block__reasoning">{reasoning}</div>
            </div>
          )}
          {stepCount > 0 && (
            <div className="thinking-block__section">
              <div className="thinking-block__sec-title">
                <Wrench size={13} /> Agent 执行步骤（{stepCount}）
              </div>
              <ol className="thinking-block__steps">
                {steps.map((st, i) => {
                  const tin = stringifyToolInput(st.tool_input)
                  const log = (st.log ?? '').trim()
                  const obs = (st.observation ?? '').trim()
                  return (
                    <li key={i} className="thinking-block__step">
                      <div className="thinking-block__step-head">
                        <span className="thinking-block__step-idx">#{i + 1}</span>
                        <span className="thinking-block__step-tool">
                          {st.tool || '(tool)'}
                        </span>
                      </div>
                      {log && <div className="thinking-block__step-log">{log}</div>}
                      {tin && (
                        <pre className="thinking-block__step-input">{tin}</pre>
                      )}
                      {obs && (
                        <pre className="thinking-block__step-obs">{obs}</pre>
                      )}
                    </li>
                  )
                })}
              </ol>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
