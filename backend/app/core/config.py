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
    MAX_UPLOAD_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB
    FILE_RETENTION_MINUTES: int = 60
    MAX_FILES_PER_JOB: int = 10
    MAX_PAGES_PER_JOB: int = 500
    ALLOWED_EXTENSIONS: list[str] = [".pdf"]

    # Concurrency and execution limits
    MAX_CONCURRENT_JOBS: int = 4
    PROCESSING_TIMEOUT_SECONDS: int = 60

    # Engine status flags
    PDF_ENGINE_ACTIVE: bool = False
    OCR_ENGINE_ACTIVE: bool = False

    # Security & CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
