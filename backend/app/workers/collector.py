"""Reads every PLC once a second and records what happened.

Runs as its own process, so the website can restart without losing data. Each PLC
has its own thread, so one that is offline does not hold up the others.
"""

import hashlib
import logging
import math
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import Connection, Engine, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import PlcError
from app.models import PlcStatus
from app.plc.client import Endpoint
from app.plc.fields import count_only
from app.plc.protocols import address_for, connect, parse_for
from app.plc.reading import Tag, read_values, to_reading
from app.repositories.plc_repository import PlcRepository
from app.repositories.display_repository import DisplayRepository
from app.services.oee_service import OeeService
from app.services.plc_service import endpoint
from app.services.recorder import Recorder, RecordingRules

log = logging.getLogger(__name__)
READ_EVERY = 1.0
RETRY_AFTER = 3.0
RELOAD_EVERY = 5.0
CLOSE_SHIFTS_EVERY = 60.0
HEARTBEAT_TIMEOUT = 10.0
LOCK_ID = 0x0EE  # any fixed number: only one collector may hold it


@dataclass(frozen=True)
class PlcJob:
    """Everything a worker needs. A change to any part restarts that worker."""
    plc_id: int
    name: str
    endpoint: Endpoint
    tags: tuple[tuple[str, Tag], ...]
    rules: RecordingRules


def load_jobs(session: Session) -> dict[int, PlcJob]:
    repository, jobs = PlcRepository(session), {}
    for plc in repository.all():
        mappings = repository.mappings(plc.id)
        if not plc.enabled or not mappings:
            continue
        target = endpoint(plc)
        tags = tuple((m.field, Tag(address_for(plc, m.db_number, m.byte_offset, m.data_type, m.bit_offset), m.scale))
                     for m in mappings)
        key = hashlib.sha256(repr((target, sorted(tags, key=lambda t: t[0]))).encode()).hexdigest()
        jobs[plc.id] = PlcJob(plc.id, plc.name, target, tags, RecordingRules(
            key, plc.ideal_cycle_sec, plc.breakdown_reason_source == "plc",
            plc.reject_reason_source == "plc", plc.stop_after_sec))
    return jobs


def load_extras(session: Session) -> dict[int, dict[str, Tag]]:
    """Extra addresses shown on the screens, for each PLC."""
    extras: dict[int, dict[str, Tag]] = {}
    plcs = {plc.id: plc for plc in PlcRepository(session).all()}
    for screen_plc, layout in DisplayRepository(session).layouts_in_use():
        for component in layout.get("components", []):
            props = component["props"]
            plc_id = props.get("machine") or screen_plc
            if component["type"] != "tag" or not props.get("address") or plc_id not in plcs:
                continue
            try:
                address = parse_for(plcs[plc_id], props["address"], props["data_type"])
            except ValueError:
                continue  # a design copied from a machine with the other type of connection
            extras.setdefault(plc_id, {})[f"{address}|{address.data_type}"] = Tag(address)
    return extras


