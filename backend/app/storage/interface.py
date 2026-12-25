from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from uuid import UUID


@dataclass(frozen=True)
class FileMetadata:
    """Internal metadata descriptor for private file storage artifacts."""

    file_id: UUID
    filename: str
    size_bytes: int
    content_type: str
    category: str  # "upload" or "output"
    created_at: datetime
    expires_at: datetime
    storage_path: Path

    @property
    def is_expired(self) -> bool:
        """Check if file has passed its retention time-to-live."""
        return datetime.now(UTC) > self.expires_at


class FileStorage(ABC):
    """Private file storage that several programs use at the same time."""

    @abstractmethod
    def save_upload(
        self, file_id: UUID, filename: str, content: bytes | BinaryIO,
        content_type: str = "application/pdf", ttl_minutes: int | None = None,
    ) -> FileMetadata:
        """Store an uploaded document."""

    @abstractmethod
    def save_output(
        self, file_id: UUID, filename: str, content: bytes | Path,
        content_type: str = "application/pdf", ttl_minutes: int | None = None,
    ) -> FileMetadata:
        """Store a result. A file given by its path is moved."""

    @abstractmethod
    def create_intermediate_path(self, prefix: str = "scratch", suffix: str = ".pdf") -> Path:
        """A new path for a temporary file."""

    @abstractmethod
    def get_metadata(self, file_id: UUID) -> FileMetadata | None:
        """The stored metadata, or None if the file is missing or has expired."""

    @abstractmethod
    def read_bytes(self, file_id: UUID) -> bytes:
        """Read a file. Raises FileNotFoundError if it is missing."""

    @abstractmethod
    def get_file_path(self, file_id: UUID) -> Path | None:
        """The internal path of a file, if it exists."""

    @abstractmethod
    def delete_file(self, file_id: UUID) -> bool:
        """Delete a file and its metadata."""

    @abstractmethod
    def purge_expired(self) -> int:
        """Delete everything that has expired. Returns the number of deleted files."""

    @abstractmethod
    def cleanup_intermediate(self, path: Path) -> bool:
        """Delete a temporary file."""
