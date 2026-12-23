import { useState } from 'react'
import { Navigate, NavLink, Outlet, useLocation } from 'react-router'
import { useAuth } from '../../context/AuthContext.jsx'
import Notice from '../common/Notice.jsx'

/** Header and login check. links: [[path, label]] */
export default function StaffLayout({ links, adminOnly = false }) {
  const { user, error, check, logout } = useAuth()
  const [logoutError, setLogoutError] = useState('')
  const location = useLocation()

  if (error) {
    return <main className="page"><Notice kind="error">{error}</Notice><button onClick={check}>Try again</button></main>
  }
  if (user === undefined) return null
  if (user === null) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (adminOnly && user.role !== 'admin') return <Navigate to="/operator" replace />

  return (
    <>
      <header className="topbar">
        <strong>OEE dashboard</strong>
        <nav>
          {links.map(([to, label]) => <NavLink key={to} to={to} end={to === '/admin' || to === '/operator'}>{label}</NavLink>)}
          {user.role === 'admin' && (adminOnly
            ? <NavLink to="/operator">Operator page</NavLink> : <NavLink to="/admin">Admin</NavLink>)}
        </nav>
        <span className="who">{user.username}</span>
        <button onClick={() => logout().catch((e) => setLogoutError(e.message))}>Log out</button>
      </header>
      <main className="page">
        {logoutError && <Notice kind="error">{logoutError}</Notice>}
        <Outlet />
      </main>
    </>
  )
}
