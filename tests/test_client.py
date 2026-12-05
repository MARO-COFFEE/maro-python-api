"""Tests of the requests: endpoints, errors, pinning and sessions."""

from __future__ import annotations

import aiohttp
import pytest

from maro_api import (
    Action,
    MaroAuthError,
    MaroBadRequestError,
    MaroBusyError,
    MaroCertificateError,
    MaroClient,
    MaroConnectionError,
    MaroNotFoundError,
    MaroResponseError,
    MaroUnreachableError,
    Mode,
    Status1,
)

from .certs import ServerCertificate, create_server_certificate
from .fake_maro import TOKEN, FakeMaro


async def test_get_status(client: MaroClient, maro: FakeMaro) -> None:
    status = await client.get_status()
    assert status.status is Status1.SLEEPING
    assert maro.requests == [("GET", "/api/status", f"Bearer {TOKEN}")]


async def test_post_action(client: MaroClient, maro: FakeMaro) -> None:
    status = await client.post_action(Action.PREHEAT)
    assert status.status is Status1.PREHEATING
    assert maro.status == "preheating"


async def test_get_profiles(client: MaroClient) -> None:
    profiles = await client.get_profiles()
    assert profiles.active == "1/2/3"
    assert [p.id for p in profiles.profiles] == ["1/2/3", "1/4/5"]
    assert profiles.profiles[1].mode is Mode.EXTREME
    assert profiles.profiles[0].roaster == "Kaffeerösterei"


async def test_select_profile(client: MaroClient, maro: FakeMaro) -> None:
    profiles = await client.select_profile("1/4/5")
    assert profiles.active == "1/4/5"
    assert maro.active == "1/4/5"


async def test_no_active_profile(client: MaroClient, maro: FakeMaro) -> None:
    maro.active = None
    assert (await client.get_profiles()).active is None


async def test_unknown_status_is_kept(client: MaroClient, maro: FakeMaro) -> None:
    maro.status = "descaling"
    status = await client.get_status()
    assert status.status == "descaling"
    assert isinstance(status.status, Status1)
    assert status.status not in list(Status1)


async def test_wrong_token(maro: FakeMaro, certificate: ServerCertificate) -> None:
    async with MaroClient(
        "127.0.0.1", "wrong", fingerprint=certificate.fingerprint, port=maro.port
    ) as client:
        with pytest.raises(MaroAuthError) as err:
            await client.get_status()
    assert err.value.status == 401


async def test_busy(client: MaroClient, maro: FakeMaro) -> None:
    maro.status = "brewing"
    with pytest.raises(MaroBusyError):
        await client.post_action(Action.SLEEP)
    with pytest.raises(MaroBusyError):
        await client.select_profile("1/4/5")


async def test_profile_not_found(client: MaroClient) -> None:
    with pytest.raises(MaroNotFoundError):
        await client.select_profile("9/9/9")


async def test_bad_request(client: MaroClient) -> None:
    with pytest.raises(MaroBadRequestError):
        await client.post_action("descale")


@pytest.mark.parametrize(
    ("status", "error"),
    [(404, MaroResponseError), (409, MaroResponseError), (500, MaroResponseError)],
)
async def test_undocumented_status(
    client: MaroClient, maro: FakeMaro, status: int, error: type[Exception]
) -> None:
    maro.answers["/api/status"] = (status, "nope")
    with pytest.raises(error) as err:
        await client.get_status()
    assert type(err.value) is MaroResponseError
    assert err.value.status == status


@pytest.mark.parametrize("body", ["not json", '{"status": 5}', "{}"])
async def test_invalid_answer(client: MaroClient, maro: FakeMaro, body: str) -> None:
    maro.answers["/api/status"] = (200, body)
    with pytest.raises(MaroConnectionError):
        await client.get_status()


async def test_other_certificate(maro: FakeMaro) -> None:
    other = create_server_certificate()
    async with MaroClient(
        "127.0.0.1", TOKEN, fingerprint=other.fingerprint, port=maro.port
    ) as client:
        with pytest.raises(MaroCertificateError):
            await client.get_status()
    assert maro.requests == []


async def test_builtin_certificate_rejects_fake(maro: FakeMaro) -> None:
    async with MaroClient("127.0.0.1", TOKEN, port=maro.port) as client:
        with pytest.raises(MaroCertificateError):
            await client.get_status()


async def test_unreachable(client: MaroClient, maro: FakeMaro) -> None:
    await maro.stop()
    with pytest.raises(MaroUnreachableError):
        await client.get_status()


async def test_injected_session_stays_open(
    maro: FakeMaro, certificate: ServerCertificate
) -> None:
    async with aiohttp.ClientSession() as session:
        async with MaroClient(
            "127.0.0.1",
            TOKEN,
            session=session,
            fingerprint=certificate.fingerprint,
            port=maro.port,
        ) as client:
            await client.get_status()
        assert not session.closed


async def test_owned_session_is_closed(
    maro: FakeMaro, certificate: ServerCertificate
) -> None:
    client = MaroClient(
        "127.0.0.1", TOKEN, fingerprint=certificate.fingerprint, port=maro.port
    )
    await client.get_status()
    session = client._session
    assert session is not None
    await client.close()
    assert session.closed
