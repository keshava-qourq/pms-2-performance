"""The arq worker entrypoint: run with `arq app.worker.WorkerSettings`.

CSV bulk import (US-005) is the only registered job so far; deadline/
feedback-request reminders and notification fan-out, and GDPR export/erasure
processing are each a later sprint's ticket (one queued job at a time).

Whatever job a ticket adds here must be safe for arq to redeliver and run
twice: ``process_csv_import`` is, because ``app.services.run_csv_import_job``
matches rows by email and treats an already-completed job as a no-op.
"""

from app.database import SessionLocal
from app.queue import redis_settings
from app.services import run_csv_import_job


async def startup(ctx: dict) -> None:
    """Open per-worker resources (a DB session factory, an S3 client) here as jobs need them."""


async def shutdown(ctx: dict) -> None:
    """Close whatever `startup` opened."""


async def process_csv_import(ctx: dict, job_id: str) -> None:
    """Run a queued CSV import job (AC-012, AC-013, AC-014, NFR-006): parses
    the stored file, creates/updates the valid rows and records the
    processed/failed summary on the ``csv_import_jobs`` row."""
    db = SessionLocal()
    try:
        run_csv_import_job(db, job_id)
    finally:
        db.close()


class WorkerSettings:
    functions: list = [process_csv_import]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = redis_settings()
