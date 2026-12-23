"""The daily production email. Off until an admin turns it on.

The mail server and its password are in backend/.env, never in the database, so they are
not in backups and cannot be changed from the website.
"""

import logging
import smtplib
import ssl
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from html import escape

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.repositories.settings_repository import SettingsRepository
from app.schemas.mail import MailIn, MailOut
from app.schemas.report import Report

from .excel_export import to_excel
from .pdf_export import duration, number, percent, to_pdf
from .report_service import ReportService
from .shift_calendar import runs_on

log = logging.getLogger(__name__)
SETTINGS, STATE = "mail", "mail_state"
TIMEOUT = 30
RETRY = timedelta(minutes=10)
CLOSING = timedelta(minutes=10)  # a finished shift is saved a little later
TOP = 5


class MailService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = SettingsRepository(session)

    def _saved(self) -> MailIn:
        return MailIn.model_validate(self.repository.value(SETTINGS, {}))

    def settings(self) -> MailOut:
        server, state = get_settings(), self.repository.value(STATE, {})
        return MailOut(**self._saved().model_dump(), server=server.smtp_host, sender=server.smtp_from,
                       last_sent=state.get("sent"), error=state.get("error"))

    def _remember(self, **changes) -> None:
        self.repository.set_value(STATE, {**self.repository.value(STATE, {}), **changes})
        self.session.commit()

    def save(self, data: MailIn, now: datetime) -> None:
        here = now.astimezone()
        self.repository.set_value(SETTINGS, data.model_dump(mode="json"))
        # Switching it on in the afternoon must not send this morning's email at once.
        passed = data.send_at <= here.time()
        self._remember(error=None, **({"done": here.date().isoformat()} if passed else {}))

    def send(self, day: date, now: datetime) -> None:
        """Email one day's report to everyone on the list."""
        recipients = self._saved().recipients
        if not recipients:
            raise AppError("Add at least one email address and save first.")
        service = ReportService(self.session)
        report = service.report(day, day)
        message = write_message(report, to_pdf(report), to_excel(report, service.stops(day, day)))
        self.session.rollback()  # do not hold a database connection while the mail server answers
        try:
            refused = deliver(message, recipients, get_settings())
        except AppError as err:
            self._remember(error=str(err), tried=now.isoformat())
            raise
        self._remember(sent=now.isoformat(), tried=now.isoformat(),
                       error=f"The mail server refused {', '.join(refused)}." if refused else None)

    def send_if_due(self, now: datetime) -> bool:
        """Send yesterday's report once a day, when all of its shifts are finished."""
        saved, state, here = self._saved(), self.repository.value(STATE, {}), now.astimezone()
        today, day = here.date(), here.date() - timedelta(days=1)
        if not saved.enabled or here.time() < saved.send_at or state.get("done") == today.isoformat():
            return False
        if state.get("error") and state.get("tried") and now - datetime.fromisoformat(state["tried"]) < RETRY:
            return False
        runs = runs_on(self.repository.schedules(), day)
        if any(run.end + CLOSING > now for run in runs):
            return False
        if runs:
            self.send(day, now)
        self._remember(done=today.isoformat())  # nothing is sent after a day off
        return bool(runs)


def write_message(report: Report, pdf: bytes, excel: bytes) -> EmailMessage:
    day, t = f"{report.first:%d-%m-%Y}", report.totals
    message = EmailMessage()
    message["Subject"] = f"Production report {day}: OEE {percent(t.oee)}" if report.shifts else f"Production report {day}: no data"
    heads = ["Machine", "OEE", "Good", "Target", "Reached", "Rejected", "Stopped", "Breakdown"]
    rows = [[name, percent(x.oee), number(x.good), number(x.target), percent(x.attainment), number(x.rejected),
             duration(x.stopped_sec), duration(x.breakdown_sec)]
            for name, x in [*((m.machine, m) for m in report.machines), ("All machines", t)]]
    losses: dict[str, float] = {}
    for x in report.losses:
        losses[x.reason] = losses.get(x.reason, 0) + x.seconds
    top = [(n, duration(s)) for n, s in sorted(losses.items(), key=lambda x: -x[1])[:TOP]]
    if not report.shifts:
        text = f"No production was recorded on {day}. Check that the dashboard PC and the collector were running."
        message.set_content(text)
        message.add_alternative(f"<p>{text}</p>", subtype="html")
        return message
    end = "The PDF and Excel files have the details."
    message.set_content("\n".join([
        f"Production on {day}", "", *(f"{r[0]}: OEE {r[1]}, {r[2]} good parts, target {r[3]}, {r[5]} rejected" for r in rows),
        "", "Largest losses:", *(f"- {n}: {s}" for n, s in top or [("None", "0 min")]), "", end]))
    cell = 'style="padding:6px 10px;border-bottom:1px solid #ddd;text-align:{}"'
    def line(tag, row):
        return "<tr>" + "".join(f"<{tag} {cell.format('right' if i else 'left')}>{escape(x)}</{tag}>"
                                for i, x in enumerate(row)) + "</tr>"
    message.add_alternative(
        f'<div style="font-family:Arial,sans-serif;font-size:14px;color:#191919"><h2>Production on {day}</h2>'
        f'<table style="border-collapse:collapse;font-size:14px">{line("th", heads)}{"".join(line("td", r) for r in rows)}</table>'
        f"<h3>Largest losses</h3><ul>{''.join(f'<li>{escape(n)}: {s}</li>' for n, s in top) or '<li>None</li>'}</ul>"
        f"<p>{end}</p></div>", subtype="html")
    name = f"OEE {report.first}"
    message.add_attachment(pdf, maintype="application", subtype="pdf", filename=f"{name}.pdf")
    message.add_attachment(excel, maintype="application", filename=f"{name}.xlsx",
                           subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    return message


def deliver(message: EmailMessage, recipients: list[str], server: Settings) -> list[str]:
    """Hand the message to the mail server. Returns the addresses it refused."""
    if not server.smtp_host or not server.smtp_from:
        raise AppError("No mail server is set up. Add OEE_SMTP_HOST and OEE_SMTP_FROM to backend/.env and restart the app.")
    if server.smtp_user and server.smtp_security == "none":
        raise AppError("The password would be sent unprotected. Set OEE_SMTP_SECURITY to starttls or ssl.")
    message["From"], message["To"] = server.smtp_from, ", ".join(recipients)
    secure = ssl.create_default_context()
    try:
        if server.smtp_security == "ssl":
            connection = smtplib.SMTP_SSL(server.smtp_host, server.smtp_port, timeout=TIMEOUT, context=secure)
        else:
            connection = smtplib.SMTP(server.smtp_host, server.smtp_port, timeout=TIMEOUT)
        with connection:
            if server.smtp_security == "starttls":
                connection.starttls(context=secure)
            if server.smtp_user:
                connection.login(server.smtp_user, server.smtp_password.get_secret_value())
            return list(connection.send_message(message, to_addrs=recipients))
    except smtplib.SMTPAuthenticationError:
        raise AppError("The mail server refused the user name or password.") from None
    except smtplib.SMTPRecipientsRefused:
        raise AppError("The mail server refused every email address.") from None
    except smtplib.SMTPSenderRefused:
        raise AppError(f"The mail server does not allow sending from {server.smtp_from}.") from None
    except ssl.SSLError:
        raise AppError("No secure connection to the mail server. Check OEE_SMTP_SECURITY, the port and its certificate.") from None
    except (smtplib.SMTPException, OSError) as err:
        log.warning("Email failed: %s", err)
        raise AppError("The mail server could not be used. Check its name, port and the network.") from None
