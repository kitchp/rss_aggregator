import { useEffect, useRef } from 'react'

interface Props {
  logs: string[]
  connected: boolean
  onClear: () => void
}

/** Colour-code log lines based on common emoji / keyword patterns. */
function colourLine(line: string): string {
  if (line.startsWith('✅') || line.startsWith('🎉')) return 'text-emerald-400'
  if (line.startsWith('❌') || line.startsWith('⚠️')) return 'text-red-400'
  if (line.startsWith('🔄') || line.startsWith('📦') || line.startsWith('🔍')) return 'text-sky-400'
  if (line.startsWith('Step') || line.startsWith('=')) return 'text-brand-300 font-semibold'
  if (line.startsWith('Pipeline') || line.startsWith('Running') || line.startsWith('Finished')) return 'text-slate-300 font-medium'
  return 'text-slate-400'
}

export function ConsoleOutput({ logs, connected, onClear }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  // Auto-scroll only when user is near the bottom
  useEffect(() => {
    const container = containerRef.current
    if (!container) return
    const { scrollTop, scrollHeight, clientHeight } = container
    const nearBottom = scrollHeight - scrollTop - clientHeight < 120
    if (nearBottom) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [logs])

  return (
    <div className="flex flex-col h-full">
      {/* Toolbar */}
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-slate-700/60">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-slate-400 uppercase tracking-widest">
            Console
          </span>
          {connected && (
            <span className="flex items-center gap-1 text-xs text-emerald-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              live
            </span>
          )}
        </div>
        <button
          onClick={onClear}
          className="text-xs text-slate-500 hover:text-slate-300 transition-colors px-2 py-0.5
                     rounded hover:bg-slate-700/50"
        >
          Clear
        </button>
      </div>

      {/* Log area */}
      <div
        ref={containerRef}
        className="flex-1 overflow-y-auto px-4 py-3 font-mono text-xs leading-relaxed scrollbar-thin"
      >
        {logs.length === 0 ? (
          <p className="text-slate-600 italic select-none">
            Waiting for pipeline output…
          </p>
        ) : (
          logs.map((line, i) => (
            <div key={i} className={`whitespace-pre-wrap break-all ${colourLine(line)}`}>
              {line || '\u00A0'}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
