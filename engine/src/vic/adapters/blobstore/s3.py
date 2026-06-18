"""S3-compatible blob store (MinIO locally, AWS S3 in prod — identical code)."""

from __future__ import annotations

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from .base import BlobStore


class S3BlobStore(BlobStore):
    def __init__(
        self,
        *,
        endpoint: str,
        region: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        public_endpoint: str | None = None,
    ) -> None:
        self._bucket = bucket
        cfg = Config(signature_version="s3v4", s3={"addressing_style": "path"})
        common = {
            "region_name": region,
            "aws_access_key_id": access_key,
            "aws_secret_access_key": secret_key,
            "config": cfg,
        }
        self._client = boto3.client("s3", endpoint_url=endpoint, **common)
        # Presigned URLs are handed to the browser, which can't resolve the internal docker host.
        # The SigV4 signature covers the host, so we must sign against the externally reachable
        # endpoint. Presigning is offline, so this client never has to actually connect there.
        self._presign_client = (
            self._client
            if not public_endpoint or public_endpoint == endpoint
            else boto3.client("s3", endpoint_url=public_endpoint, **common)
        )

    def ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)
        return key

    def get(self, key: str) -> bytes:
        resp = self._client.get_object(Bucket=self._bucket, Key=key)
        return resp["Body"].read()

    def exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except ClientError:
            return False

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def presign_get(self, key: str, expires_s: int = 3600) -> str:
        # Force a download with a sensible filename (the key's basename) — otherwise a proxied
        # download saves as the route's last path segment ("download") with no extension.
        filename = key.rsplit("/", 1)[-1]
        return self._presign_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
            },
            ExpiresIn=expires_s,
        )
