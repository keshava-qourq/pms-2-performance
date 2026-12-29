"""The seam onto Amazon S3. app/storage.py calls these functions instead of
importing boto3 itself; this is the only module in the app that does.
"""

from app.config import AWS_REGION


def _client():
    import boto3  # imported lazily so callers that never touch S3 need no AWS SDK call

    return boto3.client("s3", region_name=AWS_REGION)


def put_object(bucket: str, key: str, data: bytes, content_type: str) -> None:
    """Store ``data`` under ``key`` in ``bucket``."""
    _client().put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)


def get_object_bytes(bucket: str, key: str) -> bytes:
    """The bytes stored under ``key`` in ``bucket``."""
    return _client().get_object(Bucket=bucket, Key=key)["Body"].read()


def presigned_get_url(bucket: str, key: str, expires_in: int) -> str:
    """A short-lived URL to read ``key`` back from ``bucket``; never a public one."""
    return _client().generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )
