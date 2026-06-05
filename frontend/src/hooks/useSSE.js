import { useEffect, useRef, useState } from 'react'

/**
 * Subscribe to a Server-Sent Events endpoint.
 * Returns an array of parsed event objects and a `clear` function.
 */
export function useSSE(url, { enabled = true } = {}) {
  const [events, setEvents] = useState([])
  const [connected, setConnected] = useState(false)
  const esRef = useRef(null)

  useEffect(() => {
    if (!enabled || !url) return
    setEvents([])

    const es = new EventSource(url)
    esRef.current = es

    es.onopen = () => setConnected(true)
    es.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        if (data.type === 'stream_end') {
          es.close()
          setConnected(false)
        } else {
          setEvents((prev) => [...prev, data])
        }
      } catch {
        setEvents((prev) => [...prev, { type: 'raw', text: e.data }])
      }
    }
    es.onerror = () => {
      setConnected(false)
      es.close()
    }

    return () => {
      es.close()
      setConnected(false)
    }
  }, [url, enabled])

  const clear = () => setEvents([])

  return { events, connected, clear }
}
