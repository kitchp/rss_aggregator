import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { ReportFile } from '../types'

interface Props {
  /** Trigger a fresh metadata fetch when this increments. */
  refreshKey: number
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function parseDateFromFilename(filename: string): string {
  // brand_mentions_report_01-01-2025_-_07-01-2025.xlsx
  const match = filename.match(/report_(\d{2}-\d{2}-\d{4})_-_(\d{2}-\d{2}-\d{4})/)
  if (match) return `${match[1]} → ${match[2]}`
  return filename.replace('.xlsx', '')
}

export function DownloadReport({ refreshKey }: Props) {
  const [report, setReport] = useState<ReportFile | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (refreshKey === 0) return
    setLoading(true)
    setError(null)
    api.getLatestReport()
      .then(data => setReport(data))
      .catch(err => setError(err instanceof Error ? err.message : 'Could not fetch report'))
      .finally(() => setLoading(false))
  }, [refreshKey])

  if (loading) {
    return (
      <div className="flex items-center gap-2 text-sm text-slate-500">
        <span className="h-4 w-4 rounded-full border-2 border-slate-300 border-t-brand-500 animate-spin" />
        Looking for report…
      </div>
    )
  }

  if (error) {
    return (
      <p className="text-sm text-red-600">{error}</p>
    )
  }

  if (!report) {
    return (
      <p className="text-sm text-slate-400 italic">No report available yet.</p>
    )
  }

  return (
    <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 space-y-3">
      <div className="flex items-start gap-3">
        {/* Excel icon */}
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-emerald-600 text-white font-bold text-xs">
          XLS
        </div>
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-800 truncate">
            {parseDateFromFilename(report.filename)}
          </p>
          <p className="text-xs text-slate-500 mt-0.5">
            {formatBytes(report.size_bytes)} · from {report.source}
          </p>
        </div>
      </div>

      <a
        href={api.downloadUrl(report.filename)}
        download={report.filename}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600
                   px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700
                   active:bg-emerald-800 transition-colors focus:outline-none
                   focus:ring-2 focus:ring-emerald-500 focus:ring-offset-2"
      >
        <span>↓</span>
        Download Excel report
      </a>
    </div>
  )
}
