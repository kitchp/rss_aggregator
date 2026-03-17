import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import type { JobStatusResponse } from '../types'

const POLL_INTERVAL_MS = 2_000

/**
 * Polls the backend for job status every 2 s while the job is running,
 * and stops automatically once it reaches a terminal state.
 */
export function usePipelineJob(jobId: string | null) {
  const [status, setStatus] = useState<JobStatusResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const stopPolling = useCallback(() => {
    if (intervalRef.current !== null) {
      clearInterval(intervalRef.current)
      intervalRef.current = null
    }
  }, [])

  useEffect(() => {
    if (!jobId) {
      setStatus(null)
      setError(null)
      stopPolling()
      return
    }

    const poll = async () => {
      try {
        const data = await api.getPipelineStatus(jobId)
        setStatus(data)
        setError(null)
        if (data.status === 'completed' || data.status === 'failed') {
          stopPolling()
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to fetch status')
      }
    }

    poll() // immediate first call
    intervalRef.current = setInterval(poll, POLL_INTERVAL_MS)

    return stopPolling
  }, [jobId, stopPolling])

  return { status, error }
}
