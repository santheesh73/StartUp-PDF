import io

from fastapi.testclient import TestClient

from tests.fixtures.sample_pdfs import SamplePdfFixtures


def test_upload_valid_pdf(client: TestClient) -> None:
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    files = {"file": ("test_doc.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    response = client.post(
        "/api/v1/files/upload",
        files=files,
        headers={"X-Correlation-ID": "test-corr-upload-1"},
    )
    assert response.status_code == 201
    data = response.json()

    assert "fileId" in data
    assert data["filename"] == "test_doc.pdf"
    assert data["sizeBytes"] == len(pdf_bytes)
    assert data["contentType"] == "application/pdf"
    assert "expiresAt" in data
    assert "uploadedAt" in data


def test_upload_empty_file_rejected(client: TestClient) -> None:
    files = {"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")}

    response = client.post("/api/v1/files/upload", files=files)
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "EMPTY_FILE"
    assert "empty" in data["message"].lower()


def test_upload_corrupt_non_pdf_rejected(client: TestClient) -> None:
    corrupt_bytes = SamplePdfFixtures.create_corrupt_pdf()
    files = {"file": ("fake.pdf", io.BytesIO(corrupt_bytes), "application/pdf")}

    response = client.post("/api/v1/files/upload", files=files)
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "INVALID_PDF"
    assert "valid pdf" in data["message"].lower()


def test_upload_filename_sanitization(client: TestClient) -> None:
    pdf_bytes = SamplePdfFixtures.create_single_page_pdf()
    files = {"file": ("../../etc/passwd.pdf", io.BytesIO(pdf_bytes), "application/pdf")}

    response = client.post("/api/v1/files/upload", files=files)
    assert response.status_code == 201
    data = response.json()
    assert data["filename"] == "passwd.pdf"
    assert ".." not in data["filename"]
    assert "/" not in data["filename"]
