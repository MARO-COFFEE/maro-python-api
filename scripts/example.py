from __future__ import annotations

import asyncio
import contextlib
import os
import sys

from maro_api import Action, MaroClient


async def main(host: str, token: str) -> None:
    async with MaroClient(host, token) as client:
        print("info:", await client.get_info())
        print("status:", await client.get_status())
        profiles = await client.get_profiles()
        print(f"profiles: {len(profiles.profiles)}, active {profiles.active}")

        print("preheat:", await client.post_action(Action.PREHEAT))

        # to another profile and back
        start = profiles.active or profiles.profiles[0].id
        other = next((p.id for p in profiles.profiles if p.id != start), start)
        print("select_profile:", (await client.select_profile(other)).active)
        print("select_profile:", (await client.select_profile(start)).active)

        print("sleep:", await client.post_action(Action.SLEEP))

        async for item in client.listen():
            print("event:", item)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main(sys.argv[1], os.environ["MARO_TOKEN"]))
