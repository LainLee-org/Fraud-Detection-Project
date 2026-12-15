import { useState } from 'react'
import { checkRecipient, errorMessage, submitPayment } from '../services/api'
import { useI18n } from '../i18n'
import Decisions from './Decisions'
import Steps from './Steps'
import { Card, ErrorNote } from './ui'

const INPUT = 'mt-1 w-full rounded-[14px] border border-line bg-white px-3 py-2 text-sm'
const BUTTON = 'rounded-full border border-line bg-white px-3 py-2 text-sm hover:bg-surface disabled:opacity-50'
const LOOK = {
  verified: ['Recipient checks passed', 'border-safe bg-safe-soft', 'text-safe'],
  warning: ['Warning', 'border-warn bg-warn-soft', 'text-warn'],
  danger: ['Danger: do not send', 'border-danger bg-danger-soft', 'text-danger'],
}
const MULE_ACCOUNT = 'SYN-ALG-C9001-01'
// Two invented accounts share the name Walid Ould Ahmed. The sender knows the phone ending of
// one (SYN-ALG-C0014-01) but types the other's account number.
const NAMESAKE = { account: 'SYN-ALG-C9039-01', intendedPhoneEnd: '2689' }
const newDevice = () => `NEW-${Date.now().toString(36)}`

export default function TransferPayment({ options }) {
  const { t } = useI18n()
  const { accounts, contacts, known, usual } = options.transfer
  const holder = (id) => accounts.find((a) => a.id === id)?.name ?? ''

  // A customer paying their first usual recipient, their usual amount, on their own phone.
  const usualTransfer = (payerId) => {
    const payer = options.payers.find((p) => p.id === payerId) ?? options.payers[0]
    const account = contacts[payer.id]?.[0] ?? accounts[0].id
    return {
      method: 'transfer',
      payer_id: payer.id,
      beneficiary_id: account,
      recipient_name: holder(account),
      amount_dzd: usual[payer.id] ?? 3000,
      device_id: payer.devices[0],
      city: payer.city,
    }
  }

  const [form, setForm] = useState(() => usualTransfer('P0001'))
  const [results, setResults] = useState([])
  const [check, setCheck] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const payer = options.payers.find((p) => p.id === form.payer_id)
  const set = (changes) => setForm({ ...form, ...changes })
  // Someone this customer has never paid needs a second detail besides the name.
  const isNew = !known[form.payer_id]?.includes(form.beneficiary_id)
  const phoneEnd = isNew ? (form.recipient_phone_end ?? '') : ''
  const recipientDetails = {
    beneficiary_id: form.beneficiary_id,
    recipient_name: form.recipient_name,
    ...(phoneEnd && { recipient_phone_end: phoneEnd }),
  }
  // A verdict only applies to the recipient that was checked.
  const checked = check && check.details === JSON.stringify(recipientDetails)

  async function run(action) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const verify = () =>
    run(async () => {
      const result = await checkRecipient(recipientDetails)
      setCheck({ ...result, details: JSON.stringify(recipientDetails) })
    })

  const send = (payments) =>
    run(async () => {
      setResults([])
      setForm(payments[payments.length - 1])
      const done = []
      for (const payment of payments) {
        done.push(await submitPayment({ ...payment, amount_dzd: Number(payment.amount_dzd) }))
        setResults([...done])
      }
    })

  const takeover = () => {
    const base = usualTransfer('P0001')
    send([{
      ...base,
      beneficiary_id: MULE_ACCOUNT,
      recipient_name: holder(MULE_ACCOUNT),
      amount_dzd: base.amount_dzd * 12,
      device_id: newDevice(),
    }])
  }
  // Five different customers, each on their own phone, send to one account.
  const mule = () =>
    send(['P0011', 'P0012', 'P0013', 'P0014', 'P0015'].map((id) => ({
      ...usualTransfer(id),
      beneficiary_id: MULE_ACCOUNT,
      recipient_name: holder(MULE_ACCOUNT),
    })))
  const wrongName = () => send([{ ...usualTransfer('P0002'), recipient_name: 'Another Person' }])
  const namesake = () =>
    send([{
      ...usualTransfer('P0002'),
      beneficiary_id: NAMESAKE.account,
      recipient_name: holder(NAMESAKE.account),
      recipient_phone_end: NAMESAKE.intendedPhoneEnd,
    }])

  const verdict = checked ? LOOK[check.level] : null

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="text-sm text-muted">{t('Examples:')}</span>
        <button type="button" className={BUTTON} disabled={busy} onClick={() => send([usualTransfer('P0001')])}>{t('Usual transfer')}</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={takeover}>{t('Account takeover')}</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={mule}>{t('Mule account')}</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={wrongName}>{t('Wrong recipient name')}</button>
        <button type="button" className={BUTTON} disabled={busy} onClick={namesake}>{t('Same name, wrong account')}</button>
      </div>
      <ErrorNote message={error} />
      <Steps check={checked ? check : null} results={results} />

      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card title="Transfer">
          <form
            className="grid gap-3 sm:grid-cols-2"
            onSubmit={(e) => {
              e.preventDefault()
              send([{ ...form, recipient_phone_end: phoneEnd || undefined }])
            }}
          >
            <label className="text-sm">
              {t('Customer')}
              <select
                className={INPUT}
                value={form.payer_id}
                onChange={(e) => setForm(usualTransfer(e.target.value))}
              >
                {options.payers.map((p) => (
                  <option key={p.id} value={p.id}>{p.name} ({p.id})</option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              {t('Saved recipient')}
              <select
                className={INPUT}
                value={contacts[form.payer_id]?.includes(form.beneficiary_id) ? form.beneficiary_id : ''}
                onChange={(e) => set({ beneficiary_id: e.target.value, recipient_name: holder(e.target.value), recipient_phone_end: '' })}
              >
                <option value="" disabled>{t('Someone new')}</option>
                {contacts[form.payer_id]?.map((id) => (
                  <option key={id} value={id}>{holder(id)}</option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              {t('Recipient account')}
              <input
                className={`${INPUT} font-mono`}
                required
                maxLength={24}
                value={form.beneficiary_id}
                onChange={(e) => set({ beneficiary_id: e.target.value, recipient_phone_end: '' })}
              />
            </label>
            <label className="text-sm">
              {t('Recipient name')}
              <input
                className={INPUT}
                required
                maxLength={120}
                value={form.recipient_name}
                onChange={(e) => set({ recipient_name: e.target.value })}
              />
            </label>
            {isNew && (
              <label className="animate-rise text-sm sm:col-span-2">
                {t('New recipient: last 4 digits of their phone number')}
                <input
                  className={`${INPUT} max-w-32 font-mono`}
                  required
                  inputMode="numeric"
                  pattern="[0-9]{4}"
                  maxLength={4}
                  value={phoneEnd}
                  onChange={(e) => set({ recipient_phone_end: e.target.value })}
                />
                <span className="mt-1 block text-xs text-muted">
                  {t('Ask them for it. It tells apart people who have the same name.')}
                </span>
              </label>
            )}
            <div className="sm:col-span-2">
              <button
                type="button"
                className={BUTTON}
                disabled={busy || !form.beneficiary_id.trim() || !form.recipient_name.trim() || (isNew && phoneEnd.length !== 4)}
                onClick={verify}
              >
                {t('Check recipient')}
              </button>
              {verdict && (
                <div role="alert" className={`mt-2 rounded-[18px] border p-3 text-sm ${verdict[1]} ${check.level === 'danger' ? 'animate-alarm' : 'animate-rise'}`}>
                  <p className={`font-semibold ${verdict[2]}`}>{t(verdict[0])}</p>
                  {check.reasons.map((r) => (
                    <p key={r}>{t(r)}</p>
                  ))}
                </div>
              )}
            </div>
            <label className="text-sm">
              {t('Amount (DZD)')}
              <input
                className={INPUT}
                type="number"
                min="1"
                max="5000000"
                step="1"
                required
                value={form.amount_dzd}
                onChange={(e) => set({ amount_dzd: e.target.value })}
              />
            </label>
            <label className="text-sm">
              {t('City')}
              <select className={INPUT} value={form.city} onChange={(e) => set({ city: e.target.value })}>
                {options.cities.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label className="text-sm sm:col-span-2">
              {t('Device')}
              <select className={INPUT} value={form.device_id} onChange={(e) => set({ device_id: e.target.value })}>
                {payer.devices.map((d) => (
                  <option key={d} value={d}>{t('{d} (known)', { d })}</option>
                ))}
                {!payer.devices.includes(form.device_id) && (
                  <option value={form.device_id}>{t('{d} (new)', { d: form.device_id })}</option>
                )}
              </select>
              <button type="button" className="mt-1 text-xs text-accent" onClick={() => set({ device_id: newDevice() })}>
                {t('Use a new device')}
              </button>
            </label>
            <button
              type="submit"
              disabled={busy}
              className="rounded-full bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50 sm:col-span-2"
            >
              {busy ? t('Checking…') : t('Check transfer')}
            </button>
          </form>
        </Card>

        <Decisions
          results={results}
          onUpdate={(next) => setResults((all) => all.map((r) => (r.transaction_id === next.transaction_id ? next : r)))}
        />
      </div>
    </>
  )
}
