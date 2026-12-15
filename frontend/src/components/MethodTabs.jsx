import { methodName } from './format'
import { useI18n } from '../i18n'

export default function MethodTabs({ value, onChange }) {
  const { t } = useI18n()
  return (
    <div className="cb-well mb-4 inline-flex rounded-full p-[3px]" role="group" aria-label={t('Payment method')}>
      {['qr', 'transfer'].map((method) => (
        <button
          key={method}
          type="button"
          aria-pressed={value === method}
          onClick={() => onChange(method)}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold ${value === method ? 'bg-[var(--cb-pill)] text-[var(--cb-on-pill)]' : 'text-muted'}`}
        >
          {t(method === 'qr' ? 'QR payment' : methodName(method))}
        </button>
      ))}
    </div>
  )
}
