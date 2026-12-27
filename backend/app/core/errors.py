"""Consistent application error hierarchy."""

from __future__ import annotations


class LexTraceError(Exception):
    """Base error for domain exceptions."""

    def __init__(self, message: str, status_code: int = 400, code: str = "bad_request") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class NotFoundError(LexTraceError):
    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(message, status_code=404, code="not_found")


class ConflictError(LexTraceError):
    def __init__(self, message: str = "Resource conflict.") -> None:
        super().__init__(message, status_code=409, code="conflict")


class ValidationError(LexTraceError):
    def __init__(self, message: str = "Invalid input.") -> None:
        super().__init__(message, status_code=422, code="validation_error")
