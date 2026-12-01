from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    APP_NAME: str = "Focus Day"
    APP_VERSION: str = "2.0.0"
    DATABASE_URL: str = f"sqlite:///{DATA_DIR / 'focus_day.db'}"

    # OpenAI-compatible LLM Gateway (supports OpenAI, Groq, OpenRouter, or local endpoints)
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: float = 30.0
    MAX_AGENT_RETRIES: int = 2

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
