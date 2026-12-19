"""Errors shown to the user. The handler in app/main.py turns them into responses."""


class AppError(Exception):
    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class InvalidError(AppError):
    status_code = 422


class UnavailableError(AppError):
    status_code = 503


def found[T](row: T | None, message: str) -> T:
    if row is None:
        raise NotFoundError(message)
    return row
