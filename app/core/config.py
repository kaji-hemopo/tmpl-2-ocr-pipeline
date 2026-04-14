"""Core configuration for OCR pipeline."""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    APP_NAME: str = "OCR Data Pipeline"
    DEBUG: bool = False
    VERSION: str = "1.0.0"

    # File storage
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE_MB: int = 10

    # OCR settings
    TESSERACT_LANG: str = "jpn+eng"
    TESSERACT_CONFIG: str = "--psm 3 --oem 3"

    # Structured field patterns
    DATE_PATTERNS: list[str] = [
        r"\d{4}[/\-]\d{1,2}[/\-]\d{1,2}",
        r"\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}",
        r"\d{4}年\d{1,2}月\d{1,2}日",
    ]
    EMAIL_PATTERN: str = r"[\w.+-]+@[\w-]+\.[\w.-]+"
    PHONE_PATTERNS: list[str] = [
        r"\+81[-\s]?\d[-\s]?\d{4}[-\s]?\d{4}",
        r"\d{2,4}[-\s]\d{3,4}[-\s]\d{3,4}",
        r"\d{10,11}",
    ]
    CURRENCY_PATTERN: str = r"[\￥\¥\$]?\s*[\d,]+"

    # Rate limiting
    MAX_REQUESTS_PER_MINUTE: int = 30

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
