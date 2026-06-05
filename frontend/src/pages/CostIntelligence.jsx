import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'

const COLORS = ['#6366f1', '#10b981', '#f59e0b', '#ef4444', '#3b82f6']

export default function CostIntelligence() {
  const [data, setData] = useState(null)
  const [days, setDays] = useState(7)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    fetch(`/api/costs/?days=${days}`)
      .then((r) => r.json())
      .then((d) => { setData(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [days])

  if (loading) return <div className="text-gray-500 text-sm mt-20 text-center">Loading cost data...</div>

  return (
    <div className="max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-gray-100">Cost Intelligence</h1>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="bg-argus-panel border border-argus-border rounded px-3 py-1.5 text-sm text-gray-300"
        >
          {[1, 7, 14, 30].map((d) => (
            <option key={d} value={d}>{d}d</option>
          ))}
        </select>
      </div>

      {/* Headline numbers */}
      <div className="grid grid-cols-2 gap-4 mb-6">
        <div className="bg-argus-panel border border-argus-border rounded-lg p-4">
          <div className="text-xs text-gray-500 mb-1">{days}-day spend</div>
          <div className="text-2xl font-bold text-argus-accent">${data?.total_usd ?? '—'}</div>
        </div>
        <div className="bg-argus-panel border border-argus-border rounded-lg p-4">
          <div className="text-xs text-gray-500 mb-1">Projected monthly</div>
          <div className="text-2xl font-bold text-argus-yellow">${data?.projected_monthly_usd ?? '—'}</div>
        </div>
      </div>

      {/* Bar chart */}
      {data?.agents?.length > 0 && (
        <div className="bg-argus-panel border border-argus-border rounded-lg p-4 mb-6">
          <div className="text-xs text-gray-500 mb-3">Spend by agent (USD)</div>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={data.agents} margin={{ top: 0, right: 0, bottom: 0, left: 0 }}>
              <XAxis dataKey="name" tick={{ fill: '#6b7280', fontSize: 10 }} />
              <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip
                contentStyle={{ background: '#111827', border: '1px solid #1f2937', color: '#e5e7eb' }}
              />
              <Bar dataKey="cost_usd" radius={[3, 3, 0, 0]}>
                {data.agents.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Recommendations */}
      {data?.recommendations?.length > 0 && (
        <div className="bg-argus-panel border border-argus-border rounded-lg p-4">
          <div className="text-xs text-gray-500 mb-3">Optimisation Recommendations</div>
          {data.recommendations.map((rec, i) => (
            <div key={i} className="flex gap-2 text-sm text-gray-300 mb-2">
              <span className="text-argus-accent mt-0.5">→</span>
              <span>{rec}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
