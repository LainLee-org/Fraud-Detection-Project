import { useLayoutEffect, useRef } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { motion } from 'motion/react'
import { Bell, ClipboardCheck, ShieldAlert, LayoutGrid, ListTree, ScanQrCode } from 'lucide-react'
import BackendStatus from '../components/BackendStatus'
import { EXPO, Logo } from '../components/corbel'
import useApi from '../hooks/useApi'
import { getSummary } from '../services/api'
import { LANGS, useI18n } from '../i18n'
import { Segmented } from '../components/corbel'

// Customer first, then the bank analyst's screens. A real system would keep these as two apps.
const TABS = [
  { to: '/', label: 'Dashboard', icon: LayoutGrid, end: true },
  { to: '/qr-scanner', label: 'New Payment', icon: ScanQrCode },
  { to: '/alerts', label: 'Fraud Alerts', icon: ShieldAlert },
  { to: '/reviews', label: 'Review Queue', icon: ClipboardCheck, count: true },
  { to: '/transactions', label: 'Transactions', icon: ListTree },
]

const isActive = (tab, path) => (tab.end ? path === tab.to : path.startsWith(tab.to))

export default function AppLayout() {
  const { t, lang, setLang } = useI18n()
  const { pathname } = useLocation()
  const mainRef = useRef(null)
  const { data: summary } = useApi(getSummary, 5000)
  const waiting = summary?.awaiting_review ?? 0

  useLayoutEffect(() => {
    mainRef.current?.scrollTo({ top: 0 })
  }, [pathname])

  return (
    <div data-theme="light" data-palette="mono" className="cb relative isolate h-full w-full min-w-0 overflow-x-clip lg:overflow-hidden">
      <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden lg:absolute" aria-hidden="true"><i /><i /><i /></div>

      <div className="relative mx-auto flex h-full w-full max-w-[100rem] flex-col">
        {/* The dock: a dark pill at the left edge (lg+), a bar at the bottom below. */}
        <div className="fixed inset-x-0 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 flex justify-center lg:absolute lg:inset-x-auto lg:bottom-0 lg:left-5 lg:top-0 lg:items-center">
          <motion.nav
            aria-label={t('Shortcuts')}
            className="relative flex gap-1 rounded-full bg-[var(--cb-dock)] p-1.5 text-[var(--cb-on-dock)] shadow-[0_20px_40px_-18px_rgba(10,20,30,.5)] lg:flex-col lg:p-2"
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.7, ease: EXPO, delay: 0.1 }}
          >
            {TABS.map(({ to, label, icon: Icon, end }) => (
              <NavLink key={to} to={to} end={end} aria-label={t(label)} className="cb-dock-btn lg:hidden">
                <Icon size={18} aria-hidden="true" />
              </NavLink>
            ))}
            <span className="mx-1 my-2.5 w-px bg-white/15 lg:hidden" aria-hidden="true" />
            <NavLink to="/reviews" aria-label={t('Review queue, {n} waiting', { n: waiting })} className="cb-dock-btn">
              <Bell size={18} aria-hidden="true" />
              {waiting > 0 && (
                <span className="absolute right-[11px] top-[10px] h-2 w-2 rounded-full bg-[var(--cb-down)] shadow-[0_0_0_2px_var(--cb-dock)]" aria-hidden="true" />
              )}
              <span className="cb-tipr">{t('{n} waiting for review', { n: waiting })}</span>
            </NavLink>
            <span className="cb-dock-btn !opacity-100" title={t('Backend status')}>
              <BackendStatus compact />
            </span>
          </motion.nav>
        </div>

        {/* Top bar. */}
        <motion.header
          className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3.5 px-4 pb-3 pt-4 sm:px-6 lg:grid-cols-[auto_1fr_auto] lg:gap-5 lg:pb-5 lg:pl-[104px] lg:pr-7 lg:pt-[22px]"
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, ease: EXPO }}
        >
          <NavLink to="/" className="inline-flex min-w-0 items-center gap-2.5 rounded-[14px] text-start" aria-label={`Sentinel Finance: ${t('Dashboard')}`}>
            <span className="grid h-10 w-10 flex-none place-items-center rounded-[13px] bg-[var(--cb-pill)] text-[var(--cb-on-pill)]"><Logo className="h-5 w-5" /></span>
            <span className="grid min-w-0 leading-[1.2]">
              <b className="truncate text-[17px] font-bold tracking-[-0.02em] max-md:text-[15px]">Sentinel Finance</b>
              <small className="cb-muted whitespace-nowrap text-xs max-xl:hidden">{t('Fraud detection for instant payments')}</small>
            </span>
          </NavLink>

          <nav aria-label={t('Primary')} className="hidden min-w-0 justify-self-center lg:block">
            <div className="cb-noscroll max-w-full overflow-x-auto rounded-full bg-[var(--cb-glass)] shadow-[inset_0_0_0_1px_var(--cb-rim)]">
              <div className="relative flex w-max gap-0.5 p-1">
                {TABS.map((tab) => {
                  const on = isActive(tab, pathname)
                  return (
                    <NavLink
                      key={tab.to}
                      to={tab.to}
                      end={tab.end}
                      aria-current={on ? 'page' : undefined}
                      className={`relative inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-4 py-2.5 text-[13.5px] font-semibold transition-colors ${
                        on ? 'text-[var(--cb-on-pill)]' : 'hover:bg-[var(--cb-well)]'
                      }`}
                    >
                      {on && (
                        <motion.span layoutId="tab-pill" className="absolute inset-0 rounded-full bg-[var(--cb-pill)]" transition={{ duration: 0.5, ease: EXPO }} />
                      )}
                      <span className="relative">{t(tab.label)}</span>
                      {tab.count && waiting > 0 && (
                        <span className={`relative min-w-5 rounded-full px-1.5 text-center text-[11px] font-bold leading-4 ${on ? 'bg-white/20' : 'cb-well'}`}>{waiting}</span>
                      )}
                    </NavLink>
                  )
                })}
              </div>
            </div>
          </nav>

          <div className="flex items-center justify-self-end gap-2.5">
            <span className="cb-muted text-[12.5px] max-xl:hidden">{t('Simulated payments only. No real funds move.')}</span>
            <Segmented small label={t('Language')} items={LANGS.map((l) => ({ id: l.id, label: l.short }))} value={lang} onChange={setLang} />
          </div>
        </motion.header>

        <main ref={mainRef} className="cb-scroll min-w-0 flex-1 overflow-y-auto px-4 pb-[120px] sm:px-6 lg:pb-10 lg:pl-[104px] lg:pr-7">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
