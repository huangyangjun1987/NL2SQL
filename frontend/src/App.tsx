import { useEffect } from 'react'
import { ChatSidebar } from './components/ChatSidebar/ChatSidebar'
import { ChatArea } from './components/ChatArea/ChatArea'
import { ChartPanel } from './components/ChartPanel/ChartPanel'
import { useChatStore } from './stores/chatStore'

let appBootstrapped = false

function App() {
  const sidebarLeftCollapsed = useChatStore((s) => s.sidebarLeftCollapsed)
  const sidebarRightCollapsed = useChatStore((s) => s.sidebarRightCollapsed)
  const bootstrapError = useChatStore((s) => s.bootstrapError)
  const bootstrap = useChatStore((s) => s.bootstrap)

  useEffect(() => {
    if (appBootstrapped) return
    appBootstrapped = true
    void bootstrap()
  }, [bootstrap])

  const leftW = sidebarLeftCollapsed ? 52 : 250
  const rightW = sidebarRightCollapsed ? 52 : 400

  return (
    <div className="app-root">
      {bootstrapError && (
        <div className="app-banner app-banner--error" role="alert">
          无法连接后端：{bootstrapError}（请确认已启动 FastAPI 且 Vite 代理 /api 可用）
        </div>
      )}
      <div
        className="app-shell"
        style={{
          gridTemplateColumns: `${leftW}px minmax(0, 1fr) ${rightW}px`,
        }}
      >
        <ChatSidebar />
        <ChatArea />
        <ChartPanel />
      </div>
    </div>
  )
}

export default App
