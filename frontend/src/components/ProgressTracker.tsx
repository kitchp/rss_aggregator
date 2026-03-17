import type { JobStatusResponse, StepStatus } from '../types'

interface Props {
  job: JobStatusResponse
}

const STATUS_ICON: Record<StepStatus, string> = {
  pending:   '○',
  running:   '◉',
  completed: '✓',
  failed:    '✗',
}

const STATUS_CLASSES: Record<StepStatus, string> = {
  pending:   'text-slate-400 bg-slate-50  border-slate-200',
  running:   'text-brand-600 bg-brand-50  border-brand-200',
  completed: 'text-emerald-600 bg-emerald-50 border-emerald-200',
  failed:    'text-red-600 bg-red-50 border-red-200',
}

const STATUS_DOT: Record<StepStatus, string> = {
  pending:   'bg-slate-300',
  running:   'bg-brand-500 animate-pulse-slow',
  completed: 'bg-emerald-500',
  failed:    'bg-red-500',
}

function ProgressBar({ current, total }: { current: number; total: number }) {
  const pct = total > 0 ? Math.round((current / total) * 100) : 0
  return (
    <div className="space-y-1.5">
      <div className="flex justify-between text-xs font-medium text-slate-500">
        <span>Step {current} of {total}</span>
        <span>{pct}%</span>
      </div>
      <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
        <div
          className="h-full rounded-full bg-brand-500 transition-all duration-700 ease-out"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}

export function ProgressTracker({ job }: Props) {
  const isComplete = job.status === 'completed'
  const isFailed   = job.status === 'failed'

  return (
    <div className="space-y-4">
      {/* Overall status badge */}
      <div className="flex items-center gap-2">
        <span
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border
            ${isComplete ? 'text-emerald-700 bg-emerald-50 border-emerald-200'
            : isFailed   ? 'text-red-700 bg-red-50 border-red-200'
                         : 'text-brand-700 bg-brand-50 border-brand-200'}`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${isComplete ? 'bg-emerald-500' : isFailed ? 'bg-red-500' : 'bg-brand-500 animate-pulse'}`} />
          {isComplete ? 'Completed' : isFailed ? 'Failed' : 'Running'}
        </span>
      </div>

      {/* Progress bar */}
      {job.total_steps > 0 && (
        <ProgressBar
          current={isComplete ? job.total_steps : job.current_step}
          total={job.total_steps}
        />
      )}

      {/* Step list */}
      <ul className="space-y-2">
        {job.steps.map(step => (
          <li
            key={step.number}
            className={`flex items-start gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors
              ${STATUS_CLASSES[step.status]}`}
          >
            <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center">
              {step.status === 'running' ? (
                <span className={`h-2.5 w-2.5 rounded-full ${STATUS_DOT[step.status]}`} />
              ) : (
                <span className="font-mono text-xs font-bold">{STATUS_ICON[step.status]}</span>
              )}
            </span>
            <div className="min-w-0">
              <p className="font-semibold leading-snug">{step.name}</p>
              <p className="text-xs opacity-70 mt-0.5 leading-snug">{step.description}</p>
            </div>
          </li>
        ))}
      </ul>

      {/* Error message */}
      {job.error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">
          <p className="font-semibold mb-0.5">Pipeline stopped</p>
          <p className="font-mono text-xs opacity-80">{job.error}</p>
        </div>
      )}
    </div>
  )
}
