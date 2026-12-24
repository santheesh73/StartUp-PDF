import secrets

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Startup-PDF Processing Backend"
    API_V1_STR: str = "/api/v1"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Server binding
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # Storage and file constraints
    STORAGE_DIR: str = "./storage"
    TEMP_STORAGE_DIR: str = "./storage/temp"
    DB_PATH: str = "./storage/startup_pdf.db"
    MAX_UPLOAD_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB
    FILE_RETENTION_MINUTES: int = 60
    MAX_FILES_PER_JOB: int = 10
    MAX_PAGES_PER_JOB: int = 500
    MAX_IMAGE_PIXELS: int = 60_000_000  # An A3 page at 400 DPI has about 31 million
    VERAPDF_PATH: str = ""  # The verapdf program or its .jar file. Empty: search the PATH
    ALLOWED_EXTENSIONS: list[str] = [".pdf"]

    # Concurrency and execution limits
    MAX_CONCURRENT_JOBS: int = 4
    PROCESSING_TIMEOUT_SECONDS: int = 300
    JOB_MEMORY_LIMIT_MB: int = 2048  # For one job process, on Linux
    JOB_RETENTION_MINUTES: int = 120

    # Authentication & Multi-Tenancy
    AUTH_SECRET_KEY: str = ""
    AUTH_TOKEN_TTL_MINUTES: int = 60
    AUTH_REFRESH_TTL_MINUTES: int = 1440
    AUTH_REQUIRED: bool = False  # Set True in strict multi-tenant production

    @model_validator(mode="after")
    def _validate_auth_secret(self) -> "Settings":
        is_prod = self.ENVIRONMENT.strip().lower() == "production"
        placeholder = "CHANGE_ME_TO_A_LONG_RANDOM_SECRET"
        if is_prod:
            if (
                not self.AUTH_SECRET_KEY
                or self.AUTH_SECRET_KEY == placeholder
                or len(self.AUTH_SECRET_KEY) < 32
            ):
                raise ValueError(
                    "Invalid production configuration: AUTH_SECRET_KEY must be explicitly set "
                    "to a strong secret of at least 32 characters."
                )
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
    RATE_LIMIT_AI_PER_MIN: int = 10

    # AI Provider Configuration (optional; no hardcoded keys)
    AI_PROVIDER: str = "none"
    AI_API_KEY: str = ""
    AI_MODEL: str = ""
    AI_BASE_URL: str = ""
    AI_TIMEOUT_SECONDS: int = 30
    AI_MAX_INPUT_CHARS: int = 50000

    # Engine status flags
    PDF_ENGINE_ACTIVE: bool = True
    CATALOG_PATH: str = ""  # Defaults to contracts/tool-catalog.json in the repository
    # Development and tests only: run tools that are still in development
    ALLOW_UNVERIFIED_TOOLS: bool = False
    OCR_ENGINE_ACTIVE: bool = False

    # Security & CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
