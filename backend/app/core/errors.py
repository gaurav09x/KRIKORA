"""Consistent API error types."""
from __future__ import annotations


class APIError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class NotFoundError(APIError):
    def __init__(self, entity: str, key) -> None:
        super().__init__(404, "NOT_FOUND", f"{entity} {key!r} was not found", {"entity": entity, "key": key})


class BadRequestError(APIError):
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(400, "BAD_REQUEST", message, details)


class ForbiddenError(APIError):
    def __init__(self, message: str = "Not authorised for this action") -> None:
        super().__init__(403, "FORBIDDEN", message)


class ConflictError(APIError):
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(409, "CONFLICT", message, details)


class ServiceUnavailableError(APIError):
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(503, "UNAVAILABLE", message, details)
