const LOOK = {
  verified: ['Checks passed', 'border-safe bg-safe-soft', 'text-safe'],
  warning: ['Warning', 'border-warn bg-warn-soft', 'text-warn'],
  danger: ['Danger: do not pay', 'border-danger bg-danger-soft', 'text-danger'],
}

// Advice shown right after a scan. It does not replace the payment decision.
export default function QrVerdict({ check }) {
  const [title, box, tone] = LOOK[check.level]
  return (
    <div role="alert" className={`mb-4 rounded-2xl border p-3 text-sm ${box} ${check.level === 'danger' ? 'animate-alarm' : 'animate-rise'}`}>
      <p className={`font-semibold ${tone}`}>{title}</p>
      {check.reasons.length > 0 && (
        <ul className="mt-1 list-disc pl-5">
          {check.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
      {check.level === 'danger' && (
        <p className="mt-2">For 10 minutes, this payment cannot be approved automatically.</p>
      )}
      <p className="mt-2">
        {check.level === 'danger' ? 'The code claims to be' : 'You are paying'}{' '}
        <b>{check.merchant_name}</b> in {check.merchant_city}. Is that the shop in front of you?
      </p>
    </div>
  )
}
