"""Logging to the console, where both the terminal and Docker pick it up.

Amounts and request bodies are never logged.
"""

import logging
import logging.config
import os
import re
import sys
from io import TextIOWrapper

# The IBKR token is the parameter t of the request URL. It should never get into a message,
# this covers errors raised by libraries.
TOKEN = re.compile(r"([?&]t=)[^&\s'\"]+")


class RedactingFormatter(logging.Formatter):
    """Works on the whole text, so it covers tracebacks too."""

    def format(self, record: logging.LogRecord) -> str:
        return TOKEN.sub(r"\1***", super().format(record))


def is_not_health_check(record: logging.LogRecord) -> bool:
    """Docker asks every 30 seconds."""
    return not (isinstance(record.args, tuple) and "/health" in record.args)


def configure_logging() -> None:
    # Windows would write Slovak messages to a file in a legacy encoding.
    if isinstance(sys.stderr, TextIOWrapper):
        sys.stderr.reconfigure(encoding="utf-8")
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "()": RedactingFormatter,
                    "format": "%(asctime)s %(levelname)-7s %(name)s: %(message)s",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                }
            },
            "filters": {"no_health": {"()": lambda: is_not_health_check}},
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                    "filters": ["no_health"],
                }
            },
            "root": {"level": "WARNING", "handlers": ["console"]},
            "loggers": {
                "app": {"level": os.environ.get("JANFINANCE_LOG_LEVEL", "INFO").upper()},
                "alembic": {"level": "INFO"},
                # Replaces the handlers of uvicorn, which print no time.
                "uvicorn": {"level": "INFO", "handlers": [], "propagate": True},
                "uvicorn.error": {"level": "INFO", "handlers": [], "propagate": True},
                "uvicorn.access": {"level": "INFO", "handlers": [], "propagate": True},
            },
        }
    )
