import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  LayoutDashboard, ScanQrCode, ListTree, ClipboardCheck, ShieldCheck, Menu, X, User, Landmark,
} from 'lucide-react'
import BackendStatus from '../components/BackendStatus'

// Grouped by who uses the screen. A real system would keep these as two separate apps.
const NAV = [
  ['Customer', [{ to: '/qr-scanner', label: 'New Payment', icon: ScanQrCode }]],
  ['Bank analyst', [
    { to: '/reviews', label: 'Review Queue', icon: ClipboardCheck },
    { to: '/transactions', label: 'Transactions', icon: ListTree },
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  ]],
]

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  return hour < 18 ? 'Good afternoon' : 'Good evening'
}

// A narrow black bar of icons that opens to show names on hover or keyboard focus.
// `open` keeps it wide, for the phone menu.
function Sidebar({ open = false, onNavigate }) {
  const reveal = open
    ? 'max-w-44 opacity-100'
    : 'max-w-0 opacity-0 group-hover:max-w-44 group-hover:opacity-100 group-focus-within:max-w-44 group-focus-within:opacity-100'
  return (
    <nav
      aria-label="Main"
      className={`group flex h-full flex-col overflow-hidden rounded-3xl bg-ink py-4 text-slate-300 transition-[width] duration-200 ${
        open ? 'w-64' : 'w-16 hover:w-60 focus-within:w-60'
      }`}
    >
      <div className="flex items-center px-[18px] pb-4 text-white">
        <ShieldCheck className="h-7 w-7 shrink-0" aria-hidden="true" />
        <span className={`overflow-hidden pl-3 text-lg font-semibold whitespace-nowrap transition-all duration-200 ${reveal}`}>
          Sentinel Finance
        </span>
      </div>
      {NAV.map(([role, links]) => (
        <div key={role} className="mt-3 px-2">
          <p className={`overflow-hidden px-3 pb-1 text-xs font-semibold tracking-wider whitespace-nowrap text-slate-500 uppercase transition-all duration-200 ${open ? 'max-h-6' : 'max-h-0 group-hover:max-h-6 group-focus-within:max-h-6'}`}>
            {role}
          </p>
          <ul className="space-y-1">
            {links.map(({ to, label, icon: Icon, end }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={end}
                  onClick={onNavigate}
                  title={label}
                  className={({ isActive }) =>
                    `flex items-center rounded-2xl px-[14px] py-3 text-sm transition-colors ${
                      isActive ? 'bg-white text-ink' : 'hover:bg-white/10 hover:text-white'
                    }`
                  }
                >
                  <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                  <span className={`overflow-hidden pl-3 whitespace-nowrap transition-all duration-200 ${reveal}`}>{label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
      <p className={`mt-auto px-5 text-xs leading-relaxed text-slate-400 ${open ? '' : 'hidden group-hover:block group-focus-within:block'}`}>
        Hackathon prototype. Synthetic data only. Payment decisions are simulated.
      </p>
    </nav>
  )
}

export default function AppLayout() {
  const [open, setOpen] = useState(false)
  const analyst = useLocation().pathname !== '/qr-scanner'
  const RoleIcon = analyst ? Landmark : User

  return (
    <div className="h-full bg-surface p-2 md:p-5">
      <div className="flex h-full gap-3 rounded-[2rem] bg-panel p-2 md:gap-4 md:p-4">
        <aside className="relative hidden w-16 shrink-0 md:block">
          <div className="absolute inset-y-0 left-0 z-30">
            <Sidebar />
          </div>
        </aside>

        {open && (
          <div className="fixed inset-0 z-40 md:hidden">
            <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
            <aside className="relative h-full p-2">
              <Sidebar open onNavigate={() => setOpen(false)} />
            </aside>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex items-center justify-between gap-3 px-1 pb-3 md:px-2">
            <div className="flex items-center gap-2">
              <button
                className="rounded-full p-2 text-ink hover:bg-card md:hidden"
                onClick={() => setOpen((v) => !v)}
                aria-label={open ? 'Close menu' : 'Open menu'}
              >
                {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
              <div>
                <p className="text-sm font-semibold">{greeting()}</p>
                <p className="hidden text-xs text-muted md:block">Simulated payments only. No real funds move.</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <BackendStatus />
              <span className="inline-flex items-center gap-1.5 rounded-full bg-ink px-3 py-1.5 text-xs font-medium text-white">
                <RoleIcon className="h-3.5 w-3.5" aria-hidden="true" />
                {analyst ? 'Bank analyst' : 'Customer'}
              </span>
            </div>
          </header>
          <main className="flex-1 overflow-y-auto px-1 pb-2 md:px-2">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  )
}
