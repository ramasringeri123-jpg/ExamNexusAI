"""Central configuration, loaded from environment variables / .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-change-me")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    DATA_DIR: Path = BASE_DIR / "data"
    UPLOAD_DIR: Path = DATA_DIR / "uploads"
    INDEX_DIR: Path = DATA_DIR / "indexes"
    REPORT_DIR: Path = DATA_DIR / "reports"

    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'data' / 'examnexus.db').as_posix()}")

    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "openai_compatible").lower()
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.3"))
    LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "1800"))

    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    SIMILARITY_THRESHOLD: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.78"))

    SEARCH_PROVIDER: str = os.getenv("SEARCH_PROVIDER", "duckduckgo").lower()
    SEARCH_API_KEY: str = os.getenv("SEARCH_API_KEY", "")
    RESEARCH_MAX_PAGES: int = int(os.getenv("RESEARCH_MAX_PAGES", "8"))
    RESEARCH_DOWNLOAD_PDFS: bool = _bool("RESEARCH_DOWNLOAD_PDFS", True)

    TESSERACT_CMD: str = os.getenv("TESSERACT_CMD", "")
    FRONTEND_ORIGIN: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")

    MARK_CATEGORIES = [2, 5, 7, 8, 10, 15, 20]

    @property
    def llm_enabled(self) -> bool:
        if self.LLM_PROVIDER == "none":
            return False
        # local servers like Ollama don't need a real key
        is_local = "localhost" in self.LLM_BASE_URL or "127.0.0.1" in self.LLM_BASE_URL
        return bool(self.LLM_API_KEY) or (self.LLM_PROVIDER == "openai_compatible" and is_local)


settings = Settings()
for d in (settings.DATA_DIR, settings.UPLOAD_DIR, settings.INDEX_DIR, settings.REPORT_DIR):
    d.mkdir(parents=True, exist_ok=True)
