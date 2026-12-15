import { useEffect, useId, useRef, useState } from 'react'
import {
  AnimatePresence, animate, motion, useMotionValue, useMotionValueEvent, useReducedMotion, useTransform,
} from 'motion/react'
import { BACK, Count, EXPO, IN_OUT, InfoDot, useSize } from './corbel'
import { dzd } from './format'
import { useI18n } from '../i18n'

const fillY = (v, max) => (1 - Math.min(1, v / (max || 1))) * 100

/* ── KPI tiles ───────────────────────────────────────────────────────────── */

export function KpiTile({ i, tone, label, tip, value, meta, more, onMore, children }) {
  const { t } = useI18n()
  return (
    <motion.article
      className={`cb-tile cb-${tone} grid min-w-0 gap-3 px-5 pb-4 pt-[18px] max-sm:gap-2 max-sm:p-3.5`}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: BACK, delay: 0.27 + i * 0.08 }}
      whileHover={{ y: -3, transition: { duration: 0.45, ease: BACK } }}
    >
      <h2 className="cb-muted flex items-center gap-1.5 text-[12.5px] font-semibold">{t(label)} <InfoDot text={t(tip)} /></h2>
      <div className="flex items-end justify-between gap-3">
        <div className="grid min-w-0 gap-2">
          <p className="whitespace-nowrap text-[26px] font-semibold leading-[1.1] tracking-[-0.025em] max-sm:text-[22px]">
            <Count value={value} format={(n) => Math.round(n).toLocaleString('en-GB')} duration={1.3} delay={0.45} />
          </p>
          <p className="cb-faint flex flex-wrap items-center gap-1.5 text-[12.5px]">{meta}</p>
        </div>
        <div className="flex h-11 w-[84px] flex-none items-end justify-end max-sm:hidden" aria-hidden="true">{children}</div>
      </div>
      <button
        type="button"
        onClick={onMore}
        className="cb-muted inline-flex w-full items-center gap-1.5 border-t border-dashed border-[var(--cb-line-2)] pt-2.5 text-left text-[12.5px] font-semibold underline decoration-[var(--cb-line-2)] underline-offset-[3px] hover:decoration-current max-sm:text-xs"
      >
        {t(more)}
      </button>
    </motion.article>
  )
}

export function MiniBars({ values, delay = 0.45 }) {
  const max = Math.max(...values, 1)
  return (
    <span className="flex h-[42px] items-stretch gap-[5px]">
      {values.map((v, i) => (
        <span key={i} className="cb-well relative w-[13px] overflow-hidden rounded-[5px]">
          <motion.span
            className="absolute inset-0 rounded-[5px]"
            style={{ background: i === values.length - 1 ? 'var(--cb-primary)' : 'var(--cb-c2)' }}
            initial={{ y: '100%' }}
            animate={{ y: `${fillY(v * 0.92, max)}%` }}
            transition={{ duration: 1, ease: EXPO, delay: delay + i * 0.08 }}
          />
        </span>
      ))}
    </span>
  )
}

/** A line through the last values; flat when there is too little to draw. */
export function Spark({ values, delay = 0.45 }) {
  const id = useId().replace(/:/g, '')
  const pts = values.length >= 2 ? values : [0, 0]
  const lo = Math.min(...pts)
  const hi = Math.max(...pts)
  const span = hi - lo || 1
  const xy = pts.map((v, i) => [4 + i * (76 / (pts.length - 1)), 34 - ((v - lo) / span) * 28])
  const line = xy.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join(' ')
  const end = xy[xy.length - 1]
  return (
    <svg viewBox="0 0 84 40" className="h-10 w-[84px] overflow-visible" key={pts.join(',')}>
      <defs>
        <linearGradient id={`${id}g`} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" style={{ stopColor: 'var(--cb-c1)', stopOpacity: 0.28 }} />
          <stop offset="1" style={{ stopColor: 'var(--cb-c1)', stopOpacity: 0 }} />
        </linearGradient>
      </defs>
      <motion.path d={`${line} L80 40 L4 40 Z`} fill={`url(#${id}g)`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8, delay: delay + 0.6 }} />
      <motion.path d={line} fill="none" stroke="var(--cb-c1)" strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.3, ease: IN_OUT, delay }} />
      <motion.circle cx={end[0]} cy={end[1]} r={3.2} fill="var(--cb-surface)" stroke="var(--cb-c1)" strokeWidth={2.2} initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ duration: 0.5, ease: BACK, delay: delay + 1.15 }} />
    </svg>
  )
}

