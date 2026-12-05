# MARO Model 1 Python API

> [!WARNING]
> **Community project, use at your own risk.**
>
> MARO Coffee Engineering GmbH is only offering the central hosting spot, but it is maintained privately by @mimoja and @zaunei.
>
> It remotely controls the heating of the machine and changes its brew profile.
> It is provided "as is", without warranty of any kind.
> The authors are not liable for any damage to your machine, your home or anything else.

```python
import asyncio

from maro_api import Action, MaroClient


async def main():
    async with MaroClient("192.168.1.50", "your API token") as machine:
        print(await machine.get_status())
        await machine.post_action(Action.PREHEAT)


asyncio.run(main())
```

See a full example [here](scripts/example.py). Run as `MARO_TOKEN=<token> uv run python scripts/example.py <host>`

Regenerate from the API: run `uv run python scripts/generate.py`
