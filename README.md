# MARO Model 1 Python API

> [!WARNING]
> **Community project, use at your own risk.**
>
> MARO Coffee Engineering GmbH is only offering the central hosting spot, but it is maintained privately by @mimoja and @zaunei.
>
> It remotely controls the heating of the machine and changes its brew profile.
> It is provided "as is", without warranty of any kind.
> The authors are not liable for any damage to your machine, your home or anything else.

```sh
uv pip install maro-api
```

```python
import asyncio

from maro_api import Action, CupTraySetting, MaroClient, ProfileSetting


async def main():
    async with MaroClient("192.168.1.50", "your API token") as machine:
        print(await machine.get_status())
        await machine.post_action(Action.PREHEAT)
        await machine.post_action(Action.SET_CUP_TRAY, CupTraySetting(45))

        profiles = await machine.get_profiles()
        first, last = profiles.profiles[0].id, profiles.profiles[-1].id
        await machine.select_profile(last)
        await machine.post_action(Action.SET_PROFILE, ProfileSetting(first))

        await machine.post_action(Action.SLEEP)

        async for event in machine.listen():
            print(event)


asyncio.run(main())
```

See a full example [here](scripts/example.py). Run as `MARO_TOKEN=<token> uv run python scripts/example.py <host>`

Machines announce the API over mDNS as `_maro._tcp` on port 443. The service is named after the machine's ID, and its TXT record `model=mm1` marks a Model 1

`await async_discover()` lists them

Regenerate from the API: run `uv run python scripts/generate.py`