export function MiniRing({ share, delay = 0.45 }) {
  return (
    <span className="relative h-[46px] w-[46px]">
      <svg viewBox="0 0 44 44" className="h-full w-full -rotate-90">
        <circle cx="22" cy="22" r="17" fill="none" strokeWidth={5} stroke="var(--cb-well)" />
        <motion.circle cx="22" cy="22" r="17" fill="none" strokeWidth={5} stroke="var(--cb-c3)" strokeLinecap="round" initial={{ pathLength: 0 }} animate={{ pathLength: share }} transition={{ duration: 1.4, ease: IN_OUT, delay }} />
      </svg>
      <b className="absolute inset-0 grid place-items-center text-[11px] font-semibold">
        <Count value={share * 100} format={(n) => `${Math.round(n)}%`} duration={1.4} delay={delay} />
      </b>
    </span>
  )
}

/** Thin vertical meters, one per value between 0 and 1. */
export function Equaliser({ values, delay = 0.45 }) {
  return (
    <span className="flex h-[42px] items-stretch gap-[3px]">
      {values.map((v, i) => (
        <span key={i} className="cb-well relative w-[5px] overflow-hidden rounded-[3px]">
          <motion.span
            className="absolute inset-0 rounded-[3px]"
            style={{ background: i === values.length - 1 ? 'var(--cb-primary)' : 'var(--cb-c2)' }}
            initial={{ y: '100%' }}
            animate={{ y: `${fillY(v, 1)}%` }}
            transition={{ duration: 0.9, ease: EXPO, delay: delay + i * 0.04 }}
          />
        </span>
      ))}
    </span>
  )
}

/* ── Gauge ───────────────────────────────────────────────────────────────── */

const TICKS = 31
const GAUGE_ARC = 'M30 125 A90 90 0 0 1 210 125'
const TICK_LINES = Array.from({ length: TICKS }, (_, i) => {
  const a = Math.PI - (i / (TICKS - 1)) * Math.PI
  const r1 = 104
  const r2 = i % 5 === 0 ? 113 : 109
  return { x1: 120 + r1 * Math.cos(a), y1: 125 - r1 * Math.sin(a), x2: 120 + r2 * Math.cos(a), y2: 125 - r2 * Math.sin(a) }
})

/** One tweened value drives the arc, the knob, the ticks and the figure. */
export function Gauge({ score, caption }) {
  const { t } = useI18n()
  const id = useId().replace(/:/g, '')
  const reduce = useReducedMotion()
  const v = useMotionValue(0)
  const first = useRef(true)
  useEffect(() => {
    if (reduce) {
      v.set(score)
      return undefined
    }
    const c = animate(v, score, { duration: 1.7, delay: first.current ? 0.45 : 0, ease: IN_OUT })
    first.current = false
    return () => c.stop()
  }, [score, reduce, v])

  const len = useTransform(v, (x) => x / 100)
  const kx = useTransform(v, (x) => 120 + 90 * Math.cos(Math.PI - (x / 100) * Math.PI))
  const ky = useTransform(v, (x) => 125 - 90 * Math.sin(Math.PI - (x / 100) * Math.PI))
  const txt = useTransform(v, (x) => String(Math.round(x)))
  const [lit, setLit] = useState(-1)
  useMotionValueEvent(v, 'change', (x) => {
    const n = x > 0.5 ? Math.round((x / 100) * (TICKS - 1)) : -1
    setLit((p) => (p === n ? p : n))
  })

  return (
    <div className="relative mx-auto mt-0.5 w-full max-w-[290px]">
      <svg viewBox="0 0 240 136" className="block h-auto w-full overflow-visible" role="img" aria-label={`${caption}: ${score}/100`}>
        <defs>
          <linearGradient id={`${id}g`} x1="0" x2="1" y1="0" y2="0">
            <stop offset="0" style={{ stopColor: 'var(--cb-c2)' }} />
            <stop offset=".55" style={{ stopColor: 'var(--cb-c1)' }} />
            <stop offset="1" style={{ stopColor: 'var(--cb-c4)' }} />
          </linearGradient>
        </defs>
        <g>
          {TICK_LINES.map((t, i) => (
            <line key={i} x1={t.x1} y1={t.y1} x2={t.x2} y2={t.y2} stroke="var(--cb-primary)" strokeWidth={2} strokeLinecap="round" style={{ opacity: i <= lit ? 0.85 : 0.14, transition: 'opacity .25s' }} />
          ))}
        </g>
        <path d={GAUGE_ARC} fill="none" stroke="var(--cb-well)" strokeWidth={16} strokeLinecap="round" />
        <motion.path d={GAUGE_ARC} fill="none" stroke={`url(#${id}g)`} strokeWidth={16} strokeLinecap="round" style={{ pathLength: len }} />
        <motion.circle r={10} cx={kx} cy={ky} fill="var(--cb-surface)" stroke="var(--cb-primary)" strokeWidth={3} />
        <motion.circle r={4} cx={kx} cy={ky} fill="var(--cb-primary)" />
      </svg>
      <div className="absolute inset-x-0 bottom-0 grid justify-items-center gap-0.5">
        <motion.b className="text-[34px] font-semibold leading-none tracking-[-0.035em]">{txt}</motion.b>
        <small className="cb-faint text-xs">{t('of 100 points')}</small>
      </div>
    </div>
  )
}

