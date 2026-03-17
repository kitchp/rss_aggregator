import type { JobStatusResponse, PipelineConfig, ReportFile } from '../types'

// When using the Vite dev-server proxy, /api/* is forwarded to localhost:8000.
// In production, set VITE_API_URL to the deployed backend URL.
const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''

// WebSocket base — swap the protocol accordingly.
const WS_BASE = API_BASE
  ? API_BASE.replace(/^https/, 'wss').replace(/^http/, 'ws')
  : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`

async function _json<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const text = await response.text().catch(() => response.statusText)
    throw new Error(`${response.status} ${response.statusText}: ${text}`)
  }
  return response.json() as Promise<T>
}

export const api = {
  /** Start a new pipeline job.  Returns the job_id. */
  async startPipeline(config: PipelineConfig): Promise<{ job_id: string; message: string }> {
    const res = await fetch(`${API_BASE}/api/pipeline/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    })
    return _json(res)
  },

  /** Poll the status of a running or finished job. */
  async getPipelineStatus(jobId: string): Promise<JobStatusResponse> {
    const res = await fetch(`${API_BASE}/api/pipeline/status/${jobId}`)
    return _json(res)
  },

  /** Get metadata for the most recently generated Excel report, or null. */
  async getLatestReport(): Promise<ReportFile | null> {
    const res = await fetch(`${API_BASE}/api/reports/latest`)
    if (!res.ok) return null
    const data: unknown = await res.json()
    return data as ReportFile | null
  },

  /** Build a URL that will trigger a browser download of the named report. */
  downloadUrl(filename: string): string {
    return `${API_BASE}/api/reports/download/${encodeURIComponent(filename)}`
  },

  /** Open a WebSocket that streams live log lines for a job. */
  connectLogStream(jobId: string): WebSocket {
    return new WebSocket(`${WS_BASE}/api/pipeline/logs/${jobId}`)
  },
}
