import socketserver
import threading
from datetime import date, datetime, time, timedelta
from email import message_from_bytes, policy

import pytest
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Plc, Shift, ShiftSchedule, ShiftSummary
from app.schemas.mail import MailIn
from app.services.auth_service import AuthService
from app.services.mail_service import MailService
from app.services.shift_calendar import local

pytestmark = pytest.mark.database
MONDAY = date(2026, 3, 2)
TUESDAY = MONDAY + timedelta(days=1)


class Mailbox(socketserver.ThreadingTCPServer):
    """A mail server that keeps what it gets."""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.messages, self.refuse = [], set()


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        def say(text):
            self.wfile.write(text.encode() + b"\r\n")
        say("220 test")
        while line := self.rfile.readline().decode().strip():
            word = line.split()[0].upper()
            if word == "DATA":
                say("354 go on")
                data = b""
                while (part := self.rfile.readline()) != b".\r\n":
                    data += part.removeprefix(b".") if part.startswith(b"..") else part
                self.server.messages.append(message_from_bytes(data, policy=policy.default))
            elif word == "RCPT" and any(x in line for x in self.server.refuse):
                say("550 unknown")
                continue
            say("221 bye" if word == "QUIT" else "250 ok")
            if word == "QUIT":
                return


@pytest.fixture
def mailbox(session, monkeypatch):
    box = Mailbox()
    threading.Thread(target=box.serve_forever, args=(0.05,), daemon=True).start()
    for name, value in {"HOST": "127.0.0.1", "PORT": str(box.server_address[1]), "SECURITY": "none",
                        "FROM": "oee@plant.test"}.items():
        monkeypatch.setenv(f"OEE_SMTP_{name}", value)
    get_settings.cache_clear()
    yield box
    box.shutdown()
    box.server_close()
    monkeypatch.undo()
    get_settings.cache_clear()


@pytest.fixture
def plant(session):
    plan = ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[
        Shift(name="Night", start_time=time(22), end_time=time(6), working_days=63)])  # not on Sunday
    plc = Plc(name="Line <1>", ip_address="10.0.0.1")
    session.add_all([plan, plc])
    session.flush()
    session.add(ShiftSummary(plc_id=plc.id, shift_id=plan.shifts[0].id, shift_date=MONDAY, planned_sec=28800,
                             run_sec=20000, breakdown_sec=8800, shutdown_sec=0, no_data_sec=0, ideal_sec=18000,
                             total=4500, rejected=45))
    session.commit()


def at(day, hour, minute=0):
    return local(day, time(hour, minute))


def test_sent_once_a_day_after_the_last_shift(mailbox, plant, session):
    service = MailService(session)
    assert not service.send_if_due(at(TUESDAY, 9))  # off until switched on
    service.save(MailIn(enabled=True, send_at=time(6), recipients=["a@plant.test", "b@plant.test"]), at(MONDAY, 20))
    assert not service.send_if_due(at(TUESDAY, 5, 59))
    assert not service.send_if_due(at(TUESDAY, 6, 5))  # the night shift is not saved yet
    assert service.send_if_due(at(TUESDAY, 6, 11)) and not service.send_if_due(at(TUESDAY, 6, 12))
    mail, = mailbox.messages
    assert mail["To"] == "a@plant.test, b@plant.test" and "02-03-2026: OEE 61.9%" in mail["Subject"]
    html = mail.get_body(("html",)).get_content()
    assert "Line &lt;1&gt;" in html and "4,455" in html
    files = {f.get_filename(): f.get_content() for f in mail.iter_attachments()}
    assert files["OEE 2026-03-02.pdf"].startswith(b"%PDF") and files["OEE 2026-03-02.xlsx"].startswith(b"PK")
    assert service.settings().last_sent == at(TUESDAY, 6, 11)
    # The next day nothing was recorded, which is worth an email. After a day off there is none.
    assert service.send_if_due(at(TUESDAY + timedelta(days=1), 8))
    assert "no data" in mailbox.messages[1]["Subject"]
    assert not service.send_if_due(at(date(2026, 3, 9), 8)) and len(mailbox.messages) == 2


def test_failures_are_tried_again(mailbox, plant, session, monkeypatch):
    service = MailService(session)
    service.save(MailIn(enabled=True, send_at=time(7), recipients=["a@plant.test"]), at(MONDAY, 20))
    mailbox.refuse = {"a@"}
    with pytest.raises(AppError, match="refused every"):
        service.send_if_due(at(TUESDAY, 7))
    assert "refused" in service.settings().error
    mailbox.refuse = set()
    assert not service.send_if_due(at(TUESDAY, 7, 5)) and service.send_if_due(at(TUESDAY, 7, 11))
    assert service.settings().error is None
    service.save(MailIn(recipients=["a@plant.test", "gone@plant.test"]), at(TUESDAY, 8))
    mailbox.refuse = {"gone@"}
    service.send(MONDAY, at(TUESDAY, 9))  # the others still get it
    assert len(mailbox.messages) == 2 and "gone@plant.test" in service.settings().error
    monkeypatch.setenv("OEE_SMTP_USER", "someone")
    get_settings.cache_clear()
    with pytest.raises(AppError, match="unprotected"):
        service.send(MONDAY, at(TUESDAY, 9))
    monkeypatch.setenv("OEE_SMTP_HOST", "")
    get_settings.cache_clear()
    with pytest.raises(AppError, match="No mail server"):
        service.send(MONDAY, at(TUESDAY, 9))


def test_switching_on_late_waits_until_tomorrow(mailbox, plant, session):
    service = MailService(session)
    service.save(MailIn(enabled=True, send_at=time(7), recipients=["a@plant.test"]), at(TUESDAY, 15))
    assert not service.send_if_due(at(TUESDAY, 15, 1)) and mailbox.messages == []


@pytest.mark.parametrize("address", ["nobody", "a@b", "a@plant.test\nBcc: x@y.test", "a b@plant.test", "a@plant.test, b@plant.test"])
def test_bad_addresses(address):
    with pytest.raises(ValidationError):
        MailIn(recipients=[address])


def test_settings_page(mailbox, client, session):
    auth = AuthService(session)
    auth.create_admin("admin", "a password")
    assert client.get("/api/settings/mail").status_code == 401
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    first = client.get("/api/settings/mail").json()
    assert (first["enabled"], first["recipients"], first["server"]) == (False, [], "127.0.0.1")
    assert client.put("/api/settings/mail", json={"enabled": True}).status_code == 422
    assert client.post("/api/settings/mail/send").status_code == 400
    body = {"enabled": False, "send_at": "07:30", "recipients": ["a@plant.test"]}
    assert client.put("/api/settings/mail", json=body).status_code == 204
    assert client.post("/api/settings/mail/send").status_code == 204 and len(mailbox.messages) == 1
