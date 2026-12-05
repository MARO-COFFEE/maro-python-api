"""Models of the MARO REST API, generated from spec/openapi.yaml."""

from __future__ import annotations

from dataclasses import dataclass

from ._enum import OpenStrEnum


class Status1(OpenStrEnum):
    """
    - `sleeping`: asleep (standby), whatever else holds
    - `starting`: the backend is starting up
    - `idle`: awake and ready
    - `circulating`: heating the brew path ahead of a shot
    - `brewing`, `cleaning`, `hotwater`, `steaming`: running that program
    - `cooling`: cooling down after steam
    - `flushing`: the system flush (after start or a refill)
    - `water_empty`: the water tank is empty
    - `water_full`: refilled, waiting for the user's confirmation
    - `preheating`: the screen is locked, heating up for the selected recipe
    - `preheated`: the screen is locked, at temperature
    - `panic`: a fault stopped the machine; it needs a restart
    - `shutting_down`: shutting down
    - `service`: in service mode

    """

    SLEEPING = "sleeping"
    STARTING = "starting"
    IDLE = "idle"
    CIRCULATING = "circulating"
    BREWING = "brewing"
    CLEANING = "cleaning"
    HOTWATER = "hotwater"
    STEAMING = "steaming"
    COOLING = "cooling"
    FLUSHING = "flushing"
    WATER_EMPTY = "water_empty"
    WATER_FULL = "water_full"
    PREHEATING = "preheating"
    PREHEATED = "preheated"
    PANIC = "panic"
    SHUTTING_DOWN = "shutting_down"
    SERVICE = "service"


@dataclass(frozen=True, slots=True)
class Status:
    status: Status1
    """
    - `sleeping`: asleep (standby), whatever else holds
    - `starting`: the backend is starting up
    - `idle`: awake and ready
    - `circulating`: heating the brew path ahead of a shot
    - `brewing`, `cleaning`, `hotwater`, `steaming`: running that program
    - `cooling`: cooling down after steam
    - `flushing`: the system flush (after start or a refill)
    - `water_empty`: the water tank is empty
    - `water_full`: refilled, waiting for the user's confirmation
    - `preheating`: the screen is locked, heating up for the selected recipe
    - `preheated`: the screen is locked, at temperature
    - `panic`: a fault stopped the machine; it needs a restart
    - `shutting_down`: shutting down
    - `service`: in service mode

    """


class Action(OpenStrEnum):
    PREHEAT = "preheat"
    SLEEP = "sleep"


@dataclass(frozen=True, slots=True)
class ActionRequest:
    action: Action


class Mode(OpenStrEnum):
    """
    The UI mode it belongs to
    """

    EXPLORER = "explorer"
    EXPERT = "expert"
    EXTREME = "extreme"


type ProfileId = str
"""
`roaster/coffee/profile`, the three diary IDs
"""


@dataclass(frozen=True, slots=True)
class ProfileSelection:
    active: ProfileId


@dataclass(frozen=True, slots=True)
class Profile:
    id: ProfileId
    name: str
    coffee: str
    """
    The coffee it brews
    """
    roaster: str
    """
    The coffee's roaster
    """
    mode: Mode
    """
    The UI mode it belongs to
    """


@dataclass(frozen=True, slots=True)
class Profiles:
    active: ProfileId | None
    """
    The active profile; null when none is
    """
    profiles: list[Profile]
