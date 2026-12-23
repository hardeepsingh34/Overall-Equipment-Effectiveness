import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import Notice from './components/common/Notice.jsx'
import StaffLayout from './components/layout/StaffLayout.jsx'
import Account from './pages/admin/Account.jsx'
import Live from './pages/admin/Live.jsx'
import Meeting from './pages/admin/Meeting.jsx'
import Plan from './pages/admin/Plan.jsx'
import Plcs from './pages/admin/Plcs.jsx'
import PlcSetup from './pages/admin/PlcSetup.jsx'
import Reasons from './pages/admin/Reasons.jsx'
import Reports from './pages/admin/Reports.jsx'
import Screens from './pages/admin/Screens.jsx'
import Shifts from './pages/admin/Shifts.jsx'
import System from './pages/admin/System.jsx'
import Users from './pages/admin/Users.jsx'
import Login from './pages/Login.jsx'
import Machine from './pages/operator/Machine.jsx'
import Machines from './pages/operator/Machines.jsx'

const Display = lazy(() => import('./pages/Display.jsx'))
const ScreenEditor = lazy(() => import('./pages/admin/ScreenEditor.jsx'))

const ADMIN_LINKS = [
  ['/admin', 'Live'], ['/admin/plan', 'Plan'], ['/admin/reports', 'Reports'], ['/admin/meeting', 'Meeting'], ['/admin/plcs', 'PLCs'], ['/admin/shifts', 'Shifts'], ['/admin/reasons', 'Reasons'],
  ['/admin/screens', 'Screens'], ['/admin/users', 'Users'], ['/admin/system', 'System'], ['/admin/account', 'Account'],
]
const OPERATOR_LINKS = [['/operator', 'Machines'], ['/operator/account', 'Account']]

export default function App() {
  return (
    <Suspense fallback={null}>
      <Routes>
        <Route path="/display/:slug" element={<Display />} />
        <Route path="/login" element={<Login />} />
        <Route path="/admin" element={<StaffLayout links={ADMIN_LINKS} adminOnly />}>
          <Route index element={<Live />} />
          <Route path="plan" element={<Plan />} />
          <Route path="plcs" element={<Plcs />} />
          <Route path="plcs/:id" element={<PlcSetup />} />
          <Route path="shifts" element={<Shifts />} />
          <Route path="reports" element={<Reports />} />
          <Route path="meeting" element={<Meeting />} />
          <Route path="reasons" element={<Reasons />} />
          <Route path="screens" element={<Screens />} />
          <Route path="screens/:slug" element={<ScreenEditor />} />
          <Route path="users" element={<Users />} />
          <Route path="system" element={<System />} />
          <Route path="account" element={<Account />} />
        </Route>
        <Route path="/operator" element={<StaffLayout links={OPERATOR_LINKS} />}>
          <Route index element={<Machines />} />
          <Route path="account" element={<Account />} />
          <Route path=":id" element={<Machine />} />
        </Route>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="*" element={<main className="page"><Notice>This page does not exist.</Notice></main>} />
      </Routes>
    </Suspense>
  )
}
