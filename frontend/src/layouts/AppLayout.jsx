import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import {
  LayoutDashboard, ScanQrCode, ListTree, ClipboardCheck, ShieldCheck, Menu, X,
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

export default function AppLayout() {
  const [open, setOpen] = useState(false)

  const sidebar = (
    <nav className="flex h-full flex-col bg-navy-900 text-slate-300" aria-label="Main">
      <div className="flex items-center gap-2.5 px-5 py-5 text-white">
        <ShieldCheck className="h-6 w-6 text-accent" />
        <span className="text-lg font-semibold tracking-tight">Sentinel Finance</span>
      </div>
      {NAV.map(([role, links]) => (
        <div key={role} className="mt-4 px-3">
          <p className="mb-1 px-3 text-xs font-semibold tracking-wider text-slate-500 uppercase">{role}</p>
          <ul className="space-y-1">
            {links.map(({ to, label, icon: Icon, end }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={end}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
                      isActive ? 'bg-navy-700 text-white' : 'hover:bg-navy-800 hover:text-white'
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
      <p className="mt-auto px-5 pb-5 text-xs leading-relaxed text-slate-400">
        Hackathon prototype. Synthetic data only. Payment decisions are simulated.
      </p>
    </nav>
  )

  return (
    <div className="flex h-full">
      <aside className="hidden w-60 shrink-0 md:block">{sidebar}</aside>

      {open && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
          <aside className="relative h-full w-64">{sidebar}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-line bg-white px-4 py-3 md:px-8">
          <button
            className="rounded-md p-1.5 text-ink hover:bg-surface md:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-label={open ? 'Close menu' : 'Open menu'}
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
          <span className="hidden text-sm text-muted md:inline">Simulated payments only. No real funds move.</span>
          <BackendStatus />
        </header>
        <main className="flex-1 overflow-y-auto px-4 py-6 md:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
