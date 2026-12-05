from __future__ import annotations


class MaroError(Exception):
    pass


class MaroConnectionError(MaroError):
    """Unreachable, or an answer that cannot be used."""


class MaroUnreachableError(MaroConnectionError):
    """No answer at all, e.g. switched off."""


class MaroCertificateError(MaroError):
    pass


class MaroResponseError(MaroError):
    """A status code the endpoint does not document."""

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


class MaroBadRequestError(MaroResponseError):
    pass


class MaroAuthError(MaroResponseError):
    pass


class MaroNotFoundError(MaroResponseError):
    pass


class MaroBusyError(MaroResponseError):
    pass


STATUS_ERRORS: dict[int, type[MaroResponseError]] = {
    400: MaroBadRequestError,
    401: MaroAuthError,
    404: MaroNotFoundError,
    409: MaroBusyError,
}
