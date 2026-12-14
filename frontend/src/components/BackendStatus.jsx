import useBackendStatus from '../hooks/useBackendStatus'

const LOOK = {
  checking: { dot: 'bg-muted', label: 'Checking API' },
  online: { dot: 'bg-safe', label: 'API online' },
  degraded: { dot: 'bg-warn', label: 'API degraded' },
  offline: { dot: 'bg-danger', label: 'API offline' },
}

export default function BackendStatus() {
  const { status, message } = useBackendStatus()
  const look = LOOK[status]
  return (
    <span className="inline-flex items-center gap-2 text-sm text-muted" title={message} role="status">
      <span className={`h-2.5 w-2.5 rounded-full ${look.dot}`} />
      {look.label}
    </span>
  )
}
