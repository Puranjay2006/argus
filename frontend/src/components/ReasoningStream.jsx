import { useEffect, useRef } from 'react'

/**
 * Terminal-style live feed of Argus's reasoning.
 * events: array of SSE event objects from useSSE
 */
export default function ReasoningStream({ events = [], connected = false }) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [events])

  return (
    <div className="bg-black rounded-lg border border-argus-border font-mono text-sm overflow-y-auto h-96 p-4">
      {/* Header line */}
      <div className="text-argus-accent mb-2">
        ▶ ARGUS REASONING STREAM
        {connected && <span className="ml-2 text-argus-green animate-pulse">● LIVE</span>}
      </div>

      {events.length === 0 && (
        <div className="text-gray-600 italic">Waiting for investigation...</div>
      )}

      {events.map((ev, i) => {
        if (ev.type === 'tool_call') {
          return (
            <div key={i} className="text-argus-blue mb-1">
              <span className="text-gray-500">→ </span>
              <span className="text-argus-accent">{ev.tool}</span>
              <span className="text-gray-500">({JSON.stringify(ev.args)})</span>
            </div>
          )
        }
        if (ev.type === 'reasoning') {
          return (
            <div key={i} className="text-gray-300 mb-1 whitespace-pre-wrap">
              {ev.text}
            </div>
          )
        }
        if (ev.type === 'done') {
          return (
            <div key={i} className="mt-3 border-t border-argus-border pt-3">
              <div className="text-argus-green mb-1">✓ INVESTIGATION COMPLETE</div>
              <div className="text-gray-200 whitespace-pre-wrap">{ev.report}</div>
            </div>
          )
        }
        if (ev.type === 'error') {
          return (
            <div key={i} className="text-argus-red">
              ✗ ERROR: {ev.detail}
            </div>
          )
        }
        return null
      })}

      {connected && (
        <span className="text-argus-accent cursor-blink">█</span>
      )}
      <div ref={bottomRef} />
    </div>
  )
}
