"""Sends live figures to the LED screens once a second.

The figures are worked out once and sent to every screen. Screens only receive:
anything they send is ignored.
"""

import asyncio
import hashlib
import logging
from contextlib import suppress
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import FRONTEND_DIST
from app.core.database import get_engine
from app.schemas.display import LiveMessage
from app.services.display_service import DisplayService
from app.services.oee_service import OeeService

log = logging.getLogger(__name__)
SEND_EVERY = 1.0
SEND_TIMEOUT = 3.0
MAX_CLIENTS = 100

router = APIRouter()


def build_id() -> str:
    page = FRONTEND_DIST / "index.html"
    return hashlib.sha256(page.read_bytes()).hexdigest()[:12] if page.is_file() else ""


def make_message() -> str:
    with Session(get_engine()) as session:
        live = OeeService(session).live(datetime.now(UTC))
        versions = {d.slug: d.version for d in DisplayService(session).with_layouts()}
    return LiveMessage(**dict(live), local_time=live.time.astimezone(), versions=versions, build=build_id()).model_dump_json()


class Broadcaster:
    def __init__(self):
        self.clients: set[WebSocket] = set()
        self._failing = False

    async def run(self) -> None:
        while True:
            if self.clients:
                try:
                    message = await asyncio.to_thread(make_message)
                    self._failing = False
                    await asyncio.gather(*(self._send(c, message) for c in list(self.clients)))
                except (SQLAlchemyError, OSError) as err:
                    # The screens notice the silence and say that data is out of date.
                    if not self._failing:
                        log.error("No live data: %s", getattr(err, "orig", err))
                    self._failing = True
                except Exception:
                    log.exception("Could not send live data")
            await asyncio.sleep(SEND_EVERY)

    async def _send(self, client: WebSocket, message: str) -> None:
        try:
            await asyncio.wait_for(client.send_text(message), SEND_TIMEOUT)
        except Exception:  # the screen was switched off or lost its connection
            self.clients.discard(client)
            with suppress(Exception):
                await asyncio.wait_for(client.close(), 1)


def same_site(client: WebSocket) -> bool:
    """Browsers let any website open a WebSocket, so check who is asking."""
    origin = client.headers.get("origin")
    return origin is None or urlsplit(origin).hostname == urlsplit(f"//{client.headers.get('host', '')}").hostname


@router.websocket("/ws/live")
async def live(client: WebSocket):
    broadcaster: Broadcaster = client.app.state.broadcaster
    if not same_site(client) or len(broadcaster.clients) >= MAX_CLIENTS:
        await client.close(1008)
        return
    await client.accept()
    broadcaster.clients.add(client)
    try:
        while True:
            await client.receive()
            if client.client_state.name == "DISCONNECTED":
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        broadcaster.clients.discard(client)
