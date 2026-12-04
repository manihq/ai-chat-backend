from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# The placeholder secret. The app warns at startup if it's still in use.
DEFAULT_JWT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    """App settings, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./chat.db"

    # Used to sign login tokens. Always set your own in .env.
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # one week

    # "openai" talks to the real API; "mock" echoes messages back,
    # so you can run the app without an API key.
    ai_provider: str = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    system_prompt: str = "You are a helpful assistant."
    # How many earlier messages are sent to the model as context.
    history_limit: int = 20
    # How long one request to the AI may take, and how often a failed one is retried.
    # Keep timeout * (retries + 1) below the client's read timeout (90 s in the Android app).
    ai_timeout_seconds: float = 40.0
    ai_max_retries: int = 1

    # Failed logins allowed per email and client IP within the window before
    # further attempts get 429 Too Many Requests.
    login_max_failures: int = 5
    login_window_seconds: int = 300

    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
