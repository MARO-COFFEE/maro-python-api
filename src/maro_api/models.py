"""Models of the MARO REST API, generated from spec/openapi.yaml."""

from __future__ import annotations

from dataclasses import dataclass

from ._enum import OpenStrEnum


@dataclass(frozen=True, slots=True)
class Heater:
    """
    The machine's heaters
    """

    cup_tray_target: float | None
    """
    Cup tray target temperature in °C, `0` when switched off. `null` while the machine cannot heat it:
    asleep (Eco Mode), circulating, brewing or steaming.

    """
    preheat_percent: int | None
    """
    Preheating progress: `0` to `100`. `null` while it does not heat up
    """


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


@dataclass(frozen=True, slots=True)
class CupTraySetting:
    """
    The cup tray's new temperature
    """

    temperature: float
    """
    In °C, rounded to whole degrees. `30` and below switch it off
    """


class Action(OpenStrEnum):
    """
    - `preheat`: wake the machine, which heats up
    - `sleep`: send it to sleep
    - `set_cup_tray`: set the cup tray to `data.temperature`
    - `set_profile`: make `data.profile_id` the active profile

    """

    PREHEAT = "preheat"
    SLEEP = "sleep"
    SET_CUP_TRAY = "set_cup_tray"
    SET_PROFILE = "set_profile"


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
class Machine:
    """
    The machine's state in regards to brewing
    """

    heater: Heater
    active_profile: ProfileId | None
    """
    The currently selected profile, as in `GET /api/v1/profiles`. `null` without one
    """


@dataclass(frozen=True, slots=True)
class ProfileSetting:
    """
    The profile to select
    """

    profile_id: ProfileId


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
class Status:
    """
    What the machine is doing
    """

    status: MachineStatus
    update: UpdateState | None
    """
    A newer app or OS version on its way in, or null without one
    """
    machine: Machine | None = None


@dataclass(frozen=True, slots=True)
class ActionRequest:
    """
    What to do, and the action's parameters in `data`
    """

    action: Action
    data: CupTraySetting | ProfileSetting | None = None
    """
    The action's payload
    """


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
