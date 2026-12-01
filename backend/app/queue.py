"""The background job queue: one Redis-backed arq queue, shared by the API
(which enqueues) and the worker (app/worker.py, which runs the jobs).

Every job a ticket adds here must be safe to run twice -- arq can redeliver a
job that crashed after doing its work but before acking it.
"""

from dataclasses import dataclass

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.config import REDIS_URL


def redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(REDIS_URL)


async def get_queue() -> ArqRedis:
    """A pool connected to the job queue. The caller owns it and should `await pool.close()`."""
    return await create_pool(redis_settings())


@dataclass(frozen=True)
class CsvImportJobMessage:
    """The message POST /admin/imports (US-005) enqueues for
    ``app.worker.process_csv_import``: it only names which job to process.

    The uploaded file itself never goes through the queue -- it is already
    stored (see app/storage.py) and recorded on the ``csv_import_jobs`` row
    by ``file_key`` before this message is sent, so the worker reads
    everything else (the file, the running counts, the row errors) back from
    that row rather than from the message.
    """

    job_id: str
