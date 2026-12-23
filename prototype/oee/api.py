"""HTTP API for the React app, which it also serves once built."""

import mimetypes
from datetime import date as Date
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import data, report

DIST = Path(__file__).resolve().parent.parent / "web" / "dist"
# Some Windows PCs register .js as text/plain, which browsers refuse to run.
mimetypes.add_type("text/javascript", ".js")


class NewRecord(BaseModel):
    date: Date
    shift: str
    machine: str
    planned_min: float = Field(gt=0, le=1440)
    total_count: int = Field(ge=0)
    good_count: int = Field(ge=0)
    stops: dict[str, Annotated[float, Field(ge=0, le=1440)]] = {}


class NewMachine(BaseModel):
    name: str = Field(max_length=80)
    ideal_cycle_sec: float = Field(gt=0)


def create_app(engine) -> FastAPI:
    app = FastAPI(title="OEE dashboard")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    def filters(days: Annotated[int | None, Query(ge=1, le=3660)] = None,
                start: Date | None = None, end: Date | None = None,
                machine: Annotated[list[str] | None, Query()] = None,
                shift: Annotated[list[str] | None, Query()] = None):
        return dict(days=days, start=start, end=end, machines=machine, shifts=shift)

    Filters = Annotated[dict, Depends(filters)]

    @app.get("/api/options")
    def options():
        records = data.load_production(engine)
        has = not records.empty
        return {
            "machines": data.load_machines(engine)["name"].tolist(),
            "shifts": data.SHIFTS, "reasons": data.REASONS,
            "first": records["date"].min().date() if has else None,
            "last": records["date"].max().date() if has else None,
            "sample_count": int((records["source"] == "sample").sum()),
        }

    @app.get("/api/dashboard")
    def dashboard(f: Filters):
        try:
            return report.build(data.load_production(engine), data.load_downtime(engine), **f)
        except ValueError as err:
            raise HTTPException(400, str(err)) from None

    @app.get("/api/records.csv")
    def records_csv(f: Filters):
        try:
            body = report.to_csv(data.load_production(engine), **f)
        except ValueError as err:
            raise HTTPException(400, str(err)) from None
        return Response(body, media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="oee_records.csv"'})

    @app.post("/api/records", status_code=201)
    def add_record(r: NewRecord):
        if r.date > Date.today():
            raise HTTPException(400, "The date is in the future.")
        if r.shift not in data.SHIFTS or not set(r.stops) <= set(data.REASONS):
            raise HTTPException(400, "Unknown shift or downtime reason.")
        if r.machine not in set(data.load_machines(engine)["name"]):
            raise HTTPException(400, "Unknown machine.")
        try:
            data.add_record(engine, **r.model_dump())
        except ValueError as err:
            raise HTTPException(400, str(err)) from None
        return {"ok": True}

    @app.post("/api/machines", status_code=201)
    def add_machine(m: NewMachine):
        try:
            data.add_machine(engine, m.name, m.ideal_cycle_sec)
        except ValueError as err:
            raise HTTPException(400, str(err)) from None
        return {"ok": True}

    @app.delete("/api/sample")
    def clear_sample():
        data.clear_sample(engine)
        return {"ok": True}

    if DIST.is_dir():
        app.mount("/", StaticFiles(directory=DIST, html=True))
    return app
