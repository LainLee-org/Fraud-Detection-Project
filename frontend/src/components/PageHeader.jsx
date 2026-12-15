import { RiseTitle } from './corbel'
import useApi from '../hooks/useApi'
import { useI18n } from '../i18n'
import { getSummary } from '../services/api'

// The mint pill at the right of every title: how many payments are waiting for an analyst.
function WaitingPill() {
  const { t } = useI18n()
  const { data } = useApi(getSummary, 5000)
  if (!data) return null
  return (
    <div
      className="ms-auto inline-flex h-[34px] items-center gap-[7px] rounded-full bg-[var(--cb-mint)] pl-3 pr-[13px] text-[13.5px] font-semibold text-[#14202a] shadow-[inset_0_0_0_1px_var(--cb-line)]"
      title={t('Payments held for an analyst to decide')}
    >
      <span className="cb-ping relative h-[7px] w-[7px] rounded-full bg-current" aria-hidden="true" />
      {data.awaiting_review}
      <span className="font-medium max-md:hidden">{t('awaiting review')}</span>
    </div>
  )
}

export default function PageHeader({ title, subtitle, children }) {
  const { t } = useI18n()
  return (
    <div className="mb-5 max-md:mb-4">
      <div className="flex min-h-12 flex-wrap items-center gap-x-[clamp(20px,2.4vw,36px)] gap-y-3">
        <RiseTitle text={t(title)} />
        {children}
        <WaitingPill />
      </div>
      {subtitle && <p className="cb-muted mt-1.5 max-w-2xl text-sm">{t(subtitle)}</p>}
    </div>
  )
}
