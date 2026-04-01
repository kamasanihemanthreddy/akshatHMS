# storage/base.py
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Optional, Protocol
from starlette.datastructures import UploadFile


class Storage(ABC):

    @abstractmethod
    async def save_upload(
        self, *, upload: UploadFile, key_prefix: str, filename: str
    ) -> str:
        """Stream an UploadFile to storage and return a public URL / key."""

    @abstractmethod
    async def save_bytes(
        self, *, data: bytes, key: str, content_type: Optional[str] = None
    ) -> str:
        """Save raw bytes to storage and return a public URL / key."""

    @abstractmethod
    async def read(self, url_or_key: str) -> bytes:
        """
        Read a stored file back as raw bytes.
        Accepts either the public URL or the storage key — implementations
        should handle both by normalising to the key internally.
        """

    @abstractmethod
    async def delete(
        self, *, key: str | None = None, url: str | None = None
    ) -> None:
        """Delete an object by storage key or by its public URL."""

    @abstractmethod
    def public_url(self, key: str) -> str:
        """Turn a storage key into a public URL."""

    @abstractmethod
    def key_from_url(self, url: str) -> str:
        """Extract the storage key from a URL created by public_url()."""


class CanPresign(Protocol):
    def presign_put(
        self, *, key: str, content_type: str, expires_seconds: int = 900
    ) -> str:
        ...