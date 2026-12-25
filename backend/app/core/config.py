import secrets

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Startup-PDF Processing Backend"
    API_V1_STR: str = "/api/v1"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    METRICS_TOKEN: str = ""  # Lets a monitoring system read /metrics. Empty: no metrics

    # Server binding
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # Storage and file constraints
    STORAGE_DIR: str = "./storage"
    TEMP_STORAGE_DIR: str = "./storage/temp"
    DB_PATH: str = "./storage/startup_pdf.db"
    MAX_UPLOAD_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB
    MAX_REQUEST_BYTES: int = 10 * 1024 * 1024  # Of all requests that are not uploads
    FILE_RETENTION_MINUTES: int = 60
    MAX_STORAGE_PER_USER_BYTES: int = 500 * 1024 * 1024
    MAX_FILES_PER_JOB: int = 10
    MAX_PAGES_PER_JOB: int = 500
    MAX_IMAGE_PIXELS: int = 60_000_000  # An A3 page at 400 DPI has about 31 million
    VERAPDF_PATH: str = ""  # The verapdf program or its .jar file. Empty: search the PATH
    SOFFICE_PATH: str = ""  # LibreOffice. Empty: search the PATH
    CHROMIUM_PATH: str = ""  # Empty: the browser that Playwright has installed
    ALLOWED_EXTENSIONS: list[str] = [".pdf"]

    # Concurrency and execution limits
    MAX_CONCURRENT_JOBS: int = 4
    PROCESSING_TIMEOUT_SECONDS: int = 300
    JOB_MEMORY_LIMIT_MB: int = 2048  # For one job process, on Linux
    JOB_RETENTION_MINUTES: int = 120
    DIRECT_TIMEOUT_SECONDS: int = 60  # For inspections, which answer directly
    JOB_MAX_RETRIES: int = 2  # After a worker has stopped in the middle of a job
    WORKER_HEARTBEAT_SECONDS: float = 5
    WORKER_LOST_SECONDS: float = 30
    CLEANUP_INTERVAL_SECONDS: float = 300

    # Authentication & Multi-Tenancy
    AUTH_SECRET_KEY: str = ""
    JOB_SECRETS_KEY: str = ""  # Encrypts job parameters. The API and all workers need the same
    AUTH_TOKEN_TTL_MINUTES: int = 60
    AUTH_REFRESH_TTL_MINUTES: int = 1440
    AUTH_REQUIRED: bool = False  # Set True in strict multi-tenant production

    @model_validator(mode="after")
    def _validate_production(self) -> "Settings":
        is_prod = self.ENVIRONMENT.strip().lower() == "production"
        placeholder = "CHANGE_ME_TO_A_LONG_RANDOM_SECRET"
        if is_prod:
            for name in ("AUTH_SECRET_KEY", "JOB_SECRETS_KEY"):
                value = getattr(self, name)
                if value == placeholder or len(value) < 32 or len(set(value)) < 10:
                    raise ValueError(
                        f"Invalid production configuration: {name} must be explicitly set "
                        "to a strong secret of at least 32 characters."
                    )
            if self.AUTH_SECRET_KEY == self.JOB_SECRETS_KEY:
                raise ValueError(
                    "Invalid production configuration: AUTH_SECRET_KEY and JOB_SECRETS_KEY "
                    "must be different."
                )
            if self.METRICS_TOKEN and len(self.METRICS_TOKEN) < 32:
                raise ValueError(
                    "Invalid production configuration: METRICS_TOKEN must have at least "
                    "32 characters."
                )
            if not self.AUTH_REQUIRED:
                raise ValueError("Invalid production configuration: AUTH_REQUIRED must be true.")
            if self.ALLOW_UNVERIFIED_TOOLS:
                raise ValueError(
                    "Invalid production configuration: ALLOW_UNVERIFIED_TOOLS must be false."
                )
        elif not self.AUTH_SECRET_KEY:
            self.AUTH_SECRET_KEY = secrets.token_urlsafe(32)
        return self

    # API Rate Limiting (shared across workers via SQLite)
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MIN: int = 20
    RATE_LIMIT_JOBS_PER_MIN: int = 60
    RATE_LIMIT_UPLOADS_PER_MIN: int = 30
    RATE_LIMIT_AI_PER_MIN: int = 10

    # AI Provider Configuration (optional; no hardcoded keys)
    AI_PROVIDER: str = "none"
    AI_API_KEY: str = ""
    AI_MODEL: str = ""
    AI_BASE_URL: str = ""
    AI_TIMEOUT_SECONDS: int = 60
    AI_MAX_INPUT_CHARS: int = 24_000  # In one request. Longer documents are split
    AI_MAX_DOCUMENT_CHARS: int = 600_000

    # Engine status flags
    PDF_ENGINE_ACTIVE: bool = True
    CATALOG_PATH: str = ""  # Defaults to contracts/tool-catalog.json in the repository
    # Development and tests only: run tools that are still in development
    ALLOW_UNVERIFIED_TOOLS: bool = False
    OCR_ENGINE_ACTIVE: bool = False

    # Addresses or networks of proxies whose X-Forwarded-For header may be believed
    TRUSTED_PROXIES: list[str] = []

    # Security & CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
