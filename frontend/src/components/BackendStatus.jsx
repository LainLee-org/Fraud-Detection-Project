import useBackendStatus from '../hooks/useBackendStatus'
import { useI18n } from '../i18n'

const LOOK = {
  checking: { dot: 'bg-[var(--cb-faint)]', label: 'Checking API' },
  online: { dot: 'bg-safe', label: 'API online' },
  degraded: { dot: 'bg-warn', label: 'API degraded' },
  offline: { dot: 'bg-danger', label: 'API offline' },
}

// `compact` is just the dot, for the dock; the label stays for screen readers and the tooltip.
export default function BackendStatus({ compact = false }) {
  const { t } = useI18n()
  const { status, message } = useBackendStatus()
  const look = LOOK[status]
  return (
    <span className="inline-flex items-center gap-2 text-sm" title={message} role="status">
      <span className={`h-2.5 w-2.5 rounded-full ${look.dot}`} />
      <span className={compact ? 'sr-only' : 'cb-muted'}>{t(look.label)}</span>
      {compact && <span className="cb-tipr">{t(look.label)}</span>}
    </span>
  )
}
