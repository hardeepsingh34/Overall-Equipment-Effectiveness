from datetime import date

from fastapi import APIRouter, Depends, Response

from app.schemas.report import Report
from app.services.excel_export import to_excel
from app.services.pdf_export import to_pdf
from app.services.report_service import ReportService

from .dependencies import SessionDep, require_admin

router = APIRouter(prefix="/api/reports", tags=["reports"], dependencies=[Depends(require_admin)])
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("", response_model=Report)
def report(first: date, last: date, session: SessionDep, machine: int | None = None):
    return ReportService(session).report(first, last, machine)


@router.get("/excel")
def excel(first: date, last: date, session: SessionDep, machine: int | None = None):
    service = ReportService(session)
    content = to_excel(service.report(first, last, machine), service.stops(first, last, machine))
    return Response(content, media_type=EXCEL, headers={
        "Content-Disposition": f'attachment; filename="OEE {first} to {last}.xlsx"'})


@router.get("/pdf")
def pdf(first: date, last: date, session: SessionDep, machine: int | None = None):
    result = ReportService(session).report(first, last, machine)
    name = result.machines[0].machine if machine is not None and result.machines else None
    return Response(to_pdf(result, name), media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="OEE {first} to {last}.pdf"'})
