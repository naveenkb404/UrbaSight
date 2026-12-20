"""Isolated evidence file storage abstraction (local backend; ready for object storage)."""

import re
from pathlib import Path
from typing import Protocol

from app.core.config import settings

_SAFE_STORED_NAME_RE = re.compile(r"^[a-f0-9]{32}\.(jpg|png|webp|pdf)$")


class EvidenceStorageBackend(Protocol):
    def save_bytes(self, stored_filename: str, content: bytes) -> None: ...
    def read_bytes(self, stored_filename: str) -> bytes: ...
    def delete(self, stored_filename: str) -> None: ...
    def exists(self, stored_filename: str) -> bool: ...


class LocalEvidenceStorage:
    """Stores uploaded evidence bytes outside public frontend directories with path-traversal guards."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self._base_dir = Path(base_dir or settings.EVIDENCE_STORAGE_DIR).resolve()

    def _safe_path(self, stored_filename: str) -> Path:
        if not _SAFE_STORED_NAME_RE.match(stored_filename):
            raise ValueError("Invalid stored filename identifier.")
        self._base_dir.mkdir(parents=True, exist_ok=True)
        candidate = (self._base_dir / stored_filename).resolve()
        if candidate.parent != self._base_dir:
            raise ValueError("Storage path traversal attempt blocked.")
        return candidate

    def save_bytes(self, stored_filename: str, content: bytes) -> None:
        target = self._safe_path(stored_filename)
        target.write_bytes(content)

    def read_bytes(self, stored_filename: str) -> bytes:
        target = self._safe_path(stored_filename)
        if not target.is_file():
            raise FileNotFoundError("Stored evidence file not found.")
        return target.read_bytes()

    def delete(self, stored_filename: str) -> None:
        target = self._safe_path(stored_filename)
        if target.is_file():
            target.unlink()

    def exists(self, stored_filename: str) -> bool:
        target = self._safe_path(stored_filename)
        return target.is_file()


def get_evidence_storage() -> LocalEvidenceStorage:
    return LocalEvidenceStorage()


class LocalOfficerDocumentStorage(LocalEvidenceStorage):
    """Dedicated private storage namespace for government officer verification documents.

    Strictly separated from public frontend assets and project evidence storage.
    """

    def __init__(self, base_dir: str | Path | None = None) -> None:
        super().__init__(base_dir or settings.OFFICER_DOC_STORAGE_DIR)


def get_officer_document_storage() -> LocalOfficerDocumentStorage:
    return LocalOfficerDocumentStorage()
