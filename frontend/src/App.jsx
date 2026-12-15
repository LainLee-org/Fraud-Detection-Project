import { Routes, Route } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import Dashboard from './pages/Dashboard'
import QrScanner from './pages/QrScanner'
import Transactions from './pages/Transactions'
import ReviewQueue from './pages/ReviewQueue'
import Alerts from './pages/Alerts'
import TransactionDetails from './pages/TransactionDetails'
import CaseReport from './pages/CaseReport'

export default function App() {
  return (
    <Routes>
      <Route path="transactions/:id/report" element={<CaseReport />} />
      <Route element={<AppLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="qr-scanner" element={<QrScanner />} />
        <Route path="transactions" element={<Transactions />} />
        <Route path="transactions/:id" element={<TransactionDetails />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="reviews" element={<ReviewQueue />} />
        <Route path="*" element={<div className="text-muted">Page not found.</div>} />
      </Route>
    </Routes>
  )
}
