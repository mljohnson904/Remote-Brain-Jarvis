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
    # Handoffs, activity and review records for /api/v1 live here, outside Git. Keep it private.
    data_dir: Path = BACKEND_DIR / ".data"
    # Extra bearer tokens for assistants, "codex:<token>,claude:<token>". They may read the workspace and
    # create or update handoffs, but only the owner token (api_token) may approve or reject proposals.
    assistant_tokens: str = ""
    model_tag: str = "jarvis"
    # Coding sessions in chat (jarvis/agents.py). They use the login of the `claude` / `codex` CLI on this machine.
    # With use_subscription, the agents don't see ANTHROPIC_API_KEY / OPENAI_API_KEY, so a subscription login is
    # used instead of a pay-per-token key.
    agent_use_subscription: bool = True
    agent_claude_model: str = ""  # empty: Claude Code's own default
    agent_codex_model: str = ""   # empty: Codex's own default
    agent_max_turns: int = 50

    @property
    def root(self) -> Path:
        root = self.brain_root
        if not root.is_absolute():
            root = (BACKEND_DIR / root).resolve()
        return root

    @property
    def data_path(self) -> Path:
        d = self.data_dir
        return d if d.is_absolute() else (BACKEND_DIR / d).resolve()

    @property
    def assistants(self) -> dict[str, str]:
        """token -> assistant name."""
        out = {}
        for pair in self.assistant_tokens.split(","):
            name, _, token = pair.strip().partition(":")
            if name.strip() in ("codex", "claude") and token.strip():
                out[token.strip()] = name.strip()
        return out

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
