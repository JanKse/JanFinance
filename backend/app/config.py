"""Local settings from environment variables or the uncommitted file backend/.env."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.database import BACKEND_DIR
from app.errors import UnavailableError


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


def flex_access() -> tuple[str, str] | None:
    """The token and query id, if both are set."""
    try:
        settings = FlexSettings()
    except ValueError as error:
        raise UnavailableError(
            "Súbor backend/.env sa nedá prečítať, ulož ho v kódovaní UTF-8."
        ) from error
    if settings.token is None or settings.query_id is None:
        return None
    return settings.token.get_secret_value(), settings.query_id
