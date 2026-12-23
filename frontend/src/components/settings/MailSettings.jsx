import { useEffect, useState } from 'react'
import { getMail, saveMail, sendMail } from '../../api/settings.js'
import { useAction } from '../../hooks/useAction.js'
import Field from '../common/Field.jsx'
import Notice from '../common/Notice.jsx'

const when = (iso) => new Date(iso).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })

export default function MailSettings() {
  const [mail, setMail] = useState(null)
  const [message, setMessage] = useState('')
  const { run, busy, error } = useAction()
  const load = async () => setMail(await getMail())
  useEffect(() => { run(load) }, [])

  const save = (event) => {
    event.preventDefault()
    const v = new FormData(event.currentTarget)
    setMessage('')
    run(async () => {
      await saveMail({ enabled: v.has('enabled'), send_at: v.get('send_at'),
        recipients: v.get('recipients').split(/[\s,;]+/).filter(Boolean) })
      await load()
      setMessage('Saved.')
    })
  }
  const send = () => {
    setMessage('')
    run(async () => {
      try { await sendMail() } finally { await load() }
      setMessage('Sent. Check that it arrived, also in the spam folder.')
    })
  }

  return (
    <section className="card">
      <h2>Daily email</h2>
      <p className="muted">Sends yesterday’s production with a PDF and an Excel file, once all shifts of that day are finished.</p>
      {mail && !mail.server && <Notice>No mail server is set up yet. The IT team’s details go in backend/.env: see “Daily email” in the README.</Notice>}
      {mail && (
        <form className="stack" onSubmit={save}>
          <Field label="Send to" hint="One address on each line">
            <textarea name="recipients" rows={4} defaultValue={mail.recipients.join('\n')} placeholder="name@company.com" />
          </Field>
          <Field label="Send at" name="send_at" type="time" defaultValue={mail.send_at.slice(0, 5)} hint="If a night shift ends later, the email waits for it" />
          <label className="check"><input type="checkbox" name="enabled" defaultChecked={mail.enabled} /> Send every day</label>
          <div className="row">
            <button className="primary" disabled={busy}>Save</button>
            <button type="button" disabled={busy || !mail.server || !mail.recipients.length} onClick={send}>{busy ? 'Please wait…' : 'Send yesterday’s report now'}</button>
          </div>
        </form>
      )}
      {mail?.server && <p className="muted">From {mail.sender ?? 'nobody (OEE_SMTP_FROM is missing)'} through {mail.server}. {mail.last_sent ? `Last sent ${when(mail.last_sent)}.` : 'Nothing sent yet.'}</p>}
      {message && <Notice kind="success">{message}</Notice>}
      {(error || mail?.error) && <Notice kind="error">{error || `Last attempt: ${mail.error}`}</Notice>}
    </section>
  )
}
