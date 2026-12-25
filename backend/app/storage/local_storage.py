import json
import re
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import BinaryIO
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
    """Whether the start of a file is that of a PDF.

    Damaged files must pass, because Repair PDF exists for them.
    """
    return 32 <= len(content) and b"%PDF-" in content[:1024]


class LocalStorage(FileStorage):
    """Files on disk. Each has a `.meta.json` file, which is read again on every lookup,
    because the API and the workers are separate programs."""

    def __init__(self, base_dir: Path | str | None = None) -> None:
        root = Path(base_dir or settings.STORAGE_DIR).resolve()
        self.base_dir = root
        self.uploads_dir = root / "uploads"
        self.intermediates_dir = root / "intermediates"
        self.outputs_dir = root / "outputs"
        for folder in (self.uploads_dir, self.intermediates_dir, self.outputs_dir):
            folder.mkdir(parents=True, exist_ok=True)

    def _read_metadata(self, path: Path) -> FileMetadata | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return FileMetadata(
                file_id=UUID(data["file_id"]),
                filename=data["filename"],
                size_bytes=data["size_bytes"],
                content_type=data["content_type"],
                category=data["category"],
                created_at=datetime.fromisoformat(data["created_at"]),
                expires_at=datetime.fromisoformat(data["expires_at"]),
                storage_path=path.parent / Path(data["storage_path"]).name,
            )
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _find(self, file_id: UUID) -> FileMetadata | None:
        for folder in (self.uploads_dir, self.outputs_dir):
            meta = self._read_metadata(folder / f"{file_id}.meta.json")
            if meta:
                return meta
        return None

    def _save(
        self, folder: Path, name: str, file_id: UUID, filename: str,
        content: bytes | Path | BinaryIO, content_type: str, category: str, ttl: int | None,
    ) -> FileMetadata:
        now = datetime.now(UTC)
        target = folder / name
        scratch = self.intermediates_dir / f"{category}_{uuid4().hex}.tmp"
        try:
            if isinstance(content, bytes):
                scratch.write_bytes(content)
            elif isinstance(content, Path):
                shutil.move(content, scratch)
            else:
                with open(scratch, "wb") as file:
                    shutil.copyfileobj(content, file, 1 << 20)
            size = scratch.stat().st_size
            scratch.replace(target)
        finally:
            scratch.unlink(missing_ok=True)
        meta = FileMetadata(
            file_id=file_id,
            filename=sanitize_filename(filename),
            size_bytes=size,
            content_type=content_type,
            category=category,
            created_at=now,
            expires_at=now + timedelta(minutes=ttl or settings.FILE_RETENTION_MINUTES),
            storage_path=target,
        )
        # Others may look for the file at any time, so the description appears in one step
        scratch.write_text(json.dumps({
            "file_id": str(file_id),
            "filename": meta.filename,
            "size_bytes": size,
            "content_type": content_type,
            "category": category,
            "created_at": now.isoformat(),
            "expires_at": meta.expires_at.isoformat(),
            "storage_path": name,
        }), encoding="utf-8")
        scratch.replace(folder / f"{file_id}.meta.json")
        logger.info("Stored %s %s (%d bytes)", category, file_id, size)
        return meta

    def save_upload(
        self, file_id: UUID, filename: str, content: bytes | BinaryIO,
        content_type: str = "application/pdf", ttl_minutes: int | None = None,
    ) -> FileMetadata:
        return self._save(self.uploads_dir, f"{file_id}.bin", file_id, filename, content,
                          content_type, "upload", ttl_minutes)

    def save_output(
        self, file_id: UUID, filename: str, content: bytes | Path,
        content_type: str = "application/pdf", ttl_minutes: int | None = None,
    ) -> FileMetadata:
        return self._save(self.outputs_dir, f"{file_id}.bin", file_id, filename, content,
                          content_type, "output", ttl_minutes)

    def create_intermediate_path(self, prefix: str = "scratch", suffix: str = ".pdf") -> Path:
        return self.intermediates_dir / f"{prefix}_{uuid4().hex}{suffix}"

    def get_metadata(self, file_id: UUID) -> FileMetadata | None:
        meta = self._find(file_id)
        if meta and meta.is_expired:
            self.delete_file(file_id)
            return None
        return meta

    def read_bytes(self, file_id: UUID) -> bytes:
        path = self.get_file_path(file_id)
        if not path:
            raise FileNotFoundError(f"Storage artifact for file ID {file_id} not found.")
        return path.read_bytes()

    def get_file_path(self, file_id: UUID) -> Path | None:
        meta = self.get_metadata(file_id)
        return meta.storage_path if meta and meta.storage_path.is_file() else None

    def delete_file(self, file_id: UUID) -> bool:
        meta = self._find(file_id)
        if not meta:
            return False
        try:
            meta.storage_path.unlink(missing_ok=True)
            (meta.storage_path.parent / f"{file_id}.meta.json").unlink(missing_ok=True)
        except OSError:
            logger.error("Could not delete file %s", file_id)
            return False
        return True

    def purge_expired(self) -> int:
        purged = 0
        for folder in (self.uploads_dir, self.outputs_dir):
            for path in folder.glob("*.meta.json"):
                meta = self._read_metadata(path)
                if meta and meta.is_expired:
                    purged += self.delete_file(meta.file_id)
        # Temporary files, and files without a readable description, left by a crash
        oldest = datetime.now(UTC).timestamp() - settings.FILE_RETENTION_MINUTES * 60
        for folder in (self.intermediates_dir, self.uploads_dir, self.outputs_dir):
            for path in folder.iterdir():
                try:
                    if path.stat().st_mtime > oldest or not path.is_file():
                        continue
                    meta_path = path if path.name.endswith(".meta.json") else (
                        path.with_suffix(".meta.json")
                    )
                    if folder == self.intermediates_dir or not self._read_metadata(meta_path):
                        path.unlink()
                        purged += 1
                except OSError:
                    continue
        if purged:
            logger.info("Purged %d expired files", purged)
        return purged

    def cleanup_intermediate(self, path: Path) -> bool:
        try:
            resolved = path.resolve()
            if resolved.is_relative_to(self.intermediates_dir) and resolved.is_file():
                resolved.unlink()
                return True
        except OSError:
            logger.warning("Could not delete a temporary file")
        return False