/* ── Recent payments: bars by risk score ─────────────────────────────────── */

const SLOTS = 12

export function RiskChart({ recent, reviewAt, blockAt }) {
  const { t } = useI18n()
  // `recent` is oldest first, at most SLOTS long. Empty slots stay as dashed outlines.
  const [pinned, setPinned] = useState(-1)
  const [hover, setHover] = useState(-1)
  const [plotRef, plot] = useSize()
  const btns = useRef([])
  const shown = hover >= 0 ? hover : pinned >= 0 ? pinned : recent.length - 1
  const offset = SLOTS - recent.length
  const slot = (i) => recent[i - offset]
  const sel = slot(shown + offset)
  const H = plot.h || 238
  const tipY = sel ? Math.max(-10, (H * fillY(sel.score, 1)) / 100 - 96 - 14) : 0

  const onKey = (i) => (e) => {
    const n = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : -1
    if (n < offset || n >= SLOTS) return
    e.preventDefault()
    setPinned(n - offset)
    btns.current[n]?.focus()
  }

  const line = (v, label) => (
    <motion.div
      key={label}
      className="pointer-events-none absolute left-11 right-0 z-[2] h-0 border-t-[1.5px] border-dashed border-[var(--cb-c4)] max-sm:left-[38px]"
      style={{ top: `${fillY(v, 1)}%` }}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.8, delay: 1.2 }}
      aria-hidden="true"
    >
      <span className="absolute -top-[21px] right-0 rounded-[18px] bg-[var(--cb-sea-soft)] px-[7px] py-px text-[11px] font-semibold text-[var(--cb-sea)]">{t(label)} {v.toFixed(2)}</span>
    </motion.div>
  )

  return (
    <>
      <header className="mb-3.5 flex min-h-8 flex-wrap items-center gap-x-2.5 gap-y-1">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          {t('Recent payments by risk')} <InfoDot text={t('The last payments the system checked, oldest on the left. Bar height is the model score from 0 to 1.')} />
        </h2>
        <span className="cb-faint text-[12.5px]">{recent.length ? t('last {n}', { n: recent.length }) : t('none yet')}</span>
      </header>
      <div className="relative pb-7">
        <div dir="ltr" ref={plotRef} className="relative h-[238px] max-sm:h-[210px]">
          <div className="absolute inset-0 flex flex-col justify-between" aria-hidden="true">
            {[1, 0.75, 0.5, 0.25, 0].map((t, i) => (
              <div key={t} className="relative h-0 pl-11 max-sm:pl-[38px]">
                <motion.i className="block origin-left border-t border-dashed border-[var(--cb-line-2)]" initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 1.1, ease: EXPO, delay: 0.55 + i * 0.06 }} />
                <span className="cb-faint absolute -top-2 left-0 w-9 text-right text-[11px] max-sm:w-8">{t.toFixed(2)}</span>
              </div>
            ))}
          </div>
          {reviewAt != null && line(reviewAt, 'review')}
          {blockAt != null && line(blockAt, 'block')}

          <div
            role="group"
            aria-label={t('Recent payments by model score. Use the arrow keys to read each one.')}
            className="absolute inset-y-0 left-11 right-0 grid grid-cols-12 max-sm:left-[38px]"
            onPointerLeave={() => setHover(-1)}
          >
            {Array.from({ length: SLOTS }, (_, i) => {
              const p = slot(i)
              const on = p && i - offset === shown
              return (
                <button
                  key={i}
                  ref={(el) => { btns.current[i] = el }}
                  type="button"
                  disabled={!p}
                  aria-label={p ? `${p.transaction_id}: score ${p.score.toFixed(2)}, ${p.decision.toLowerCase()}, ${dzd(p.amount_dzd)}` : t('No payment')}
                  onPointerEnter={() => p && setHover(i - offset)}
                  onFocus={() => p && setHover(i - offset)}
                  onBlur={() => setHover(-1)}
                  onClick={() => p && setPinned(i - offset)}
                  onKeyDown={onKey(i)}
                  className="group relative flex h-full justify-center rounded-[10px] focus-visible:outline-offset-[-2px] disabled:cursor-default"
                >
                  <span className="relative h-full w-[min(30px,66%)] overflow-hidden rounded-full">
                    {p ? (
                      <motion.span
                        className={`absolute inset-0 rounded-full ${on ? 'cb-lens' : 'cb-hatch'}`}
                        initial={{ y: '100%' }}
                        animate={{ y: `${fillY(Math.max(p.score, 0.03), 1)}%` }}
                        transition={{ duration: 1.1, ease: EXPO, delay: 0.55 + i * 0.045 }}
                      />
                    ) : (
                      <span className="absolute inset-x-0 bottom-0 h-3 rounded-full border border-dashed border-[var(--cb-line-2)]" />
                    )}
                  </span>
                </button>
              )
            })}
            {sel && (
              <motion.div
                className="pointer-events-none absolute left-0 top-0 z-[3]"
                style={{ width: `${100 / SLOTS}%` }}
                initial={{ x: `${(shown + offset) * 100}%`, y: tipY, opacity: 0 }}
                animate={{ x: `${(shown + offset) * 100}%`, y: tipY, opacity: 1 }}
                transition={{ x: { duration: 0.55, ease: EXPO }, y: { duration: 0.55, ease: EXPO }, opacity: { duration: 0.4, delay: 1.2 } }}
                aria-hidden="true"
              >
                <motion.div
                  className="cb-tip absolute left-1/2 top-0 min-w-[164px] rounded-xl px-3 py-2.5 text-xs"
                  initial={false}
                  animate={{ x: `-${10 + ((shown + offset) / (SLOTS - 1)) * 80}%` }}
                  transition={{ duration: 0.55, ease: EXPO }}
                >
                  <p className="mb-[7px] flex items-center justify-between gap-2 font-semibold">
                    <span className="whitespace-nowrap font-mono">{sel.transaction_id.slice(0, 13)}</span>
                  </p>
                  <dl className="m-0 grid gap-1">
                    <div className="flex justify-between gap-[18px]"><dt className="opacity-70">{t('Score')}</dt><dd className="m-0 font-semibold">{sel.score.toFixed(2)}</dd></div>
                    <div className="flex justify-between gap-[18px]"><dt className="opacity-70">{t('Amount')}</dt><dd className="m-0 font-semibold">{dzd(sel.amount_dzd)}</dd></div>
                    <div className="flex justify-between gap-[18px]">
                      <dt className="opacity-70">{t('Decision')}</dt>
                      <dd className={`m-0 font-semibold ${sel.decision === 'APPROVE' ? 'is-up' : sel.decision === 'BLOCK' ? 'is-down' : ''}`}>{t(sel.decision.toLowerCase())}</dd>
                    </div>
                  </dl>
                </motion.div>
              </motion.div>
            )}
          </div>
        </div>
        {!recent.length && (
          <p className="cb-muted absolute inset-x-0 top-[40%] text-center text-[13px]">{t('No payments checked yet. Make one on New Payment.')}</p>
        )}
      </div>
    </>
  )
}

