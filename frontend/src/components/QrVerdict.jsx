import { useI18n } from '../i18n'

const LOOK = {
  verified: ['Checks passed', 'border-safe bg-safe-soft', 'text-safe'],
  warning: ['Warning', 'border-warn bg-warn-soft', 'text-warn'],
  danger: ['Danger: do not pay', 'border-danger bg-danger-soft', 'text-danger'],
}

// Advice shown right after a scan. It does not replace the payment decision.
export default function QrVerdict({ check }) {
  const { t } = useI18n()
  const [title, box, tone] = LOOK[check.level]
  return (
    <div role="alert" className={`mb-4 rounded-[18px] border p-3 text-sm ${box} ${check.level === 'danger' ? 'animate-alarm' : 'animate-rise'}`}>
      <p className={`font-semibold ${tone}`}>{t(title)}</p>
      {check.reasons.length > 0 && (
        <ul className="mt-1 list-disc pl-5">
          {check.reasons.map((r) => (
            <li key={r}>{t(r)}</li>
          ))}
        </ul>
      )}
      {check.level === 'danger' && (
        <p className="mt-2">{t('For 10 minutes, this payment cannot be approved automatically.')}</p>
      )}
      <p className="mt-2">
        {check.level === 'danger' ? t('The code claims to be') : t('You are paying')}{' '}
        <b>{check.merchant_name}</b> {t('in {city}', { city: check.merchant_city })}. {t('Is that the shop in front of you?')}
      </p>
    </div>
  )
}
