from __future__ import annotations

import asyncio
import contextlib
import os
import sys

from maro_api import Action, CupTraySetting, MaroClient, ProfileSetting


async def main(host: str, token: str) -> None:
    async with MaroClient(host, token) as client:
        print("info:", await client.get_info())
        print("status:", await client.get_status())
        profiles = await client.get_profiles()
        print(f"profiles: {len(profiles.profiles)}, active {profiles.active}")

        print("preheat:", await client.post_action(Action.PREHEAT))
        tray = CupTraySetting(45)
        print("cup tray:", await client.post_action(Action.SET_CUP_TRAY, tray))

        # to another profile over /profiles, and back with the set_profile action
        start = profiles.active or profiles.profiles[0].id
        other = next((p.id for p in profiles.profiles if p.id != start), start)
        print("select_profile:", (await client.select_profile(other)).active)
        back = await client.post_action(Action.SET_PROFILE, ProfileSetting(start))
        print("set_profile:", back.machine.active_profile if back.machine else None)

        print("sleep:", await client.post_action(Action.SLEEP))

        async for item in client.listen():
            print("event:", item)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main(sys.argv[1], os.environ["MARO_TOKEN"]))
