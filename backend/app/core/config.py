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
    MAX_UPLOAD_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB
    TEMP_STORAGE_DIR: str = "./storage/temp"

    # Engine status flags
    PDF_ENGINE_ACTIVE: bool = False
    OCR_ENGINE_ACTIVE: bool = False

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
