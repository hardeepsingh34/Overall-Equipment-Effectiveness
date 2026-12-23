import { useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import Field from '../components/common/Field.jsx'
import Notice from '../components/common/Notice.jsx'
import { useAuth } from '../context/AuthContext.jsx'

export default function Login() {
  const { user, login } = useAuth()
  const from = useLocation().state?.from
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={from ?? (user.role === 'admin' ? '/admin' : '/operator')} replace />

  const submit = async (event) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      await login(form.get('username'), form.get('password'))
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  return (
    <main className="login">
      <form className="card" onSubmit={submit}>
        <h1>OEE dashboard</h1>
        <Field label="Username" name="username" autoComplete="username" autoFocus />
        <Field label="Password" name="password" type="password" autoComplete="current-password" />
        <button className="primary" disabled={busy}>Log in</button>
        {error && <Notice kind="error">{error}</Notice>}
      </form>
    </main>
  )
}
