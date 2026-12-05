"""Async client for the local REST API of MARO espresso machines."""

from .certificate_info import FINGERPRINT, CertificateInfo, certificate_info
from .client import MaroClient, async_fetch_certificate
from .exceptions import (
    MaroAuthError,
    MaroBadRequestError,
    MaroBusyError,
    MaroCertificateError,
    MaroConnectionError,
    MaroError,
    MaroNotFoundError,
    MaroResponseError,
    MaroUnreachableError,
)
from .models import Action, Mode, Profile, ProfileId, Profiles, Status, Status1

__all__ = [
    "FINGERPRINT",
    "Action",
    "CertificateInfo",
    "MaroAuthError",
    "MaroBadRequestError",
    "MaroBusyError",
    "MaroCertificateError",
    "MaroClient",
    "MaroConnectionError",
    "MaroError",
    "MaroNotFoundError",
    "MaroResponseError",
    "MaroUnreachableError",
    "Mode",
    "Profile",
    "ProfileId",
    "Profiles",
    "Status",
    "Status1",
    "async_fetch_certificate",
    "certificate_info",
]