/* ── Heatmap: when payments arrive ───────────────────────────────────────── */

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const DAYPARTS = ['12 AM – 8 AM', '8 AM – 12 PM', '12 PM – 4 PM', '4 PM – 12 AM']
const DAYPART_SHORT = ['12–8a', '8a–12p', '12–4p', '4p–12a']

export function Heatmap({ grid }) {
  const { t } = useI18n()
  const max = Math.max(...grid.flat(), 0)
  const level = (v) => (v <= 0 ? 0 : Math.max(1, Math.ceil((v / max) * 4)))
  const [hot, setHot] = useState(null)
  const cardRef = useRef(null)
  const first = useRef(true)
  useEffect(() => { first.current = false }, [])

  const show = (r, c, el) => {
    const card = cardRef.current?.getBoundingClientRect()
    const rc = el.getBoundingClientRect()
    if (card) setHot({ r, c, x: rc.left - card.left + rc.width / 2, y: rc.top - card.top })
  }

  return (
    <div dir="ltr" ref={cardRef} className="relative">
      <header className="mb-3.5 flex min-h-8 items-center gap-2.5">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          {t('Payments by time')} <InfoDot text={t('When the checked payments arrived, by weekday and part of the day.')} />
        </h2>
        <div className="cb-faint ml-auto flex items-center gap-1 text-[11px]" aria-hidden="true">
          <span className="mx-[3px]">0</span>
          {[0, 1, 2, 3, 4].map((l) => <i key={l} className={`h-3.5 w-3.5 rounded ${l >= 3 ? 'max-sm:hidden' : ''}`} style={{ background: `var(--cb-heat-${l})` }} />)}
          <span className="mx-[3px]">{Math.max(max, 1)}+</span>
        </div>
      </header>
      <div
        className="grid grid-cols-[98px_repeat(7,minmax(0,1fr))] items-center gap-[7px] max-md:grid-cols-[50px_repeat(7,minmax(0,1fr))] max-md:gap-[5px]"
        role="img"
        aria-label={t('Payments by time')}
        onPointerLeave={() => setHot(null)}
      >
        <span />
        {DAYS.map((d) => <span key={d} className="cb-faint text-center text-[11px]">{t(d)}</span>)}
        {grid.map((row, r) => (
          <div key={r} className="contents">
            <span className="cb-faint whitespace-nowrap text-[11px]">
              <span className="max-md:hidden">{t(DAYPARTS[r])}</span><span className="md:hidden">{t(DAYPART_SHORT[r])}</span>
            </span>
            {row.map((v, c) => (
              <span key={c} className="h-8 max-md:h-[26px]" onPointerEnter={(e) => show(r, c, e.currentTarget)}>
                <motion.i
                  className="block h-full rounded-[10px] max-md:rounded-[7px]"
                  style={{
                    background: `var(--cb-heat-${level(v)})`,
                    boxShadow: hot && hot.r === r && hot.c === c ? '0 0 0 2px var(--cb-surface), 0 0 0 3.5px var(--cb-primary)' : undefined,
                    transition: 'background-color .35s, box-shadow .2s',
                  }}
                  initial={first.current ? { scale: 0.3, opacity: 0 } : { scale: 0.7, opacity: 0.5 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ duration: 0.7, ease: BACK, delay: 0.6 + (r * 7 + c) * 0.027 }}
                />
              </span>
            ))}
          </div>
        ))}
      </div>
      <AnimatePresence>
        {hot && (
          <motion.div
            className="cb-tip pointer-events-none absolute left-0 top-0 z-[3] grid gap-px whitespace-nowrap rounded-[10px] px-[11px] py-[7px] text-xs"
            initial={{ opacity: 0, scale: 0.94, x: hot.x, y: hot.y - 52 }}
            animate={{ opacity: 1, scale: 1, x: hot.x, y: hot.y - 52 }}
            exit={{ opacity: 0, scale: 0.94 }}
            transition={{ duration: 0.3, ease: BACK }}
            style={{ translateX: '-50%' }}
            aria-hidden="true"
          >
            <b className="font-semibold">{t('{n} payments', { n: grid[hot.r][hot.c] })}</b>
            <span className="opacity-70">{t(DAYS[hot.c])}, {t(DAYPARTS[hot.r])}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

/* ── Donut: how the decisions split ──────────────────────────────────────── */

const GAP = 1.4

export function Donut({ title, tip, parts }) {
  const { t } = useI18n()
  const total = parts.reduce((s, p) => s + p.value, 0)
  const [focus, setFocus] = useState(-1)
  const first = useRef(true)
  useEffect(() => { first.current = false }, [])

  let acc = 0
  const segs = parts.map((p) => {
    const s = { start: acc, len: total ? (p.value / total) * 100 : 0 }
    acc += s.len
    return s
  })
  const big = parts.reduce((b, p, j) => (p.value > (parts[b]?.value ?? 0) ? j : b), 0)
  const k = focus < 0 ? big : focus
  const p = parts[k]

  return (
    <>
      <header className="mb-3.5 flex min-h-8 items-center">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">{t(title)} <InfoDot text={t(tip)} /></h2>
      </header>
      <div className="grid grid-cols-[minmax(0,1fr)_168px] items-center gap-[18px] max-sm:grid-cols-1">
        <div className="min-w-0">
          <p className="text-[26px] font-semibold leading-[1.1] tracking-[-0.025em]">
            <Count value={total} format={(n) => Math.round(n).toLocaleString('en-GB')} duration={1.3} delay={0.8} />
          </p>
          <p className="cb-faint mt-1.5 text-[12.5px]">{t('payments checked')}</p>
          <ul className="m-0 mt-3.5 grid list-none gap-0.5 p-0">
            {parts.map((part, i) => (
              <li key={part.label}>
                <button
                  type="button"
                  aria-pressed={focus === i}
                  aria-label={`${t(part.label)}: ${part.value}${total ? ` (${Math.round((part.value / total) * 100)}%)` : ''}`}
                  onPointerEnter={() => setFocus(i)}
                  onPointerLeave={() => setFocus(-1)}
                  onFocus={() => setFocus(i)}
                  onBlur={() => setFocus(-1)}
                  onClick={() => setFocus((f) => (f === i ? -1 : i))}
                  className={`-ml-2 flex w-full items-center gap-[9px] rounded-[9px] px-2 py-1.5 transition-[background-color,opacity] duration-200 hover:bg-[var(--cb-well)] ${focus >= 0 && focus !== i ? 'opacity-40' : ''}`}
                >
                  <i className="h-2.5 w-2.5 flex-none rounded-[3px]" style={{ background: part.color ?? `var(--cb-c${i + 1})` }} />
                  <span className="cb-muted flex-1 text-start text-[12.5px]">{t(part.label)}</span>
                  <b className="text-[12.5px] font-semibold"><Count value={part.value} format={(n) => Math.round(n).toLocaleString('en-GB')} duration={1.1} delay={0.8} /></b>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div dir="ltr" className="relative aspect-square w-[168px] max-sm:row-start-1 max-sm:w-40 max-sm:justify-self-center">
          <svg viewBox="0 0 160 160" className="block h-full w-full overflow-visible" role="img" aria-label={t(title)}>
            <circle cx="80" cy="80" r="62" fill="none" stroke="var(--cb-well)" strokeWidth={20} />
            {segs.map((s, i) => (
              <motion.circle
                key={i}
                cx="80" cy="80" r="62" fill="none" strokeWidth={20}
                stroke={parts[i].color ?? `var(--cb-c${i + 1})`}
                className="cursor-pointer"
                onPointerEnter={() => setFocus(i)}
                onPointerLeave={() => setFocus(-1)}
                initial={{ pathLength: 0, rotate: -90 }}
                animate={{
                  pathLength: Math.max(0, s.len - GAP) / 100,
                  rotate: -90 + (s.start + GAP / 2) * 3.6,
                  opacity: focus < 0 || focus === i ? 1 : 0.32,
                  scale: focus === i ? 1.06 : 1,
                }}
                transition={{
                  pathLength: { duration: 1.1, ease: IN_OUT, delay: 0.7 + i * 0.18 },
                  rotate: { duration: 1.1, ease: IN_OUT, delay: 0.7 + i * 0.18 },
                  default: { duration: 0.45, ease: BACK },
                }}
                style={{ originX: '50%', originY: '50%' }}
              />
            ))}
          </svg>
          <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
            <b className="text-[26px] font-semibold leading-[1.1] tracking-[-0.03em]">
              <Count value={total && p ? (p.value / total) * 100 : 0} format={(n) => `${Math.round(n)}%`} duration={0.6} />
            </b>
            <small className="cb-faint text-xs">{total ? t(p?.label) : t('no data')}</small>
          </div>
        </div>
      </div>
    </>
  )
}
