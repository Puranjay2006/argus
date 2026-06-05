import { useEffect, useState } from 'react'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'

export default function ArgusItself() {
  const [stats, setStats] = useState(null)
  const [history, setHistory] = useState([])
  const [reflectResult, setReflectResult] = useState(null)
  const [reflecting, setReflecting] = useState(false)

  useEffect(() => {
    fetch('/api/argus/stats').then((r) => r.json()).then(setStats).catch(() => {})
    fetch('/api/argus/history?limit=20').then((r) => r.json()).then(setHistory).catch(() => {})
  }, [])

  async function runReflect() {
    setReflecting(true)
    setReflectResult(null)
    try {
      const r = await fetch('/api/argus/reflect', { method: 'POST' })
      setReflectResult(await r.json())
    } finally {
      setReflecting(false)
    }
  }

  const chartData = history.slice().reverse().map((inv, i) => ({
    i: i + 1,
    confidence: inv.confidence,
    toolCalls: inv.tool_calls?.length ?? 0,
  }))

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-xl font-bold mb-6 text-gray-100">Argus Self-Report</h1>

      {/* Stats grid */}
      <div className="grid grid-cols-4 gap-3 mb-6">
        {[
          { label: 'Validated', value: stats?.validated ?? '—' },
          { label: 'Correct', value: stats?.correct ?? '—' },
          { label: 'Accuracy', value: stats?.accuracy != null ? `${stats.accuracy}%` : '—' },
          { label: 'Avg tool calls', value: stats?.avg_tool_calls ?? '—' },
        ].map(({ label, value }) => (
          <div key={label} className="bg-argus-panel border border-argus-border rounded-lg p-3 text-center">
            <div className="text-xs text-gray-500 mb-1">{label}</div>
            <div className="text-xl font-bold text-argus-accent">{value}</div>
          </div>
        ))}
      </div>

      {/* Confidence over time */}
      {chartData.length > 0 && (
        <div className="bg-argus-panel border border-argus-border rounded-lg p-4 mb-6">
          <div className="text-xs text-gray-500 mb-3">Confidence over last {chartData.length} investigations</div>
          <ResponsiveContainer width="100%" height={150}>
            <LineChart data={chartData}>
              <XAxis dataKey="i" hide />
              <YAxis domain={[0, 100]} tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip
                contentStyle={{ background: '#111827', border: '1px solid #1f2937', color: '#e5e7eb' }}
              />
              <Line type="monotone" dataKey="confidence" stroke="#6366f1" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Self-reflect button */}
      <button
        onClick={runReflect}
        disabled={reflecting}
        className="px-5 py-2 bg-argus-accent text-white rounded text-sm hover:bg-argus-accent-glow transition disabled:opacity-40 mb-6"
      >
        {reflecting ? 'Reflecting...' : 'Run Self-Reflection'}
      </button>

      {reflectResult && (
        <div className="bg-argus-panel border border-argus-border rounded-lg p-5">
          <div className="flex justify-between items-center mb-3">
            <div className="text-sm font-bold text-gray-200">Self-Reflection Report</div>
            <div className="text-xs text-argus-accent">
              efficiency: {reflectResult.efficiency_rating}/10
            </div>
          </div>

          {reflectResult.improvement_plan?.length > 0 && (
            <div>
              <div className="text-xs text-gray-500 mb-2">Improvement Plan</div>
              {reflectResult.improvement_plan.map((item, i) => (
                <div key={i} className="flex gap-2 text-sm text-gray-300 mb-2">
                  <span className="text-argus-green">{i + 1}.</span>
                  <span>{item}</span>
                </div>
              ))}
            </div>
          )}

          {reflectResult.issues_found?.length > 0 && (
            <div className="mt-4">
              <div className="text-xs text-gray-500 mb-2">Issues Found ({reflectResult.issues_found.length})</div>
              {reflectResult.issues_found.map((issue, i) => (
                <div key={i} className="text-xs text-gray-400 mb-1 border-l-2 border-argus-yellow pl-2">
                  <span className="text-argus-yellow">{issue.type}</span>: {issue.detail}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
