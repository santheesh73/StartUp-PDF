import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path for both local and root test executions
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.api import deps
from app.core.config import settings
from app.db import database as db_module
from app.main import app
from app.worker import Worker


@pytest.fixture(autouse=True)
def isolated_test_environment(tmp_path: Path) -> Iterator[None]:
    """Isolate SQLite DB and file storage per test so developer state is never touched."""
    orig_storage = settings.STORAGE_DIR
    orig_temp = settings.TEMP_STORAGE_DIR
    orig_db = settings.DB_PATH

    test_storage = tmp_path / "storage"
    test_temp = test_storage / "temp"
    test_db = test_storage / "test_startup_pdf.db"
    test_storage.mkdir(parents=True, exist_ok=True)
    test_temp.mkdir(parents=True, exist_ok=True)

    settings.STORAGE_DIR = str(test_storage)
    settings.TEMP_STORAGE_DIR = str(test_temp)
    settings.DB_PATH = str(test_db)

    # Lifecycle tests may use tools that have not passed their gate yet
    settings.ALLOW_UNVERIFIED_TOOLS = True

    db_module._default_db = None
    for fn in (
        deps.get_storage,
        deps.get_db,
        deps.get_job_repository,
        deps.get_auth_service,
        deps.get_rate_limiter,
        deps.get_job_service,
    ):
        fn.cache_clear()

    try:
        yield
    finally:
        settings.STORAGE_DIR = orig_storage
        settings.TEMP_STORAGE_DIR = orig_temp
        settings.DB_PATH = orig_db
        settings.ALLOW_UNVERIFIED_TOOLS = False
        db_module._default_db = None
        for fn in (
            deps.get_storage,
            deps.get_db,
            deps.get_job_repository,
            deps.get_auth_service,
            deps.get_rate_limiter,
            deps.get_job_service,
        ):
            fn.cache_clear()


@pytest.fixture
def no_worker() -> None:
    """Jobs stay queued because nothing processes them."""


@pytest.fixture
def client(request: pytest.FixtureRequest) -> Iterator[TestClient]:
    """The API, with a real worker beside it unless the test asks for `no_worker`."""
    if "no_worker" in request.fixturenames:
        yield TestClient(app)
        return
    worker = Worker(poll_seconds=0.02)
    thread = threading.Thread(target=worker.run)
    worker.repo.heartbeat(worker.id)  # It is running before the first request
    thread.start()
    try:
        yield TestClient(app)
    finally:
        worker.stopping.set()
        thread.join()
