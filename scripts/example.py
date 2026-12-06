from __future__ import annotations

import asyncio
import contextlib
import os
import sys

from maro_api import MaroClient


async def main(host: str, token: str) -> None:
    async with MaroClient(host, token) as client:
        print("info:", await client.get_info())
        print("status:", await client.get_status())
        profiles = await client.get_profiles()
        print(f"profiles: {len(profiles.profiles)}, active {profiles.active}")

        async for item in client.listen():
            print("event:", item)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main(sys.argv[1], os.environ["MARO_TOKEN"]))
