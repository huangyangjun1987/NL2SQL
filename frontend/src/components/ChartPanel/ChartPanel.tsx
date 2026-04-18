import { useMemo, useState } from 'react'
import ReactECharts from 'echarts-for-react'
import { BarChart3, ChevronDown, ChevronUp, PanelRightClose, PanelRight } from 'lucide-react'
import type { ChartConfig } from '../../types'
import { useChatStore } from '../../stores/chatStore'

export function ChartPanel() {
  const currentSessionId = useChatStore((s) => s.currentSessionId)
  const chartsBySession = useChatStore((s) => s.chartsBySession)
  const sidebarRightCollapsed = useChatStore((s) => s.sidebarRightCollapsed)
  const toggleSidebarRight = useChatStore((s) => s.toggleSidebarRight)

  const charts = useMemo(() => {
    if (!currentSessionId) return []
    return [...(chartsBySession[currentSessionId] ?? [])].sort(
      (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
    )
  }, [chartsBySession, currentSessionId])

  if (sidebarRightCollapsed) {
    return (
      <aside className="chart-panel chart-panel--collapsed">
        <button
          type="button"
          className="icon-btn icon-btn--ghost"
          title="展开图表面板"
          onClick={toggleSidebarRight}
        >
          <PanelRight size={20} />
        </button>
        <div className="chart-panel__collapsed-label">图表</div>
      </aside>
    )
  }

  return (
    <aside className="chart-panel">
      <div className="chart-panel__header">
        <div className="chart-panel__title-row">
          <BarChart3 size={18} />
          <span className="chart-panel__title">可视化</span>
        </div>
        <button
          type="button"
          className="icon-btn icon-btn--ghost"
          title="收起图表面板"
          onClick={toggleSidebarRight}
        >
          <PanelRightClose size={18} />
        </button>
      </div>

      <div className="chart-panel__scroll">
        {charts.length === 0 ? (
          <div className="empty-hint chart-panel__empty">
            暂无图表，发送查询后将在此展示
          </div>
        ) : (
          charts.map((c) => <ChartCard key={c.id} chart={c} />)
        )}
      </div>
    </aside>
  )
}

function ChartCard({ chart }: { chart: ChartConfig }) {
  const [open, setOpen] = useState(false)

  return (
    <article className="chart-card">
      <header className="chart-card__head">
        <h3 className="chart-card__title">{chart.title}</h3>
        <span className="chart-card__time">
          {new Date(chart.created_at).toLocaleString()}
        </span>
      </header>
      <div className="chart-card__canvas">
        <ReactECharts
          option={chart.option}
          style={{ height: 260, width: '100%' }}
          opts={{ renderer: 'canvas' }}
          notMerge
          lazyUpdate
        />
      </div>
      {(chart.sql || chart.data_preview) && (
        <div className="chart-card__extra">
          <button
            type="button"
            className="chart-card__toggle"
            onClick={() => setOpen(!open)}
          >
            {open ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            SQL / 数据
          </button>
          {open && (
            <div className="chart-card__drawer">
              {chart.sql && (
                <div className="chart-card__block">
                  <div className="chart-card__label">SQL</div>
                  <pre className="msg__pre">{chart.sql}</pre>
                </div>
              )}
              {chart.data_preview && (
                <div className="chart-card__block">
                  <div className="chart-card__label">数据预览</div>
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          {chart.data_preview.columns.map((col) => (
                            <th key={col}>{col}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {chart.data_preview.rows.map((row, i) => (
                          <tr key={i}>
                            {row.map((cell, j) => (
                              <td key={j}>{String(cell)}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </article>
  )
}
