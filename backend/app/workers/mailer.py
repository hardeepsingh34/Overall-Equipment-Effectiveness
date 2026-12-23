"""Checks every half minute whether the daily email is due. Runs inside the website."""

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.core.errors import AppError
from app.services.mail_service import MailService

log = logging.getLogger(__name__)
CHECK_EVERY = 30.0


def check() -> None:
    with Session(get_engine()) as session:
        if MailService(session).send_if_due(datetime.now(UTC)):
            log.info("The daily email was sent.")


async def run() -> None:
    while True:
        await asyncio.sleep(CHECK_EVERY)
        try:
            await asyncio.to_thread(check)
        except AppError as err:
            log.error("The daily email was not sent: %s", err)
        except SQLAlchemyError as err:
            log.error("The daily email could not be checked: %s", getattr(err, "orig", err))
        except Exception:
            log.exception("The daily email failed")
