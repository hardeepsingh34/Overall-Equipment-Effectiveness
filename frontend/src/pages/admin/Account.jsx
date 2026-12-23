import { useState } from 'react'
import { changePassword } from '../../api/auth.js'
import Field from '../../components/common/Field.jsx'
import Notice from '../../components/common/Notice.jsx'

export default function Account() {
  const [message, setMessage] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    if (values.get('new') !== values.get('again')) {
      setMessage({ kind: 'error', text: 'The new passwords do not match.' })
      return
    }
    setBusy(true)
    try {
      await changePassword(values.get('current'), values.get('new'))
      form.reset()
      setMessage({ kind: 'success', text: 'Password changed. Other devices have been logged out.' })
    } catch (e) {
      setMessage({ kind: 'error', text: e.message })
    }
    setBusy(false)
  }

  return (
    <form className="card narrow" onSubmit={submit}>
      <h1>Change password</h1>
      <Field label="Current password" name="current" type="password" autoComplete="current-password" />
      <Field label="New password (8 characters or more)" name="new" type="password" minLength={8} autoComplete="new-password" />
      <Field label="New password again" name="again" type="password" minLength={8} autoComplete="new-password" />
      <button className="primary" disabled={busy}>Change password</button>
      {message && <Notice kind={message.kind}>{message.text}</Notice>}
    </form>
  )
}
