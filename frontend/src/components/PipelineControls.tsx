import { useState } from 'react'
import type { PipelineConfig } from '../types'

interface Props {
  onSubmit: (config: PipelineConfig) => void
  isRunning: boolean
}

const DATE_RANGE_OPTIONS = [
  { value: 'last-week', label: 'Last week (Mon – Sun)' },
  { value: 'week',      label: 'Current week (Mon – today)' },
  { value: 'month',     label: 'Current month' },
  { value: 'quarter',   label: 'Current quarter' },
  { value: 'year',      label: 'Current year' },
  { value: 'custom',    label: 'Custom date range…' },
]

export function PipelineControls({ onSubmit, isRunning }: Props) {
  const [dateRange, setDateRange]       = useState('last-week')
  const [startDate, setStartDate]       = useState('')
  const [endDate, setEndDate]           = useState('')
  const [sendEmail, setSendEmail]       = useState(false)
  const [customEmail, setCustomEmail]   = useState('')
  const [error, setError]               = useState<string | null>(null)

  const isCustom = dateRange === 'custom'

  const validate = (): string | null => {
    if (isCustom) {
      if (!startDate || !endDate) return 'Please select both a start and end date.'
      if (startDate > endDate) return 'Start date must be before end date.'
    }
    if (sendEmail && customEmail) {
      if (!customEmail.includes('@') || !customEmail.split('@')[1]?.includes('.')) {
        return 'Please enter a valid email address.'
      }
    }
    return null
  }

  const handleSubmit = () => {
    const validationError = validate()
    if (validationError) { setError(validationError); return }
    setError(null)

    onSubmit({
      date_range:   isCustom ? 'custom' : dateRange,
      start_date:   isCustom ? startDate : undefined,
      end_date:     isCustom ? endDate   : undefined,
      send_email:   sendEmail,
      custom_email: sendEmail && customEmail ? customEmail : undefined,
    })
  }

  return (
    <div className="space-y-6">
      {/* Date range */}
      <div>
        <label className="block text-sm font-semibold text-slate-700 mb-1.5">
          Date range
        </label>
        <select
          value={dateRange}
          onChange={e => setDateRange(e.target.value)}
          disabled={isRunning}
          className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800
                     focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent
                     disabled:bg-slate-50 disabled:text-slate-400 transition"
        >
          {DATE_RANGE_OPTIONS.map(opt => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
      </div>

      {/* Custom date pickers */}
      {isCustom && (
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-1.5">Start date</label>
            <input
              type="date"
              value={startDate}
              onChange={e => setStartDate(e.target.value)}
              disabled={isRunning}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800
                         focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent
                         disabled:bg-slate-50 disabled:text-slate-400 transition"
            />
          </div>
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-1.5">End date</label>
            <input
              type="date"
              value={endDate}
              onChange={e => setEndDate(e.target.value)}
              disabled={isRunning}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800
                         focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent
                         disabled:bg-slate-50 disabled:text-slate-400 transition"
            />
          </div>
        </div>
      )}

      {/* Email toggle */}
      <div className="flex items-center gap-3">
        <button
          type="button"
          role="switch"
          aria-checked={sendEmail}
          onClick={() => !isRunning && setSendEmail(v => !v)}
          disabled={isRunning}
          className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent
                      transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-brand-500
                      focus:ring-offset-2 disabled:opacity-50
                      ${sendEmail ? 'bg-brand-600' : 'bg-slate-200'}`}
        >
          <span
            className={`pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow ring-0
                        transition duration-200 ease-in-out
                        ${sendEmail ? 'translate-x-5' : 'translate-x-0'}`}
          />
        </button>
        <span className="text-sm font-medium text-slate-700">
          Send report via email when complete
        </span>
      </div>

      {/* Custom email input */}
      {sendEmail && (
        <div>
          <label className="block text-sm font-semibold text-slate-700 mb-1.5">
            Recipient email <span className="font-normal text-slate-400">(optional — leave blank for default list)</span>
          </label>
          <input
            type="email"
            value={customEmail}
            onChange={e => setCustomEmail(e.target.value)}
            disabled={isRunning}
            placeholder="you@example.com"
            className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800
                       placeholder:text-slate-300 focus:outline-none focus:ring-2 focus:ring-brand-500
                       focus:border-transparent disabled:bg-slate-50 disabled:text-slate-400 transition"
          />
        </div>
      )}

      {/* Validation error */}
      {error && (
        <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
          {error}
        </p>
      )}

      {/* Submit */}
      <button
        onClick={handleSubmit}
        disabled={isRunning}
        className="w-full rounded-xl bg-brand-600 py-3 text-base font-semibold text-white
                   hover:bg-brand-700 active:bg-brand-800 transition-colors
                   focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2
                   disabled:bg-slate-200 disabled:text-slate-400 disabled:cursor-not-allowed"
      >
        {isRunning ? 'Running…' : 'Run pipeline'}
      </button>

      {isRunning && (
        <p className="text-center text-xs text-slate-400">
          The pipeline typically takes 45 – 90 minutes to complete.
        </p>
      )}
    </div>
  )
}
