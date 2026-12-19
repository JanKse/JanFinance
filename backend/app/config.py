"""Local settings from environment variables or the uncommitted file backend/.env."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.database import BACKEND_DIR


class FlexSettings(BaseSettings):
    """Read-only access to the IBKR Flex Web Service."""

    model_config = SettingsConfigDict(
        env_prefix="IBKR_FLEX_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8-sig",  # Windows editors may add a byte order mark
        env_ignore_empty=True,
        extra="ignore",
    )

    token: SecretStr | None = None
    query_id: str | None = None
