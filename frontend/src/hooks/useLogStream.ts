import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'

/**
 * Opens a WebSocket to stream live log lines for a pipeline job.
 * Replays historical lines first (the backend sends them on connect),
 * then continues with live output until the job completes.
 */
export function useLogStream(jobId: string | null) {
  const [logs, setLogs] = useState<string[]>([])
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    if (!jobId) {
      setLogs([])
      setConnected(false)
      return
    }

    // Clean up any previous connection
    wsRef.current?.close()

    const ws = api.connectLogStream(jobId)
    wsRef.current = ws

    ws.onopen = () => setConnected(true)

    ws.onmessage = (event: MessageEvent<string>) => {
      const line = event.data
      // Skip empty keepalive pings
      if (!line.trim()) return
      setLogs(prev => [...prev, line])
    }

    ws.onerror = () => {
      setLogs(prev => [...prev, '⚠️  WebSocket connection error.'])
      setConnected(false)
    }

    ws.onclose = () => setConnected(false)

    return () => {
      ws.close()
    }
  }, [jobId])

  const clearLogs = () => setLogs([])

  return { logs, connected, clearLogs }
}
