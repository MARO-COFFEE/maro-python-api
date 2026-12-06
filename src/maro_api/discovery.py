from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from ipaddress import ip_address

from zeroconf import IPVersion, ServiceStateChange, Zeroconf
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo, AsyncZeroconf

from .models import Model

SERVICE_TYPE = "_maro._tcp.local."


@dataclass(frozen=True, slots=True)
class DiscoveredMachine:
    id: str
    model: Model
    host: str
    port: int


def parse_service(
    name: str, properties: Mapping[str, str | None], host: str, port: int
) -> DiscoveredMachine | None:
    suffix = f".{SERVICE_TYPE}"
    if not name.endswith(suffix) or not (model := properties.get("model")):
        return None
    return DiscoveredMachine(name.removesuffix(suffix), Model(model), host, port)


async def async_discover(
    zeroconf: AsyncZeroconf | None = None, duration: float = 3.0
) -> list[DiscoveredMachine]:
    aiozc = zeroconf or AsyncZeroconf()
    names: set[str] = set()

    def on_change(
        zeroconf: Zeroconf,
        service_type: str,
        name: str,
        state_change: ServiceStateChange,
    ) -> None:
        if state_change is not ServiceStateChange.Removed:
            names.add(name)

    try:
        browser = AsyncServiceBrowser(
            aiozc.zeroconf, SERVICE_TYPE, handlers=[on_change]
        )
        try:
            await asyncio.sleep(duration)
        finally:
            await browser.async_cancel()
        infos = [AsyncServiceInfo(SERVICE_TYPE, name) for name in sorted(names)]
        await asyncio.gather(
            *(info.async_request(aiozc.zeroconf, duration * 1000) for info in infos)
        )
    finally:
        if zeroconf is None:
            await aiozc.async_close()

    machines = []
    for info in infos:
        addresses = info.parsed_addresses(IPVersion.V4Only)
        addresses += info.parsed_addresses(IPVersion.V6Only)
        host = next((a for a in addresses if not ip_address(a).is_link_local), None)
        if host is None or info.port is None:
            continue
        if machine := parse_service(
            info.name, info.decoded_properties, host, info.port
        ):
            machines.append(machine)
    return machines
