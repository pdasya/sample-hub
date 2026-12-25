"""The file store behind an S3 interface."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from aiobotocore.config import AioConfig
from aiobotocore.session import get_session
from fastapi import Request

if TYPE_CHECKING:
    # The types are installed only for development.
    from types_aiobotocore_s3 import S3Client


class FileStore:
    def __init__(self, client: "S3Client", bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    async def ping(self) -> None:
        """Fails if the store does not answer, refuses the credentials or lacks the bucket."""
        await self._client.head_bucket(Bucket=self._bucket)


@asynccontextmanager
async def open_file_store(
    *, endpoint_url: str, region: str, bucket: str, access_key_id: str, secret_access_key: str
) -> AsyncIterator[FileStore]:
    """Does not connect yet, so the API also starts while the file store is down."""
    async with get_session().create_client(
        "s3",
        endpoint_url=endpoint_url,
        region_name=region,
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        # The bucket in the path: a local store has no DNS name for each bucket.
        config=AioConfig(s3={"addressing_style": "path"}),
    ) as client:
        yield FileStore(client, bucket)


def get_file_store(request: Request) -> FileStore:
    file_store: FileStore = request.app.state.file_store
    return file_store
