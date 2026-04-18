import { useEffect, useRef, useState } from 'react'
import {
  Brain,
  MessageSquarePlus,
  MoreHorizontal,
  PanelLeft,
  PanelLeftClose,
  Pencil,
  Trash2,
} from 'lucide-react'
import { sortedSessions, useChatStore } from '../../stores/chatStore'

export function ChatSidebar() {
  const sessions = useChatStore((s) => s.sessions)
  const currentSessionId = useChatStore((s) => s.currentSessionId)
  const sidebarLeftCollapsed = useChatStore((s) => s.sidebarLeftCollapsed)
  const thinkingEnabled = useChatStore((s) => s.thinkingEnabled)
  const setThinkingEnabled = useChatStore((s) => s.setThinkingEnabled)
  const createSession = useChatStore((s) => s.createSession)
  const selectSession = useChatStore((s) => s.selectSession)
  const renameSession = useChatStore((s) => s.renameSession)
  const deleteSession = useChatStore((s) => s.deleteSession)
  const toggleSidebarLeft = useChatStore((s) => s.toggleSidebarLeft)

  const [menuId, setMenuId] = useState<string | null>(null)
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [renameDraft, setRenameDraft] = useState('')
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (!menuRef.current?.contains(e.target as Node)) setMenuId(null)
    }
    document.addEventListener('click', onDocClick)
    return () => document.removeEventListener('click', onDocClick)
  }, [])

  if (sidebarLeftCollapsed) {
    return (
      <aside className="chat-sidebar chat-sidebar--collapsed">
        <button
          type="button"
          className="icon-btn icon-btn--ghost"
          title="展开会话列表"
          onClick={toggleSidebarLeft}
        >
          <PanelLeft size={20} />
        </button>
        <button
          type="button"
          className="icon-btn icon-btn--primary chat-sidebar__fab"
          title="新建会话"
          onClick={() => void createSession()}
        >
          <MessageSquarePlus size={20} />
        </button>
        <button
          type="button"
          className={`icon-btn ${thinkingEnabled ? 'icon-btn--primary' : 'icon-btn--ghost'}`}
          title={thinkingEnabled ? '关闭深度思考' : '开启深度思考'}
          onClick={() => setThinkingEnabled(!thinkingEnabled)}
        >
          <Brain size={18} />
        </button>
      </aside>
    )
  }

  const ordered = sortedSessions(sessions)

  return (
    <aside className="chat-sidebar">
      <div className="chat-sidebar__header">
        <span className="chat-sidebar__title">会话</span>
        <div className="chat-sidebar__header-actions">
          <button
            type="button"
            className="icon-btn icon-btn--ghost"
            title="收起侧栏"
            onClick={toggleSidebarLeft}
          >
            <PanelLeftClose size={18} />
          </button>
        </div>
      </div>

      <button type="button" className="btn btn--primary chat-sidebar__new" onClick={() => void createSession()}>
        <MessageSquarePlus size={18} />
        新建会话
      </button>

      <label className={`thinking-toggle ${thinkingEnabled ? 'thinking-toggle--on' : ''}`}>
        <span className="thinking-toggle__label">
          <Brain size={16} />
          深度思考
        </span>
        <input
          type="checkbox"
          className="thinking-toggle__input"
          checked={thinkingEnabled}
          onChange={(e) => setThinkingEnabled(e.target.checked)}
        />
        <span className="thinking-toggle__switch" aria-hidden />
      </label>
      <div className="thinking-toggle__hint">
        {thinkingEnabled
          ? '显示 SQL Agent 执行步骤；若模型支持 reasoning（如 qwen-plus、qwen3-thinking），亦会显示模型推理。'
          : '仅显示最终答案（可随时开启）'}
      </div>

      <div className="chat-sidebar__list" ref={menuRef}>
        {ordered.length === 0 ? (
          <div className="empty-hint">暂无会话，点击上方按钮开始</div>
        ) : (
          ordered.map((s) => {
            const active = s.id === currentSessionId
            const isMenu = menuId === s.id
            const isRename = renamingId === s.id
            return (
              <div
                key={s.id}
                className={`session-row ${active ? 'session-row--active' : ''}`}
                onClick={() => {
                  if (!isRename) void selectSession(s.id)
                }}
              >
                <div className="session-row__main">
                  {isRename ? (
                    <input
                      className="session-row__input"
                      value={renameDraft}
                      autoFocus
                      onClick={(e) => e.stopPropagation()}
                      onChange={(e) => setRenameDraft(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          void renameSession(s.id, renameDraft)
                          setRenamingId(null)
                        }
                        if (e.key === 'Escape') setRenamingId(null)
                      }}
                      onBlur={() => {
                        if (renameDraft.trim()) void renameSession(s.id, renameDraft)
                        setRenamingId(null)
                      }}
                    />
                  ) : (
                    <>
                      <div className="session-row__title">{s.title}</div>
                      <div className="session-row__meta">
                        {new Date(s.updated_at).toLocaleString(undefined, {
                          month: 'short',
                          day: 'numeric',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </div>
                    </>
                  )}
                </div>
                {!isRename && (
                  <div className="session-row__menu-wrap">
                    <button
                      type="button"
                      className="icon-btn icon-btn--ghost session-row__kebab"
                      title="更多"
                      onClick={(e) => {
                        e.stopPropagation()
                        setMenuId(isMenu ? null : s.id)
                      }}
                    >
                      <MoreHorizontal size={18} />
                    </button>
                    {isMenu && (
                      <div className="session-menu" role="menu">
                        <button
                          type="button"
                          className="session-menu__item"
                          onClick={(e) => {
                            e.stopPropagation()
                            setMenuId(null)
                            setRenamingId(s.id)
                            setRenameDraft(s.title)
                          }}
                        >
                          <Pencil size={14} /> 重命名
                        </button>
                        <button
                          type="button"
                          className="session-menu__item session-menu__item--danger"
                          onClick={(e) => {
                            e.stopPropagation()
                            setMenuId(null)
                            if (window.confirm(`删除会话「${s.title}」？`)) void deleteSession(s.id)
                          }}
                        >
                          <Trash2 size={14} /> 删除
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })
        )}
      </div>
    </aside>
  )
}
