"""File storage: one small module, two backends.

S3 when `S3_BUCKET` is configured (the real deployment); the local filesystem
under `MEDIA_ROOT` otherwise (tests, a laptop). Callers never branch on which
backend is active -- they call `save_bytes` / `presigned_url` and get a key
and a URL back either way.

Objects are never made public: the S3 backend always hands back a short-lived
presigned URL, never a public one.

This module never talks to AWS itself: app/integrations/s3.py is the only
seam that imports boto3.
"""

import uuid
from pathlib import Path

from app.config import MEDIA_ROOT, S3_BUCKET
from app.integrations import s3


def new_key(prefix: str, filename: str) -> str:
    """A collision-free storage key under ``prefix`` for an uploaded ``filename``."""
    suffix = Path(filename).suffix
    return f"{prefix.strip('/')}/{uuid.uuid4()}{suffix}"


def save_bytes(key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    """Store ``data`` under ``key`` in whichever backend is configured."""
    if S3_BUCKET:
        s3.put_object(S3_BUCKET, key, data, content_type)
        return key
    path = Path(MEDIA_ROOT) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return key


def read_bytes(key: str) -> bytes:
    """The bytes stored under ``key``."""
    if S3_BUCKET:
        return s3.get_object_bytes(S3_BUCKET, key)
    return (Path(MEDIA_ROOT) / key).read_bytes()


def presigned_url(key: str, expires_in: int = 3600) -> str:
    """A short-lived URL to read ``key`` back; never a public one."""
    if S3_BUCKET:
        return s3.presigned_get_url(S3_BUCKET, key, expires_in)
    # No S3 configured: the API itself serves files out of MEDIA_ROOT.
    return f"/media/{key}"
