import { useState } from 'react'
import { api } from './api/client'
import { ConsoleOutput } from './components/ConsoleOutput'
import { DownloadReport } from './components/DownloadReport'
import { PipelineControls } from './components/PipelineControls'
import { ProgressTracker } from './components/ProgressTracker'
import { useLogStream } from './hooks/useLogStream'
import { usePipelineJob } from './hooks/usePipelineJob'
import type { PipelineConfig } from './types'

export default function App() {
  const [jobId, setJobId]           = useState<string | null>(null)
  const [startError, setStartError] = useState<string | null>(null)
  const [reportKey, setReportKey]   = useState(0)

  const { status } = usePipelineJob(jobId)
  const { logs, connected, clearLogs } = useLogStream(jobId)

  const isRunning  = status?.status === 'running' || status?.status === 'pending'
  const isComplete = status?.status === 'completed'
  const isFailed   = status?.status === 'failed'
  const hasRun     = jobId !== null

  const handleStart = async (config: PipelineConfig) => {
    setStartError(null)
    clearLogs()
    try {
      const { job_id } = await api.startPipeline(config)
      setJobId(job_id)
      setReportKey(0) // reset report download area
    } catch (err) {
      setStartError(err instanceof Error ? err.message : 'Failed to start pipeline.')
    }
  }

  // Trigger report fetch once the pipeline completes
  const handleComplete = () => {
    if (isComplete && reportKey === 0) setReportKey(k => k + 1)
  }
  if (isComplete) handleComplete()

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">

      {/* ── Header ────────────────────────────────────────────────── */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="font-display text-xl font-bold text-slate-900 tracking-tight">
              RSS Aggregator
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">Newsletter brand intelligence pipeline</p>
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            {hasRun && status && (
              <span
                className={`px-2 py-1 rounded-full font-medium border
                  ${isComplete ? 'text-emerald-600 bg-emerald-50 border-emerald-200'
                  : isFailed   ? 'text-red-600 bg-red-50 border-red-200'
                  : isRunning  ? 'text-brand-600 bg-brand-50 border-brand-200'
                               : 'text-slate-500 bg-slate-100 border-slate-200'}`}
              >
                {status.status}
              </span>
            )}
          </div>
        </div>
      </header>

      {/* ── Main layout ───────────────────────────────────────────── */}
      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-[380px_1fr] gap-6 items-start">

          {/* ── Left column: controls + progress ─────────────────── */}
          <div className="space-y-6">

            {/* Configuration card */}
            <section className="rounded-2xl bg-white border border-slate-200 shadow-sm p-6">
              <h2 className="font-display text-base font-bold text-slate-900 mb-5">
                Configure pipeline
              </h2>
              <PipelineControls onSubmit={handleStart} isRunning={isRunning} />
              {startError && (
                <p className="mt-3 text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
                  {startError}
                </p>
              )}
            </section>

            {/* Progress card — shown once a job exists */}
            {hasRun && status && (
              <section className="rounded-2xl bg-white border border-slate-200 shadow-sm p-6">
                <h2 className="font-display text-base font-bold text-slate-900 mb-4">
                  Progress
                </h2>
                <ProgressTracker job={status} />
              </section>
            )}

            {/* Download card — shown once pipeline completes */}
            {isComplete && reportKey > 0 && (
              <section className="rounded-2xl bg-white border border-slate-200 shadow-sm p-6">
                <h2 className="font-display text-base font-bold text-slate-900 mb-4">
                  Download report
                </h2>
                <DownloadReport refreshKey={reportKey} />
              </section>
            )}
          </div>

          {/* ── Right column: console output ─────────────────────── */}
          <section
            className="rounded-2xl bg-[#080f1f] border border-slate-800 shadow-sm overflow-hidden
                       flex flex-col"
            style={{ minHeight: '600px', height: 'calc(100vh - 160px)', maxHeight: '900px' }}
          >
            <ConsoleOutput
              logs={logs}
              connected={connected}
              onClear={clearLogs}
            />
          </section>

        </div>
      </main>

      {/* ── Footer ────────────────────────────────────────────────── */}
      <footer className="border-t border-slate-200 mt-12">
        <div className="mx-auto max-w-7xl px-6 py-4 text-xs text-slate-400 text-center">
          RSS Aggregator v2.0 · FastAPI + React
        </div>
      </footer>

    </div>
  )
}
