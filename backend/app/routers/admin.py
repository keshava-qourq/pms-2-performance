"""HR-Admin-only endpoints (AC-004, AC-006).

The employee directory itself lives in backend/app/routers/employees.py
alongside the other employee-scoped handlers; this router is kept as the
mount point for /admin/* endpoints that are not employee-directory routes,
including the bulk CSV import job endpoints below (US-005).
"""

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_hr_admin
from app.errors import IMPORT_FILE_INVALID, IMPORT_JOB_NOT_FOUND
from app.models import CsvImportJob, Employee
from app.queue import CsvImportJobMessage, get_queue
from app.schemas import CsvImportJobOut
from app.services import create_csv_import_job

router = APIRouter(prefix="/admin", tags=["admin"])

_CREATE_IMPORT_RESPONSES = {**IMPORT_FILE_INVALID.openapi_response()}
_GET_IMPORT_RESPONSES = {**IMPORT_JOB_NOT_FOUND.openapi_response()}


@router.post(
    "/imports",
    response_model=CsvImportJobOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=_CREATE_IMPORT_RESPONSES,
)
async def create_import(
    file: UploadFile = File(...),  # noqa: B008
    current: Employee = Depends(require_hr_admin),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> CsvImportJobOut:
    """AC-012, AC-014, NFR-006: an HR Admin uploads a CSV of employees to
    create/update; it is stored and queued for background processing (the
    worker task is ``app.worker.process_csv_import``) rather than imported
    inline, so this request itself returns immediately with the new job."""
    content = await file.read()
    if not content or not (file.filename or "").lower().endswith(".csv"):
        raise IMPORT_FILE_INVALID.raise_as_http()

    job = create_csv_import_job(db, uploaded_by=current.id, content=content, filename=file.filename)

    message = CsvImportJobMessage(job_id=job.id)
    queue = await get_queue()
    try:
        await queue.enqueue_job("process_csv_import", message.job_id)
    finally:
        await queue.close()

    return CsvImportJobOut.model_validate(job)


@router.get(
    "/imports/{job_id}",
    response_model=CsvImportJobOut,
    responses=_GET_IMPORT_RESPONSES,
)
async def get_import_job(
    job_id: str,
    current: Employee = Depends(require_hr_admin),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> CsvImportJobOut:
    """AC-012, AC-013: the processed/failed row summary for a queued import,
    polled by job id."""
    job = db.get(CsvImportJob, job_id)
    if job is None:
        raise IMPORT_JOB_NOT_FOUND.raise_as_http()
    return CsvImportJobOut.model_validate(job)
