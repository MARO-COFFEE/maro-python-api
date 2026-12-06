"""Endpoints of the MARO REST API, generated from spec/openapi.yaml."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

from mashumaro.codecs.basic import BasicDecoder

from .models import Action, Info, ProfileId, Profiles, Status

_decoders: dict[type[Any], BasicDecoder[Any]] = {}


def decode[T](model: type[T], data: Any) -> T:
    """Decode a model from the JSON the API sent."""
    if model not in _decoders:
        _decoders[model] = BasicDecoder(model)
    decoded: T = _decoders[model].decode(data)
    return decoded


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

    async def post_action(self, action: Action) -> Status:
        """Wake the machine or send it to sleep."""
        return await self._request(
            "POST",
            "/api/v1/action",
            lambda data: decode(Status, data),
            errors=frozenset([400, 401, 409]),
            json={
                "action": action,
            },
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
            json={
                "active": active,
            },
        )
