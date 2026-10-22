from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID


@dataclass(frozen=True)
class FileMetadata:
    """Internal metadata descriptor for private file storage artifacts."""

    file_id: UUID
    filename: str
    size_bytes: int
    content_type: str
    category: str  # "upload", "intermediate", "output"
    created_at: datetime
    expires_at: datetime
    storage_path: Path

    @property
    def is_expired(self) -> bool:
        """Check if file has passed its retention time-to-live."""
        return datetime.now(UTC) > self.expires_at


class FileStorage(ABC):
    """Abstract interface defining private server-side file persistence."""

    @abstractmethod
    def save_upload(
        self,
        file_id: UUID,
        filename: str,
        content: bytes,
        content_type: str = "application/pdf",
        ttl_minutes: int = 60,
    ) -> FileMetadata:
        """Store an uploaded user document in isolated private storage."""
        pass

    @abstractmethod
    def save_output(
        self,
        file_id: UUID,
        filename: str,
        content: bytes,
        content_type: str = "application/pdf",
        ttl_minutes: int = 60,
    ) -> FileMetadata:
        """Store a verified transformation output artifact."""
        pass

    @abstractmethod
    def create_intermediate_path(
        self,
        prefix: str = "scratch",
        suffix: str = ".pdf",
    ) -> Path:
        """Allocate an isolated scratch file path for intermediate engine execution."""
        pass

    @abstractmethod
    def get_metadata(self, file_id: UUID) -> FileMetadata | None:
        """Retrieve stored file metadata if present and not expired."""
        pass

    @abstractmethod
    def read_bytes(self, file_id: UUID) -> bytes:
        """Read full binary content of stored file. Raises FileNotFoundError if missing."""
        pass

    @abstractmethod
    def get_file_path(self, file_id: UUID) -> Path | None:
        """Return safe internal filesystem path for engine processing if present."""
        pass

    @abstractmethod
    def delete_file(self, file_id: UUID) -> bool:
        """Explicitly purge a file and its metadata."""
        pass

    @abstractmethod
    def purge_expired(self) -> int:
        """Purge all files whose expiration timestamp has passed. Returns count of deleted files."""
        pass

    @abstractmethod
    def cleanup_intermediate(self, path: Path) -> bool:
        """Remove a temporary scratch file or directory safely."""
        pass
