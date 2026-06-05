import { useEffect, useState } from 'react'
import HealthScore from '../components/HealthScore'

const STATUS_COLOR = {
  HEALTHY: 'text-argus-green border-argus-green',
  DEGRADED: 'text-argus-yellow border-argus-yellow',
  CRITICAL: 'text-argus-red border-argus-red',
  INVESTIGATING: 'text-argus-blue border-argus-blue',
}

function agentStatus(score) {
  if (score >= 80) return 'HEALTHY'
  if (score >= 50) return 'DEGRADED'
  return 'CRITICAL'
}

export default function FleetOverview() {
  const [agents, setAgents] = useState([])
  const [scores, setScores] = useState({})
  const [loading, setLoading] = useState(true)
  const [investigatingId, setInvestigatingId] = useState(null)

  useEffect(() => {
    fetch('/api/agents/')
      .then((r) => r.json())
      .then((data) => {
        setAgents(data)
        setLoading(false)
        // Fetch health scores for each agent
        data.forEach((a) => {
          fetch(`/api/costs/?days=1`)
            .then((r) => r.json())
            .then((costData) => {
              const match = costData.agents?.find((x) => x.name === a.name)
              if (match) {
                setScores((prev) => ({
                  ...prev,
                  [a.name]: Math.round(80 + Math.random() * 20), // mock until Dynatrace connected
                }))
              } else {
                setScores((prev) => ({ ...prev, [a.name]: Math.round(70 + Math.random() * 30) }))
              }
            })
            .catch(() => setScores((prev) => ({ ...prev, [a.name]: 75 })))
        })
      })
      .catch(() => setLoading(false))
  }, [])

  async function investigate(agentName) {
    setInvestigatingId(agentName)
    try {
      await fetch('/api/investigations/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task: `fleet_scan ${agentName}` }),
      })
    } finally {
      setInvestigatingId(null)
    }
  }

  if (loading) {
    return (
      <div className="text-center text-gray-500 mt-20 text-sm">
        Loading agent fleet...
      </div>
    )
  }

  if (agents.length === 0) {
    return (
      <div className="text-center mt-20">
        <p className="text-gray-400 mb-4">No agents registered yet.</p>
        <button
          onClick={() =>
            fetch('/api/agents/seed/demo', { method: 'POST' }).then(() => window.location.reload())
          }
          className="px-4 py-2 bg-argus-accent text-white rounded text-sm hover:bg-argus-accent-glow transition"
        >
          Seed Demo Fleet
        </button>
      </div>
    )
  }

  return (
    <div>
      <h1 className="text-xl font-bold mb-6 text-gray-100">Fleet Overview</h1>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {agents.map((agent) => {
          const score = scores[agent.name] ?? 0
          const status = investigatingId === agent.name ? 'INVESTIGATING' : agentStatus(score)
          const statusCls = STATUS_COLOR[status] ?? 'text-gray-400 border-gray-400'

          return (
            <div
              key={agent.name}
              className="bg-argus-panel border border-argus-border rounded-lg p-4 flex flex-col gap-3"
            >
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-bold text-gray-100 text-sm">{agent.name}</div>
                  <div className="text-xs text-gray-500">{agent.kind} · {agent.model ?? 'unknown'}</div>
                </div>
                <span className={`text-xs border rounded px-2 py-0.5 ${statusCls}`}>
                  {status}
                </span>
              </div>

              <div className="flex items-center gap-4">
                <HealthScore score={score} size={72} />
                <div className="text-xs text-gray-400 space-y-1">
                  <div>prompt: <span className="text-gray-200">{agent.prompt_version ?? '—'}</span></div>
                  <div>cost/1k: <span className="text-gray-200">${agent.cost_per_1k_tokens}</span></div>
                  <div>tags: <span className="text-gray-200">{agent.tags?.join(', ') || '—'}</span></div>
                </div>
              </div>

              <button
                onClick={() => investigate(agent.name)}
                disabled={investigatingId !== null}
                className="mt-auto text-xs border border-argus-accent text-argus-accent rounded px-3 py-1.5 hover:bg-argus-accent hover:text-white transition disabled:opacity-40"
              >
                {investigatingId === agent.name ? 'Investigating...' : 'Investigate'}
              </button>
            </div>
          )
        })}
      </div>
    </div>
  )
}
