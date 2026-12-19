import logging
import sys

from app.logs import RedactingFormatter, is_not_health_check
from app.services import flex


def test_token_is_redacted_even_in_tracebacks():
    url = f"{flex.URL}SendRequest?t=secret-token&q=42&v=3"
    try:
        raise ValueError(url)
    except ValueError:
        record = logging.LogRecord("x", logging.ERROR, "", 1, "%s", (url,), sys.exc_info())
    text = RedactingFormatter("%(message)s").format(record)
    assert "secret-token" not in text
    assert text.count("t=***&q=42") == 2


def test_health_checks_are_not_logged():
    def access(path):
        args = ("127.0.0.1:1", "GET", path, "1.1", 200)
        return logging.LogRecord("uvicorn.access", logging.INFO, "", 1, "", args, None)

    assert not is_not_health_check(access("/health"))
    assert is_not_health_check(access("/api/accounts"))


def test_errors_are_logged_without_values(api, caplog):
    caplog.set_level(logging.INFO)
    api.post("/api/accounts", json={"name": "Tajný účet", "opening": "veľa"})
    api.delete("/api/accounts/99")
    assert "POST /api/accounts: invalid body.kind (missing)" in caplog.text
    assert "body.opening (int_parsing)" in caplog.text
    assert "Tajný" not in caplog.text and "veľa" not in caplog.text
    assert "DELETE /api/accounts/99: Účet neexistuje." in caplog.text
