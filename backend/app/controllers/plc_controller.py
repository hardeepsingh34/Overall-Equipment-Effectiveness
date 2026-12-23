from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.plc.scanner import local_networks
from app.schemas.plc import (AddressIn, AddressValue, BlockFound, BlockView, ConnectionResult, DbNumber, ImportRequest,
                             ImportResult, MappingOut, MappingRow, PlcIn, PlcOut, RowValue,
                             ScanRequest, ScanResult, SearchRequest)
from app.services.mapping_service import MappingService
from app.services.plc_service import PlcService

from .dependencies import SessionDep, require_admin

router = APIRouter(prefix="/api/plcs", tags=["plcs"], dependencies=[Depends(require_admin)])


@router.get("", response_model=list[PlcOut])
def list_plcs(session: SessionDep):
    return PlcService(session).list()


@router.post("", response_model=PlcOut, status_code=201)
def create_plc(body: PlcIn, session: SessionDep):
    return PlcService(session).create(body)


@router.get("/networks", response_model=list[str])
def networks():
    return local_networks()


@router.post("/scan", response_model=list[ScanResult])
def scan(body: ScanRequest, session: SessionDep):
    return PlcService(session).scan(body.network, body.port, body.protocol)


@router.post("/test", response_model=ConnectionResult)
def test_connection(body: PlcIn):
    return PlcService.test(body)


@router.get("/{plc_id}", response_model=PlcOut)
def get_plc(plc_id: int, session: SessionDep):
    return PlcService(session).get(plc_id)


@router.put("/{plc_id}", response_model=PlcOut)
def update_plc(plc_id: int, body: PlcIn, session: SessionDep):
    return PlcService(session).update(plc_id, body)


@router.delete("/{plc_id}", status_code=204)
def delete_plc(plc_id: int, session: SessionDep):
    PlcService(session).delete(plc_id)


@router.get("/{plc_id}/mapping", response_model=MappingOut)
def get_mapping(plc_id: int, session: SessionDep):
    return MappingService(session).get(plc_id)


@router.put("/{plc_id}/mapping", status_code=204)
def save_mapping(plc_id: int, body: list[MappingRow], session: SessionDep):
    MappingService(session).save(plc_id, body)


@router.post("/{plc_id}/mapping/read", response_model=list[RowValue])
def read_values(plc_id: int, body: list[MappingRow], session: SessionDep):
    return MappingService(session).read(plc_id, body)


@router.post("/{plc_id}/read-address", response_model=AddressValue)
def read_address(plc_id: int, body: AddressIn, session: SessionDep):
    return MappingService(session).read_address(plc_id, body.address, body.data_type)


@router.post("/{plc_id}/mapping/import", response_model=ImportResult)
def import_source(plc_id: int, body: ImportRequest, session: SessionDep):
    return MappingService(session).import_source(plc_id, body.db_number, body.source)


@router.post("/{plc_id}/blocks/search", response_model=list[BlockFound])
def search_blocks(plc_id: int, body: SearchRequest, session: SessionDep):
    return MappingService(session).search(plc_id, body.first, body.last)


@router.get("/{plc_id}/blocks/{db_number}", response_model=BlockView)
def view_block(plc_id: int, db_number: DbNumber, session: SessionDep,
               start: Annotated[int, Query(ge=0, le=65535)] = 0):
    return MappingService(session).view_block(plc_id, db_number, start)
