"""Async client for the local REST API of MARO espresso machines."""

from ._operations import Event, ProfilesEvent, StatusEvent
from .certificate_info import FINGERPRINT, CertificateInfo, certificate_info
from .client import Connected, Disconnected, MaroClient, async_fetch_certificate
from .discovery import SERVICE_TYPE, DiscoveredMachine, async_discover, parse_service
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
from .models import (
    Action,
    Info,
    MachineStatus,
    Model,
    Profile,
    ProfileId,
    ProfileMode,
    Profiles,
    Status,
    UpdateState,
)

__all__ = [
    "FINGERPRINT",
    "SERVICE_TYPE",
    "Action",
    "CertificateInfo",
    "Connected",
    "Disconnected",
    "DiscoveredMachine",
    "Event",
    "Info",
    "MachineStatus",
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
    "Model",
    "Profile",
    "ProfileId",
    "ProfileMode",
    "Profiles",
    "ProfilesEvent",
    "Status",
    "StatusEvent",
    "UpdateState",
    "async_discover",
    "async_fetch_certificate",
    "certificate_info",
    "parse_service",
]
