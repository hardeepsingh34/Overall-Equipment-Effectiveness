"""Errors raised by services. main.py turns them into HTTP responses."""


class AppError(Exception):
    status_code = 400


class NotAuthenticated(AppError):
    status_code = 401


class NotAllowed(AppError):
    status_code = 403


class TooManyAttempts(AppError):
    status_code = 429


class NotFound(AppError):
    status_code = 404


class Conflict(AppError):
    status_code = 409


class PlcError(AppError):
    """The PLC could not be reached or refused the request."""
    status_code = 502
