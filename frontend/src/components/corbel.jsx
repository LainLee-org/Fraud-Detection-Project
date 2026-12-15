import { useEffect, useRef, useState } from 'react'
import {
  animate, motion, useMotionValue, useReducedMotion, useTransform,
} from 'motion/react'
import { Info } from 'lucide-react'
import { useI18n } from '../i18n'

// Small building blocks for the Corbel-style look (tokens live in styles/corbel.css).

export const EXPO = [0.16, 1, 0.3, 1]
export const IN_OUT = [0.65, 0, 0.35, 1]
export const BACK = [0.22, 1, 0.36, 1]

export function Logo({ className = '' }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M4.5 3.5h15v4.2h-4.6v4.4h-4.4v4.4H6.6v4h-2.1z" fill="currentColor" />
    </svg>
  )
}

/** A figure that counts up to its value, through a formatter. */
export function Count({ value, format, duration = 1.2, delay = 0, className }) {
  const reduce = useReducedMotion()
  const mv = useMotionValue(0)
  const text = useTransform(mv, (v) => format(v))
  useEffect(() => {
    if (reduce) {
      mv.set(value)
      return undefined
    }
    const c = animate(mv, value, { duration, delay, ease: [0.33, 1, 0.68, 1] })
    return () => c.stop()
  }, [value, duration, delay, reduce, mv])
  return <motion.span className={className}>{text}</motion.span>
}

export function InfoDot({ text }) {
  return (
    <span className="cb-faint inline-grid place-items-center rounded-full" tabIndex={0} role="note" aria-label={text} title={text}>
      <Info size={14} aria-hidden="true" />
    </span>
  )
}

/** A card landing in reading order: up, a touch of scale, settle. */
export function Land({ i = 0, className = '', children, label }) {
  const { t } = useI18n()
  return (
    <motion.section
      aria-label={label && t(label)}
      className={className}
      initial={{ opacity: 0, y: 26, scale: 0.985 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.9, ease: EXPO, delay: 0.05 + i * 0.07 }}
    >
      {children}
    </motion.section>
  )
}

/** Equal-column segmented control; the pill only ever moves sideways. */
export function Segmented({ items, value, onChange, label, small = false }) {
  const i = Math.max(0, items.findIndex((x) => x.id === value))
  return (
    <div dir="ltr" role="group" aria-label={label} className="cb-well relative inline-grid auto-cols-fr grid-flow-col rounded-full p-[3px]">
      <span className="pointer-events-none absolute inset-y-[3px] left-[3px]" style={{ width: `calc((100% - 6px) / ${items.length})` }} aria-hidden="true">
        <motion.span
          className="block h-full rounded-full bg-[var(--cb-glass-3)] shadow-[0_2px_8px_rgba(20,40,56,.1)]"
          initial={false}
          animate={{ x: `${i * 100}%` }}
          transition={{ duration: 0.5, ease: EXPO }}
        />
      </span>
      {items.map((it) => (
        <button
          key={it.id}
          type="button"
          aria-pressed={it.id === value}
          onClick={() => onChange(it.id)}
          className={`relative z-[1] inline-flex items-center justify-center whitespace-nowrap rounded-full font-semibold transition-colors ${
            small ? 'h-7 px-[11px] text-xs' : 'h-8 px-3.5 text-[12.5px]'
          } ${it.id === value ? '' : 'cb-muted hover:text-[var(--cb-text)]'}`}
        >
          {it.label}
        </button>
      ))}
    </div>
  )
}

/** Page title: letters ride up out of a per-word mask. */
export function RiseTitle({ text }) {
  const words = text.split(' ')
  let n = 0
  return (
    <h1 aria-label={text} className="whitespace-nowrap text-[28px] font-semibold leading-[1.04] tracking-[-0.025em] lg:text-[clamp(28px,2.4vw,38px)]">
      {words.map((w, wi) => (
        <span key={`${text}-${wi}`} aria-hidden="true">
          <span className="-mb-[.08em] inline-block overflow-hidden pb-[.08em] align-top">
            {[...w].map((c, ci) => {
              const d = n++ * 0.02
              return (
                <motion.span key={ci} className="inline-block" initial={{ y: '110%' }} animate={{ y: 0 }} transition={{ duration: 0.8, ease: EXPO, delay: d }}>
                  {c}
                </motion.span>
              )
            })}
          </span>
          {wi < words.length - 1 ? ' ' : null}
        </span>
      ))}
    </h1>
  )
}

/** Measures an element, so charts can place a tooltip against the bar height. */
export function useSize() {
  const ref = useRef(null)
  const [size, setSize] = useState({ w: 0, h: 0 })
  useEffect(() => {
    const el = ref.current
    if (!el) return undefined
    const ro = new ResizeObserver(([e]) => {
      if (e) setSize({ w: e.contentRect.width, h: e.contentRect.height })
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return [ref, size]
}
