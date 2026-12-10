"""Settings, read from environment variables (prefix JARVIS_) or backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JARVIS_", env_file=BACKEND_DIR / ".env", extra="ignore")

    brain_root: Path = BACKEND_DIR.parent
    api_token: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    chat_model: str = "claude-opus-5-5"
    chat_effort: str = "medium"
    chat_max_tokens: int = 64000
    # Which assistant answers when the frontend doesn't say: "claude" or "chatgpt".
    default_provider: str = "claude"
    # Any chat model your OpenAI account can use. Credentials come from OPENAI_API_KEY.
    openai_model: str = "gpt-5"
    git_sync: bool = False
    model_tag: str = "jarvis"

    @property
    def root(self) -> Path:
        root = self.brain_root
        if not root.is_absolute():
            root = (BACKEND_DIR / root).resolve()
        return root

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
