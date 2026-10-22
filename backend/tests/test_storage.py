import tempfile
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.storage.local_storage import (
    LocalStorage,
    is_valid_pdf_content,
    sanitize_filename,
)
from tests.fixtures.sample_pdfs import SamplePdfFixtures


def test_sanitize_filename_prevents_path_traversal() -> None:
    assert sanitize_filename("../../../etc/passwd") == "passwd"
    assert sanitize_filename("..\\..\\windows\\system32\\cmd.exe") == "cmd.exe"
    assert sanitize_filename("normal_file.pdf") == "normal_file.pdf"
    assert sanitize_filename("   ") == "document.pdf"
    assert sanitize_filename("...///") == "document.pdf"
    assert "\x00" not in sanitize_filename("doc\x00hidden.pdf")


def test_is_valid_pdf_content() -> None:
    valid_pdf = SamplePdfFixtures.create_single_page_pdf()
    assert is_valid_pdf_content(valid_pdf)

    corrupt = SamplePdfFixtures.create_corrupt_pdf()
    assert not is_valid_pdf_content(corrupt)

    truncated = SamplePdfFixtures.create_truncated_pdf()
    assert not is_valid_pdf_content(truncated)

    assert not is_valid_pdf_content(b"")
    assert not is_valid_pdf_content(b"%PDF-1.7")


def test_local_storage_lifecycle() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        storage = LocalStorage(base_dir=temp_dir)
        valid_pdf = SamplePdfFixtures.create_single_page_pdf()
        file_id = uuid4()

        # 1. Save upload
        meta = storage.save_upload(
            file_id=file_id,
            filename="../../unsafe/my_contract.pdf",
            content=valid_pdf,
            ttl_minutes=10,
        )
        assert meta.file_id == file_id
        assert meta.filename == "my_contract.pdf"
        assert meta.size_bytes == len(valid_pdf)
        assert meta.category == "upload"
        assert meta.storage_path.is_file()

        # 2. Path segregation: upload is stored under uploads/ directory
        assert meta.storage_path.parent == storage.uploads_dir

        # 3. Read bytes
        read_back = storage.read_bytes(file_id)
        assert read_back == valid_pdf

        # 4. Save output
        out_file_id = uuid4()
        out_meta = storage.save_output(
            file_id=out_file_id,
            filename="result.pdf",
            content=valid_pdf,
            ttl_minutes=10,
        )
        assert out_meta.storage_path.parent == storage.outputs_dir
        assert storage.read_bytes(out_file_id) == valid_pdf

        # 5. Scratch path allocation and cleanup
        scratch = storage.create_intermediate_path(prefix="test_scratch")
        assert scratch.parent == storage.intermediates_dir
        scratch.write_bytes(b"temp working data")
        assert scratch.is_file()
        assert storage.cleanup_intermediate(scratch)
        assert not scratch.is_file()

        # 6. Delete file
        assert storage.delete_file(file_id)
        assert not meta.storage_path.is_file()
        assert storage.get_metadata(file_id) is None


def test_storage_purge_expired_artifacts() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        storage = LocalStorage(base_dir=temp_dir)
        valid_pdf = SamplePdfFixtures.create_single_page_pdf()
        file_id = uuid4()

        # Create upload with already expired TTL
        storage.save_upload(
            file_id=file_id,
            filename="expired.pdf",
            content=valid_pdf,
            ttl_minutes=10,
        )

        # Manually backdate the metadata expiration
        meta = storage.get_metadata(file_id)
        assert meta is not None
        storage._registry[file_id] = meta.__class__(
            file_id=meta.file_id,
            filename=meta.filename,
            size_bytes=meta.size_bytes,
            content_type=meta.content_type,
            category=meta.category,
            created_at=meta.created_at - timedelta(hours=2),
            expires_at=datetime.now(UTC) - timedelta(minutes=10),
            storage_path=meta.storage_path,
        )

        # Calling get_metadata on expired file purges it
        assert storage.get_metadata(file_id) is None
        assert not meta.storage_path.is_file()
