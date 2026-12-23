import { useCallback, useEffect, useState } from 'react'
import { addUser, listUsers, resetPassword, updateUser } from '../../api/users.js'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import { useAction } from '../../hooks/useAction.js'

function UserRow({ user, isMe, onChanged }) {
  const [resetting, setResetting] = useState(false)
  const [done, setDone] = useState(false)
  const { run, busy, error } = useAction()
  const change = (part) => run(async () => {
    await updateUser(user.id, { role: user.role, is_active: user.is_active, ...part })
    await onChanged()
  })
  const reset = (event) => {
    event.preventDefault()
    const password = new FormData(event.currentTarget).get('password')
    run(async () => { await resetPassword(user.id, password); setResetting(false); setDone(true) })
  }
  return (
    <tr className={user.is_active ? '' : 'off'}>
      <td>{user.username}{isMe && ' (you)'}</td>
      <td>
        <select aria-label={`Role of ${user.username}`} value={user.role} disabled={busy || isMe} onChange={(e) => change({ role: e.target.value })}>
          <option value="operator">Operator</option><option value="admin">Admin</option>
        </select>
      </td>
      <td className="end">
        {resetting ? (
          <form className="row actions" onSubmit={reset}>
            <input name="password" type="password" required minLength={8} autoComplete="new-password"
              aria-label={`New password for ${user.username}`} placeholder="New password" />
            <button disabled={busy}>Save</button>
            <button type="button" onClick={() => setResetting(false)}>Cancel</button>
          </form>
        ) : !isMe && (
          <div className="row actions">
            {done && <span className="muted">Password changed</span>}
            <button onClick={() => { setResetting(true); setDone(false) }}>Reset password</button>
            <button disabled={busy} onClick={() => change({ is_active: !user.is_active })}>{user.is_active ? 'Disable' : 'Enable'}</button>
          </div>
        )}
        {error && <div className="bad">{error}</div>}
      </td>
    </tr>
  )
}

export default function Users() {
  const { user: me } = useAuth()
  const [users, setUsers] = useState([])
  const { run, busy, error } = useAction()
  const load = useCallback(async () => setUsers(await listUsers()), [])
  useEffect(() => { run(load) }, [load])
  const submit = (event) => {
    event.preventDefault()
    const form = event.currentTarget
    const body = Object.fromEntries(new FormData(form))
    run(async () => { await addUser(body); form.reset(); await load() })
  }
  return (
    <section className="card">
      <h1>Users</h1>
      <p className="muted">Operators can only enter breakdown and reject reasons. Admins can change everything.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Username</th><th>Role</th><th /></tr></thead>
          <tbody>{users.map((u) => <UserRow key={u.id} user={u} isMe={u.id === me.id} onChanged={load} />)}</tbody>
        </table>
      </div>
      <h2>Add a user</h2>
      <form className="row" onSubmit={submit}>
        <Field label="Username" name="username" maxLength={50} autoComplete="off" />
        <Field label="Password (8 or more)" name="password" type="password" minLength={8} autoComplete="new-password" />
        <Field label="Role"><select name="role"><option value="operator">Operator</option><option value="admin">Admin</option></select></Field>
        <button disabled={busy}>Add user</button>
      </form>
      {error && <Notice kind="error">{error}</Notice>}
    </section>
  )
}
