import { useState } from 'react'
import ReasoningStream from '../components/ReasoningStream'
import { useSSE } from '../hooks/useSSE'

const QUICK_TASKS = [
  { label: 'Fleet Scan', task: 'fleet_scan' },
  { label: 'Cost Audit', task: 'cost_audit' },
  { label: 'Self Reflect', task: 'self_reflect' },
]

export default function ArgusInvestigation() {
  const [task, setTask] = useState('')
  const [sseUrl, setSseUrl] = useState(null)
  const { events, connected, clear } = useSSE(sseUrl)

  function startInvestigation(t) {
    const target = t || task
    if (!target.trim()) return
    clear()
    setSseUrl(`/api/investigations/stream?task=${encodeURIComponent(target)}`)
  }

  const doneEvent = events.find((e) => e.type === 'done')

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-xl font-bold mb-6 text-gray-100">Live Investigation</h1>

      {/* Task input */}
      <div className="flex gap-2 mb-4">
        <input
          type="text"
          value={task}
          onChange={(e) => setTask(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && startInvestigation()}
          placeholder="e.g. fleet_scan, incident P-12345, benchmark agent-a agent-b"
          className="flex-1 bg-argus-panel border border-argus-border rounded px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-argus-accent"
        />
        <button
          onClick={() => startInvestigation()}
          disabled={connected}
          className="px-4 py-2 bg-argus-accent text-white rounded text-sm hover:bg-argus-accent-glow transition disabled:opacity-40"
        >
          {connected ? 'Running...' : 'Run'}
        </button>
      </div>

      {/* Quick task buttons */}
      <div className="flex gap-2 mb-6">
        {QUICK_TASKS.map(({ label, task: t }) => (
          <button
            key={t}
            onClick={() => { setTask(t); startInvestigation(t) }}
            disabled={connected}
            className="text-xs border border-argus-border text-gray-400 rounded px-3 py-1.5 hover:border-argus-accent hover:text-argus-accent transition disabled:opacity-40"
          >
            {label}
          </button>
        ))}
      </div>

      {/* Live stream */}
      <ReasoningStream events={events} connected={connected} />

      {/* Stats after completion */}
      {doneEvent && (
        <div className="mt-4 grid grid-cols-3 gap-3 text-center">
          <div className="bg-argus-panel border border-argus-border rounded p-3">
            <div className="text-xs text-gray-500">Severity</div>
            <div className="text-lg font-bold text-argus-accent">{doneEvent.severity || '—'}</div>
          </div>
          <div className="bg-argus-panel border border-argus-border rounded p-3">
            <div className="text-xs text-gray-500">Confidence</div>
            <div className="text-lg font-bold text-argus-green">{doneEvent.confidence ?? '—'}%</div>
          </div>
          <div className="bg-argus-panel border border-argus-border rounded p-3">
            <div className="text-xs text-gray-500">Tool Calls</div>
            <div className="text-lg font-bold text-argus-blue">{doneEvent.tool_calls?.length ?? '—'}</div>
          </div>
        </div>
      )}
    </div>
  )
}
