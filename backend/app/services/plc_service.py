from ipaddress import ip_address

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models import Plc
from app.plc.client import Endpoint
from app.plc.protocols import connect
from app.plc.scanner import parse_network, scan
from app.repositories.plc_repository import PlcRepository
from app.schemas.plc import ConnectionResult, PlcIn, PlcOut, ScanResult

from .display_service import DisplayService


def endpoint(plc: Plc | PlcIn) -> Endpoint:
    return Endpoint(str(plc.ip_address), plc.port, plc.rack, plc.slot, plc.protocol, plc.unit_id)


class PlcService:
    def __init__(self, session: Session):
        self.session = session
        self.plcs = PlcRepository(session)

    def list(self) -> list[PlcOut]:
        mapped = self.plcs.mapped_ids()
        return [PlcOut.model_validate(p).model_copy(update={"mapped": p.id in mapped})
                for p in self.plcs.all()]

    def get(self, plc_id: int) -> Plc:
        plc = self.plcs.get(plc_id)
        if plc is None:
            raise NotFound("This PLC no longer exists.")
        return plc

    def create(self, data: PlcIn) -> Plc:
        plc = Plc()
        self._fill(plc, data)
        self.plcs.add(plc)
        self._commit()
        DisplayService(self.session).give_screen_to(plc.id)
        return plc

    def update(self, plc_id: int, data: PlcIn) -> Plc:
        plc = self.get(plc_id)
        if data.protocol != plc.protocol and plc_id in self.plcs.mapped_ids():
            raise Conflict("The saved addresses belong to the other type of connection. Clear them and press "
                           "Save addresses first.")
        self._fill(plc, data)
        self._commit()
        return plc

    def delete(self, plc_id: int) -> None:
        self.plcs.delete(self.get(plc_id))
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise Conflict("This PLC has recorded production, so it cannot be deleted. "
                           "Switch it off instead.") from None

    def scan(self, network: str, port: int, protocol: str = "s7") -> list[ScanResult]:
        try:
            parsed = parse_network(network)
        except ValueError as err:
            raise AppError(str(err)) from None
        names = {(str(p.ip_address), p.port): p.name for p in self.plcs.all()}
        self.session.rollback()  # do not hold a database connection while scanning
        found = scan(parsed, port, protocol)
        return [ScanResult(ip=f.ip, is_plc=f.is_plc, model=f.model, added_as=names.get((f.ip, port)))
                for f in sorted(found, key=lambda f: ip_address(f.ip))]

    @staticmethod
    def test(data: PlcIn) -> ConnectionResult:
        with connect(endpoint(data)) as reader:
            return ConnectionResult(model=reader.model())

    @staticmethod
    def _fill(plc: Plc, data: PlcIn) -> None:
        for name, value in data.model_dump().items():
            setattr(plc, name, str(value) if name == "ip_address" else value)

    def _commit(self) -> None:
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise Conflict("Another PLC already has this name, or this IP address and unit ID.") from None