class HeartbeatCheck:
    """A stopped PLC still returns its last values, but its heartbeat stands still."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.value: int | None = None
        self.changed = clock()

    def check(self, value: int | None) -> None:
        if value is None:
            return
        if value != self.value:
            self.value, self.changed = value, self.clock()
        elif self.clock() - self.changed > HEARTBEAT_TIMEOUT:
            raise PlcError("The PLC heartbeat has stopped. Check that the CPU is in RUN.")


class PlcWorker(threading.Thread):
    def __init__(self, engine: Engine, job: PlcJob):
        super().__init__(name=f"plc-{job.plc_id}", daemon=True)
        self.engine, self.job = engine, job
        self.stopping = threading.Event()
        self.heartbeat = HeartbeatCheck()
        self._last_error: str | None = None
        self.extras: dict[str, Tag] = {}  # replaced while running, so editing a screen never stops recording

    def run(self) -> None:
        while not self.stopping.is_set():
            try:
                with connect(self.job.endpoint) as reader:
                    self._read_until_stopped(reader)
            except PlcError as err:
                self._report(str(err))
                self._save(lambda recorder, now: recorder.missed(now, str(err)))
                self.stopping.wait(RETRY_AFTER)
            except Exception:
                log.exception("%s: unexpected error", self.job.name)
                self.stopping.wait(RETRY_AFTER)

    def _read_until_stopped(self, reader) -> None:
        tags = dict(self.job.tags)
        no_status = count_only(tags)
        while not self.stopping.is_set():
            started = time.monotonic()
            reading = to_reading(read_values(reader, tags), no_status)
            self.heartbeat.check(reading.heartbeat)
            self._report(None)
            self._save(lambda recorder, now: recorder.record(reading, now))
            self._read_extras(reader)
            self.stopping.wait(max(0.0, READ_EVERY - (time.monotonic() - started)))

    def _read_extras(self, reader) -> None:
        """Read after the OEE values are saved, so a wrong address here cannot affect them."""
        extras = self.extras
        if not extras:
            return
        found = read_values(reader, extras)
        values = {name: None if isinstance(v := found.get(name), float) and not math.isfinite(v) else v
                  for name in extras}
        try:
            with Session(self.engine) as session:
                session.execute(update(PlcStatus).where(PlcStatus.plc_id == self.job.plc_id)
                                .values(extras=values))
                session.commit()
        except SQLAlchemyError as err:
            log.error("%s: could not save screen values: %s", self.job.name, getattr(err, "orig", err))

    def _save(self, work) -> None:
        try:
            with Session(self.engine) as session:
                work(Recorder(session, self.job.plc_id, self.job.rules), datetime.now(UTC))
        except SQLAlchemyError as err:
            # Nothing was saved, so the next reading includes these parts.
            log.error("%s: could not save: %s", self.job.name, getattr(err, "orig", err))

    def _report(self, error: str | None) -> None:
        if error != self._last_error or (error is None and not hasattr(self, "_reported")):
            log.info("%s: %s", self.job.name, error or "reading")
        self._reported = True
        self._last_error = error


class Collector:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.stopping = threading.Event()
        self.workers: dict[int, PlcWorker] = {}

    def lock(self) -> Connection | None:
        """Make sure no other collector is running, which would count parts twice."""
        connection = self.engine.connect().execution_options(isolation_level="AUTOCOMMIT")
        if connection.scalar(text("SELECT pg_try_advisory_lock(:id)"), {"id": LOCK_ID}):
            return connection
        connection.close()
        return None

    def run(self) -> bool:
        """Runs until stopped. Returns False if another collector is already running."""
        first = True
        while not self.stopping.is_set():
            lock = None
            try:
                lock = self.lock()
                if lock is None and first:
                    return False
                first = False
                if lock is not None:
                    self._supervise(lock)
            except SQLAlchemyError as err:
                first = False
                log.error("Database problem, trying again: %s", getattr(err, "orig", err))
            finally:
                self._stop_workers()
                if lock is not None:
                    lock.invalidate()  # closes the connection, which releases the lock
                    lock.close()
            self.stopping.wait(RETRY_AFTER)
        return True

    def _supervise(self, lock: Connection) -> None:
        next_close = 0.0
        while not self.stopping.is_set():
            lock.execute(text("SELECT 1"))  # fails if the lock was lost
            with Session(self.engine) as session:
                self._update_workers(load_jobs(session))
                extras = load_extras(session)
                for plc_id, worker in self.workers.items():
                    worker.extras = extras.get(plc_id, {})
                if time.monotonic() >= next_close:
                    if added := OeeService(session).close_finished_shifts(datetime.now(UTC)):
                        log.info("Saved %s finished shift totals", added)
                    next_close = time.monotonic() + CLOSE_SHIFTS_EVERY
            self.stopping.wait(RELOAD_EVERY)

    def _update_workers(self, jobs: dict[int, PlcJob]) -> None:
        for plc_id, worker in list(self.workers.items()):
            if jobs.get(plc_id) != worker.job:
                self._stop_workers([plc_id])
        for plc_id, job in jobs.items():
            if plc_id not in self.workers:
                self.workers[plc_id] = PlcWorker(self.engine, job)
                self.workers[plc_id].start()

    def _stop_workers(self, plc_ids=None) -> None:
        stopped = [self.workers.pop(i) for i in list(self.workers if plc_ids is None else plc_ids)]
        for worker in stopped:
            worker.stopping.set()
        for worker in stopped:
            worker.join(15)
