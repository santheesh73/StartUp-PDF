import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from app.core.config import settings
from app.core.logging import logger
from app.storage.interface import FileMetadata, FileStorage


def sanitize_filename(filename: str) -> str:
    """Sanitize client-provided filename to prevent path traversal and shell injection."""
    normalized = filename.replace("\\", "/")
    cleaned = Path(normalized).name
    # Strip null bytes and control characters
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", cleaned)
    # Strip leading dots or slashes
    cleaned = cleaned.lstrip(". /\\")
    if not cleaned or cleaned.isspace():
        return "document.pdf"
    # Ensure reasonable length
    if len(cleaned) > 255:
        stem = Path(cleaned).stem[:240]
        ext = Path(cleaned).suffix[:10]
        cleaned = f"{stem}{ext}"
    return cleaned


def is_valid_pdf_content(content: bytes) -> bool:
    """Validate that binary content conforms to minimum ISO 32000-1 structure."""
    if len(content) < 32:
        return False
    # PDF specification allows header within first 1024 bytes
    header_idx = content.find(b"%PDF-")
    if header_idx == -1 or header_idx > 1024:
        return False
    # Check for EOF marker near the end
    eof_idx = content.rfind(b"%%EOF")
    if eof_idx == -1:
        return False
    return True


class LocalStorage(FileStorage):
    """Local filesystem-backed private storage adapter."""

    def __init__(self, base_dir: Path | str | None = None) -> None:
        root = Path(base_dir or settings.STORAGE_DIR).resolve()
        self.base_dir = root
        self.uploads_dir = root / "uploads"
        self.intermediates_dir = root / "intermediates"
        self.outputs_dir = root / "outputs"

        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.intermediates_dir.mkdir(parents=True, exist_ok=True)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

        self._registry: dict[UUID, FileMetadata] = {}
        self._load_persisted_metadata()

    def _load_persisted_metadata(self) -> None:
        """Load any existing .meta.json descriptors on startup for crash resilience."""
        for target_dir in [self.uploads_dir, self.outputs_dir]:
            for meta_file in target_dir.glob("*.meta.json"):
                try:
                    with open(meta_file, encoding="utf-8") as f:
                        data = json.load(f)
                    file_id = UUID(data["file_id"])
                    storage_path = Path(data["storage_path"])
                    if storage_path.is_file():
                        meta = FileMetadata(
                            file_id=file_id,
                            filename=data["filename"],
                            size_bytes=data["size_bytes"],
                            content_type=data["content_type"],
                            category=data["category"],
                            created_at=datetime.fromisoformat(data["created_at"]),
                            expires_at=datetime.fromisoformat(data["expires_at"]),
                            storage_path=storage_path,
                        )
                        self._registry[file_id] = meta
                except Exception as err:
                    logger.warning("Failed to load metadata file %s: %s", meta_file, err)

    def _persist_metadata(self, meta: FileMetadata) -> None:
        meta_path = meta.storage_path.with_suffix(".meta.json")
        data = {
            "file_id": str(meta.file_id),
            "filename": meta.filename,
            "size_bytes": meta.size_bytes,
            "content_type": meta.content_type,
            "category": meta.category,
            "created_at": meta.created_at.isoformat(),
            "expires_at": meta.expires_at.isoformat(),
            "storage_path": str(meta.storage_path),
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def save_upload(
        self,
        file_id: UUID,
        filename: str,
        content: bytes,
        content_type: str = "application/pdf",
        ttl_minutes: int | None = None,
    ) -> FileMetadata:
        effective_ttl = ttl_minutes or settings.FILE_RETENTION_MINUTES
        safe_name = sanitize_filename(filename)
        now = datetime.now(UTC)
        expires_at = now + timedelta(minutes=effective_ttl)

        target_path = self.uploads_dir / f"{file_id}.bin"
        # Atomic write via scratch file
        scratch_path = self.intermediates_dir / f"upload_{file_id}_{uuid4().hex[:8]}.tmp"
        scratch_path.write_bytes(content)
        scratch_path.replace(target_path)

        meta = FileMetadata(
            file_id=file_id,
            filename=safe_name,
            size_bytes=len(content),
            content_type=content_type,
            category="upload",
            created_at=now,
            expires_at=expires_at,
            storage_path=target_path,
        )
        self._registry[file_id] = meta
        self._persist_metadata(meta)
        logger.info(
            "Saved upload %s (%s, %d bytes) to private storage, expires at %s",
            file_id,
            safe_name,
            len(content),
            expires_at.isoformat(),
        )
        return meta

    def save_output(
        self,
        file_id: UUID,
        filename: str,
        content: bytes,
        content_type: str = "application/pdf",
        ttl_minutes: int | None = None,
    ) -> FileMetadata:
        effective_ttl = ttl_minutes or settings.FILE_RETENTION_MINUTES
        safe_name = sanitize_filename(filename)
        now = datetime.now(UTC)
        expires_at = now + timedelta(minutes=effective_ttl)

        ext = Path(safe_name).suffix or ".pdf"
        target_path = self.outputs_dir / f"{file_id}{ext}"
        scratch_path = self.intermediates_dir / f"output_{file_id}_{uuid4().hex[:8]}.tmp"
        scratch_path.write_bytes(content)
        scratch_path.replace(target_path)

        meta = FileMetadata(
            file_id=file_id,
            filename=safe_name,
            size_bytes=len(content),
            content_type=content_type,
            category="output",
            created_at=now,
            expires_at=expires_at,
            storage_path=target_path,
        )
        self._registry[file_id] = meta
        self._persist_metadata(meta)
        logger.info(
            "Saved output artifact %s (%s, %d bytes), expires at %s",
            file_id,
            safe_name,
            len(content),
            expires_at.isoformat(),
        )
        return meta

    def create_intermediate_path(
        self,
        prefix: str = "scratch",
        suffix: str = ".pdf",
    ) -> Path:
        name = f"{prefix}_{uuid4().hex}{suffix}"
        return self.intermediates_dir / name

    def get_metadata(self, file_id: UUID) -> FileMetadata | None:
        meta = self._registry.get(file_id)
        if not meta:
            return None
        if meta.is_expired:
            self.delete_file(file_id)
            return None
        return meta

    def read_bytes(self, file_id: UUID) -> bytes:
        meta = self.get_metadata(file_id)
        if not meta or not meta.storage_path.is_file():
            raise FileNotFoundError(f"Storage artifact for file ID {file_id} not found.")
        return meta.storage_path.read_bytes()

    def get_file_path(self, file_id: UUID) -> Path | None:
        meta = self.get_metadata(file_id)
        if not meta or not meta.storage_path.is_file():
            return None
        return meta.storage_path

    def delete_file(self, file_id: UUID) -> bool:
        meta = self._registry.pop(file_id, None)
        deleted = False
        if meta and meta.storage_path.is_file():
            try:
                meta.storage_path.unlink()
                deleted = True
            except OSError as err:
                logger.error("Failed to delete file %s: %s", meta.storage_path, err)
            meta_path = meta.storage_path.with_suffix(".meta.json")
            if meta_path.is_file():
                try:
                    meta_path.unlink()
                except OSError:
                    pass
        return deleted

    def purge_expired(self) -> int:
        now = datetime.now(UTC)
        expired_ids = [fid for fid, meta in self._registry.items() if now > meta.expires_at]
        purged_count = 0
        for fid in expired_ids:
            if self.delete_file(fid):
                purged_count += 1

        # Also purge any dangling temporary files older than retention policy
        threshold_seconds = settings.FILE_RETENTION_MINUTES * 60
        for scratch in self.intermediates_dir.glob("*"):
            try:
                mtime = scratch.stat().st_mtime
                age = (now.timestamp() - mtime)
                if age > threshold_seconds:
                    if scratch.is_file():
                        scratch.unlink()
                        purged_count += 1
            except OSError:
                pass

        if purged_count > 0:
            logger.info("Purged %d expired storage artifacts", purged_count)
        return purged_count

    def cleanup_intermediate(self, path: Path) -> bool:
        try:
            resolved = path.resolve()
            if resolved.is_relative_to(self.intermediates_dir) and resolved.is_file():
                resolved.unlink()
                return True
        except OSError as err:
            logger.warning("Failed to clean up scratch file %s: %s", path, err)
        return False
