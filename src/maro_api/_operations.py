"""Events and endpoints of the MARO REST API, generated from spec/openapi.yaml."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any, ClassVar

from mashumaro.codecs.basic import BasicDecoder

from .models import (
    Action,
    CupTraySetting,
    Info,
    ProfileId,
    Profiles,
    ProfileSetting,
    Status,
)

_decoders: dict[type[Any], BasicDecoder[Any]] = {}


def decode[T](model: type[T], data: Any) -> T:
    """Decode a model from the JSON the API sent."""
    if model not in _decoders:
        _decoders[model] = BasicDecoder(model)
    decoded: T = _decoders[model].decode(data)
    return decoded


def _json(body: dict[str, Any]) -> dict[str, Any]:
    """The request's body, without the fields left out."""
    return {
        name: asdict(value)
        if is_dataclass(value) and not isinstance(value, type)
        else value
        for name, value in body.items()
        if value is not None
    }


@dataclass(frozen=True, slots=True)
class StatusEvent:
    """The status, at connect and each time it changes."""

    EVENT: ClassVar[str] = "status"
    data: Status


@dataclass(frozen=True, slots=True)
class ProfilesEvent:
    """The profiles, at connect and each time they change."""

    EVENT: ClassVar[str] = "profiles"
    data: Profiles


type Event = StatusEvent | ProfilesEvent


def decode_event(event: str, data: str) -> Event | None:
    """Decode an event of the stream, or None for one this version does not know."""
    if event == StatusEvent.EVENT:
        return StatusEvent(decode(Status, json.loads(data)))
    if event == ProfilesEvent.EVENT:
        return ProfilesEvent(decode(Profiles, json.loads(data)))
    return None


class Operations(ABC):
    """The endpoints, whose requests a subclass sends."""

    @abstractmethod
    async def _request[T](
        self,
        method: str,
        path: str,
        decode: Callable[[Any], T],
        *,
        errors: frozenset[int],
        json: dict[str, Any] | None = None,
    ) -> T:
        """Send a request and decode the answer. An error code in errors raises."""

    @abstractmethod
    def _stream(
        self,
        path: str,
        decode: Callable[[str, str], Event | None],
        *,
        errors: frozenset[int],
    ) -> AsyncIterator[Event]:
        """Open an event stream and yield its decoded events."""

    async def get_info(self) -> Info:
        """Which machine this is."""
        return await self._request(
            "GET",
            "/api/v1/info",
            lambda data: decode(Info, data),
            errors=frozenset([401]),
        )

    async def get_status(self) -> Status:
        """What the machine is doing."""
        return await self._request(
            "GET",
            "/api/v1/status",
            lambda data: decode(Status, data),
            errors=frozenset([401]),
        )

    def get_events(self) -> AsyncIterator[Event]:
        """The status and the profiles, whenever they change."""
        return self._stream("/api/v1/events", decode_event, errors=frozenset([401]))

    async def post_action(
        self, action: Action, data: CupTraySetting | ProfileSetting | None = None
    ) -> Status:
        """Change the machine's state."""
        return await self._request(
            "POST",
            "/api/v1/action",
            lambda data: decode(Status, data),
            errors=frozenset([400, 401, 404, 409]),
            json=_json(
                {
                    "action": action,
                    "data": data,
                }
            ),
        )

    async def get_profiles(self) -> Profiles:
        """Every brew profile, and the active one."""
        return await self._request(
            "GET",
            "/api/v1/profiles",
            lambda data: decode(Profiles, data),
            errors=frozenset([401]),
        )

    async def select_profile(self, active: ProfileId) -> Profiles:
        """Select a profile to be the active one."""
        return await self._request(
            "POST",
            "/api/v1/profiles",
            lambda data: decode(Profiles, data),
            errors=frozenset([400, 401, 404, 409]),
            json=_json(
                {
                    "active": active,
                }
            ),
        )
