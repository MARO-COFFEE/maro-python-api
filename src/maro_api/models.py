"""Models of the MARO REST API, generated from spec/openapi.yaml."""

from __future__ import annotations

from dataclasses import dataclass

from ._enum import OpenStrEnum


class MachineStatus(OpenStrEnum):
    """
    What the machine is doing.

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
    - `panic`: a fault stopped the machine, which needs a restart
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


class UpdateState(OpenStrEnum):
    """
    Where a newer version is.

    - `downloading`: found, and being downloaded
    - `ready`: downloaded, and installed once the user agrees on the machine
    - `installing`: being installed, and the app or the machine restarts with it

    """

    DOWNLOADING = "downloading"
    READY = "ready"
    INSTALLING = "installing"


class Model(OpenStrEnum):
    """
    The machine's model: `mm1`, Model 1
    """

    MM1 = "mm1"


class Action(OpenStrEnum):
    """
    `preheat`: wake the machine, which heats up. `sleep`: send it to sleep
    """

    PREHEAT = "preheat"
    SLEEP = "sleep"


class ProfileMode(OpenStrEnum):
    """
    The UI mode a profile belongs to
    """

    EXPLORER = "explorer"
    EXPERT = "expert"
    EXTREME = "extreme"


type ProfileId = str
"""
`roaster/coffee/profile`, the three diary IDs
"""


@dataclass(frozen=True, slots=True)
class Info:
    """
    Which machine this is
    """

    id: str
    """
    The machine's ID, also its mDNS service's name (`_maro._tcp`)
    """
    model: Model
    app_version: str
    """
    Empty until the backend reported it
    """
    os_version: str
    """
    Empty until the backend reported it
    """
    api_version: int
    """
    The newest API version the machine serves: `1` for `/api/v1`
    """


@dataclass(frozen=True, slots=True)
class Status:
    """
    What the machine is doing
    """

    status: MachineStatus
    update: UpdateState | None
    """
    A newer app or OS version on its way in, or null without one
    """


@dataclass(frozen=True, slots=True)
class ActionRequest:
    """
    What to do
    """

    action: Action


@dataclass(frozen=True, slots=True)
class ProfileSelection:
    """
    The profile to make the active one
    """

    active: ProfileId


@dataclass(frozen=True, slots=True)
class Profile:
    """
    A brew profile of the diary, of a coffee of a roaster
    """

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
    mode: ProfileMode


@dataclass(frozen=True, slots=True)
class Profiles:
    """
    Every brew profile, and the active one
    """

    active: ProfileId | None
    """
    The active profile, or null when none is
    """
    profiles: list[Profile]
