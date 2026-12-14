import { methodName } from './format'

export default function MethodTabs({ value, onChange }) {
  return (
    <div className="mb-4 inline-flex rounded-md border border-line bg-white p-1" role="group" aria-label="Payment method">
      {['qr', 'transfer'].map((method) => (
        <button
          key={method}
          type="button"
          aria-pressed={value === method}
          onClick={() => onChange(method)}
          className={`rounded px-3 py-1.5 text-sm ${value === method ? 'bg-accent font-medium text-white' : 'text-muted'}`}
        >
          {method === 'qr' ? 'QR payment' : methodName(method)}
        </button>
      ))}
    </div>
  )
}
