# storage/local.py
import uuid
from pathlib import Path
from typing import Optional

import aiofiles
from fastapi import HTTPException
from starlette.datastructures import UploadFile

from .base import Storage
from config.config import settings

# ── Constants ──────────────────────────────────────────────────────────────────
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB

# Single-slash prefix — "//..." is a protocol-relative URL and the browser
# would treat it as an external host, corrupting every download.
LAB_PUBLIC_BASE_URL = "/lab-files"


class LocalStorage(Storage):
    def __init__(
        self,
        root:        str | Path = settings.LAB_FILES_DIR,
        public_base: str        = LAB_PUBLIC_BASE_URL,
    ):
        self.root        = Path(root)
        self.public_base = public_base.rstrip("/")
        # Create storage root on startup so first upload never fails
        self.root.mkdir(parents=True, exist_ok=True)

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _new_name(self, filename: str) -> str:
        """Generate a UUID-based filename that keeps the original extension."""
        ext = Path(filename or "").suffix or ".bin"
        return f"{uuid.uuid4().hex}{ext}"

    def _safe_join(self, *parts: str) -> Path:
        """Resolve a path under self.root; raise on path-traversal attempts."""
        candidate = self.root.joinpath(*parts).resolve()
        root_res  = self.root.resolve()
        if not str(candidate).startswith(str(root_res)):
            raise ValueError("Path traversal detected")
        return candidate

    def _abs_path(self, url_or_key: str) -> Path:
        """
        Convert a public URL (/lab-files/lab-reports/pid/file.pdf)
        OR a bare storage key (lab-reports/pid/file.pdf)
        to an absolute filesystem path under self.root.
        """
        key = self.key_from_url(url_or_key).lstrip("/")
        return self._safe_join(*key.split("/"))

    # ── Storage interface ──────────────────────────────────────────────────────

    async def save_upload(
        self, *, upload: UploadFile, key_prefix: str, filename: str
    ) -> str:
        """
        Stream an UploadFile to disk and return its public URL.

        IMPORTANT: always seek(0) before reading — the route may have already
        called file.read() once for validation, which advances the pointer to
        EOF.  Without this seek the file written to disk is 0 bytes.
        """
        # Seek to start — silently ignore if the underlying transport
        # doesn't support seeking (e.g. true streaming multipart).
        try:
            await upload.seek(0)
        except Exception:
            pass

        name     = self._new_name(filename)
        dest_dir = self._safe_join(*key_prefix.strip("/").split("/"))
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest     = dest_dir / name
        total    = 0
        try:
            async with aiofiles.open(dest, "wb") as f:
                while chunk := await upload.read(1024 * 1024):  # 1 MB chunks
                    total += len(chunk)
                    if total > MAX_UPLOAD_BYTES:
                        dest.unlink(missing_ok=True)
                        raise HTTPException(
                            status_code=413,
                            detail=(
                                f"File too large — maximum "
                                f"{MAX_UPLOAD_BYTES // (1024 * 1024)} MB"
                            ),
                        )
                    await f.write(chunk)
        except HTTPException:
            raise
        except Exception as e:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail=f"File write failed: {e}")

        if total == 0:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Uploaded file is empty")

        # Store a clean relative key — never embed absolute OS paths in the DB
        key = f"{key_prefix.strip('/')}/{name}"
        return self.public_url(key)

    async def save_bytes(
        self, *, data: bytes, key: str, content_type: Optional[str] = None
    ) -> str:
        """Save raw bytes to storage and return the public URL."""
        if not data:
            raise HTTPException(status_code=400, detail="Cannot save empty bytes")
        dest = self._safe_join(*key.lstrip("/").split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(dest, "wb") as f:
            await f.write(data)
        return self.public_url(key)

    async def read(self, url_or_key: str) -> bytes:
        """
        Read a stored file as raw bytes.
        Accepts both the public URL and the bare storage key.
        Raises HTTP 404 if the file does not exist on disk.
        """
        path = self._abs_path(url_or_key)
        if not path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"File not found: {path.name}",
            )
        async with aiofiles.open(path, "rb") as f:
            data = await f.read()
        if not data:
            raise HTTPException(
                status_code=404,
                detail=f"File exists but is empty: {path.name}",
            )
        return data

    async def delete(
        self, *, key: str | None = None, url: str | None = None
    ) -> None:
        """Delete a file by storage key or public URL. Silently ignores missing files."""
        target = key or (self.key_from_url(url) if url else None)
        if not target:
            return
        try:
            self._safe_join(*target.lstrip("/").split("/")).unlink()
        except FileNotFoundError:
            pass  # already gone — not an error

    def public_url(self, key: str) -> str:
        """Return the public URL for a storage key, e.g. /lab-files/lab-reports/abc.pdf"""
        return f"{self.public_base}/{key.lstrip('/')}"

    def key_from_url(self, url: str) -> str:
        """
        Strip the public_base prefix and return the bare storage key.
        Handles:  /lab-files/foo/bar.pdf  →  foo/bar.pdf
                  foo/bar.pdf             →  foo/bar.pdf  (passthrough)
        Also handles legacy prefixes stored before the fix:
                  //lab-reports/foo/bar   →  foo/bar
                  /lab-reports/foo/bar    →  foo/bar
        """
        # Normalise legacy double-slash prefix
        if url.startswith("//lab-reports/"):
            url = url.replace("//lab-reports/", "/lab-files/", 1)
        elif url.startswith("/lab-reports/"):
            url = url.replace("/lab-reports/", "/lab-files/", 1)

        if url.startswith(self.public_base):
            return url[len(self.public_base):].lstrip("/")
        return url.lstrip("/")