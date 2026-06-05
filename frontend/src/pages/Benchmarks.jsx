import { useEffect, useState } from 'react'

export default function Benchmarks() {
  const [agents, setAgents] = useState([])
  const [selected, setSelected] = useState([])
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    fetch('/api/agents/').then((r) => r.json()).then(setAgents).catch(() => {})
  }, [])

  function toggle(name) {
    setSelected((prev) =>
      prev.includes(name) ? prev.filter((x) => x !== name) : [...prev, name]
    )
  }

  async function runBenchmark() {
    if (selected.length < 2) return alert('Select at least 2 agents.')
    setLoading(true)
    setResult(null)
    try {
      const r = await fetch('/api/benchmarks/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_ids: selected }),
      })
      setResult(await r.json())
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-xl font-bold mb-6 text-gray-100">Benchmark Arena</h1>

      <div className="mb-4">
        <p className="text-sm text-gray-400 mb-3">Select agents to compare (2+):</p>
        <div className="flex flex-wrap gap-2">
          {agents.map((a) => (
            <button
              key={a.name}
              onClick={() => toggle(a.name)}
              className={`text-sm px-3 py-1.5 rounded border transition ${
                selected.includes(a.name)
                  ? 'border-argus-accent bg-argus-accent text-white'
                  : 'border-argus-border text-gray-400 hover:border-argus-accent'
              }`}
            >
              {a.name}
            </button>
          ))}
        </div>
      </div>

      <button
        onClick={runBenchmark}
        disabled={loading || selected.length < 2}
        className="px-5 py-2 bg-argus-accent text-white rounded text-sm hover:bg-argus-accent-glow transition disabled:opacity-40 mb-6"
      >
        {loading ? 'Benchmarking...' : 'Run Benchmark'}
      </button>

      {result && (
        <div className="bg-argus-panel border border-argus-border rounded-lg p-5">
          {result.winner && (
            <div className="mb-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Winner</div>
              <div className="text-2xl font-bold text-argus-green">{result.winner}</div>
              <div className="text-sm text-gray-400">composite score: {result.winner_score}</div>
            </div>
          )}

          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-gray-500 border-b border-argus-border">
                <th className="text-left py-2">Agent</th>
                <th className="text-right py-2">Latency Score</th>
                <th className="text-right py-2">Error Score</th>
                <th className="text-right py-2">Token Score</th>
                <th className="text-right py-2">Composite</th>
              </tr>
            </thead>
            <tbody>
              {result.agents?.map((agentId) => (
                <tr key={agentId} className="border-b border-argus-border">
                  <td className="py-2 text-gray-200 font-mono text-xs">{agentId}</td>
                  <td className="text-right py-2 text-argus-blue">{result.scores?.latency?.[agentId] ?? '—'}</td>
                  <td className="text-right py-2 text-argus-green">{result.scores?.error_rate?.[agentId] ?? '—'}</td>
                  <td className="text-right py-2 text-argus-yellow">{result.scores?.tokens?.[agentId] ?? '—'}</td>
                  <td className={`text-right py-2 font-bold ${agentId === result.winner ? 'text-argus-green' : 'text-gray-300'}`}>
                    {result.scores?.composite?.[agentId] ?? '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
