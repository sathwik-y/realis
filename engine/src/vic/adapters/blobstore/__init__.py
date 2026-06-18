from ...config import Settings, get_settings
from .base import BlobStore
from .s3 import S3BlobStore


def get_blobstore(settings: Settings | None = None) -> BlobStore:
    s = settings or get_settings()
    return S3BlobStore(
        endpoint=s.s3_endpoint,
        region=s.s3_region,
        access_key=s.s3_access_key,
        secret_key=s.s3_secret_key,
        bucket=s.s3_bucket,
        public_endpoint=s.s3_public_endpoint,
    )


__all__ = ["BlobStore", "S3BlobStore", "get_blobstore"]
