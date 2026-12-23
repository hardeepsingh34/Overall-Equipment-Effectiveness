"""Builds the web application: API routes, error handling and the React pages."""

import asyncio
import logging
import mimetypes
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from app.controllers import (auth_controller, display_controller, image_controller, oee_controller,
                             operator_controller, planning_controller, plc_controller,
                             report_controller, settings_controller, system_controller, user_controller)
from app.core.config import FRONTEND_DIST
from app.core.errors import AppError
from app.websocket import live
from app.workers import mailer

log = logging.getLogger(__name__)
# Some Windows PCs register .js as text/plain, which browsers refuse to run.
mimetypes.add_type("text/javascript", ".js")


class ReactPages(StaticFiles):
    """Serves the built React app, and its index page for routes like /admin."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as err:
            is_page = "." not in path.replace("\\", "/").rsplit("/", 1)[-1]
            if err.status_code != 404 or not is_page or scope["path"].startswith(("/api", "/ws")):
                raise
            return await super().get_response("index.html", scope)


def app_error(_: Request, err: AppError):
    return JSONResponse({"detail": str(err)}, err.status_code)


def database_error(_: Request, err: OperationalError):
    log.error("Database unavailable: %s", err.orig)
    return JSONResponse({"detail": "The database is not available."}, 503)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.broadcaster = live.Broadcaster()
    tasks = [asyncio.create_task(work) for work in (app.state.broadcaster.run(), mailer.run())]
    yield
    for task in tasks:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    app = FastAPI(title="OEE dashboard", lifespan=lifespan, docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json")
    app.add_exception_handler(AppError, app_error)
    app.add_exception_handler(OperationalError, database_error)
    for controller in (auth_controller, display_controller, image_controller, oee_controller, operator_controller,
                       planning_controller, plc_controller, report_controller, settings_controller, system_controller,
                       user_controller, live):
        app.include_router(controller.router)
    if FRONTEND_DIST.is_dir():
        app.mount("/", ReactPages(directory=FRONTEND_DIST, html=True))
    return app
