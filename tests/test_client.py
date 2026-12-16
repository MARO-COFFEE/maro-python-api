"""Tests of the requests: endpoints, errors, certificates and sessions."""

from __future__ import annotations

import ssl

import aiohttp
import pytest

from maro_api import (
    ROOT_CA,
    Action,
    CupTraySetting,
    MachineStatus,
    MaroAuthError,
    MaroBadRequestError,
    MaroBusyError,
    MaroCertificateError,
    MaroClient,
    MaroConnectionError,
    MaroNotFoundError,
    MaroResponseError,
    MaroUnreachableError,
    Model,
    ProfileMode,
    ProfileSetting,
    UpdateState,
)
from maro_api.client import _client_ssl_context

from .certs import ServerCertificate, create_server_certificate
from .fake_maro import TOKEN, FakeMaro, serve


async def test_get_info(client: MaroClient, maro: FakeMaro) -> None:
    info = await client.get_info()
    assert info.id == "MM1-EG-0-0001"
    assert info.model is Model.MM1
    assert info.api_version == 1
    assert maro.requests == [("GET", "/api/v1/info", f"Bearer {TOKEN}")]


async def test_get_status(client: MaroClient, maro: FakeMaro) -> None:
    status = await client.get_status()
    assert status.status is MachineStatus.SLEEPING
    assert status.update is None

    assert status.machine is not None
    assert status.machine.heater.cup_tray_target is None
    assert status.machine.heater.preheat_percent is None
    assert status.machine.active_profile == "1/2/3"

    maro.update = "ready"
    assert (await client.get_status()).update is UpdateState.READY


async def test_status_without_machine(client: MaroClient, maro: FakeMaro) -> None:
    maro.machine = False
    assert (await client.get_status()).machine is None


async def test_post_action(client: MaroClient, maro: FakeMaro) -> None:
    status = await client.post_action(Action.PREHEAT)
    assert status.status is MachineStatus.PREHEATING
    assert maro.status == "preheating"
    assert status.machine is not None
    assert status.machine.heater.cup_tray_target == 45
    assert status.machine.heater.preheat_percent == 40


async def test_post_action_with_data(client: MaroClient, maro: FakeMaro) -> None:
    status = await client.post_action(Action.SET_CUP_TRAY, CupTraySetting(35.6))
    assert maro.cup_tray == 36
    status = await client.post_action(Action.SET_PROFILE, ProfileSetting("1/4/5"))
    assert status.machine is not None
    assert status.machine.active_profile == "1/4/5"


async def test_get_profiles(client: MaroClient) -> None:
    profiles = await client.get_profiles()
    assert profiles.active == "1/2/3"
    assert [p.id for p in profiles.profiles] == ["1/2/3", "1/4/5"]
    assert profiles.profiles[1].mode is ProfileMode.EXTREME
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
    assert isinstance(status.status, MachineStatus)
    assert status.status not in list(MachineStatus)


async def test_wrong_token(maro: FakeMaro, certificate: ServerCertificate) -> None:
    async with MaroClient(
        "127.0.0.1", "wrong", ca_cert=certificate.ca_pem, port=maro.port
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
    with pytest.raises(MaroBusyError):
        await client.post_action(Action.SET_PROFILE, ProfileSetting("1/4/5"))


async def test_profile_not_found(client: MaroClient) -> None:
    with pytest.raises(MaroNotFoundError):
        await client.select_profile("9/9/9")
    with pytest.raises(MaroNotFoundError):
        await client.post_action(Action.SET_PROFILE, ProfileSetting("9/9/9"))


async def test_bad_request(client: MaroClient) -> None:
    with pytest.raises(MaroBadRequestError):
        await client.post_action("descale")  # type: ignore[arg-type]
    with pytest.raises(MaroBadRequestError):
        await client.post_action(Action.SET_CUP_TRAY)
    with pytest.raises(MaroBadRequestError):
        await client.post_action(Action.SET_CUP_TRAY, CupTraySetting(60))


@pytest.mark.parametrize(
    ("status", "error"),
    [(404, MaroResponseError), (409, MaroResponseError), (500, MaroResponseError)],
)
async def test_undocumented_status(
    client: MaroClient, maro: FakeMaro, status: int, error: type[Exception]
) -> None:
    maro.answers["/api/v1/info"] = (status, "nope")
    with pytest.raises(error) as err:
        await client.get_info()
    assert type(err.value) is MaroResponseError
    assert err.value.status == status


async def test_redirect_is_not_followed(client: MaroClient, maro: FakeMaro) -> None:
    maro.answers.clear()
    async with aiohttp.ClientSession() as session:
        legacy = MaroClient(
            "127.0.0.1",
            TOKEN,
            session=session,
            ca_cert=client.ca_cert,
            port=maro.port,
        )
        with pytest.raises(MaroResponseError) as err:
            await legacy._request(
                "GET", "/api/status", lambda data: data, errors=frozenset({401})
            )
    assert err.value.status == 308
    assert [path for _, path, _ in maro.requests] == ["/api/status"]


@pytest.mark.parametrize("body", ["not json", '{"status": 5}', "{}"])
async def test_invalid_answer(client: MaroClient, maro: FakeMaro, body: str) -> None:
    maro.answers["/api/v1/status"] = (200, body)
    with pytest.raises(MaroConnectionError):
        await client.get_status()


async def test_other_certificate(maro: FakeMaro) -> None:
    other = create_server_certificate()
    async with MaroClient(
        "127.0.0.1", TOKEN, ca_cert=other.ca_pem, port=maro.port
    ) as client:
        with pytest.raises(MaroCertificateError):
            await client.get_status()
    assert maro.requests == []


async def test_builtin_certificate_rejects_fake(maro: FakeMaro) -> None:
    async with MaroClient("127.0.0.1", TOKEN, port=maro.port) as client:
        with pytest.raises(MaroCertificateError):
            await client.get_status()


async def test_wrong_hostname_rejected() -> None:
    # The certificate still names 127.0.0.1, but the client checks for maro-api.
    wrong_host_cert = create_server_certificate(dns_names=("other.local",))
    async with serve(wrong_host_cert) as fake:
        async with MaroClient(
            "127.0.0.1", TOKEN, ca_cert=wrong_host_cert.ca_pem, port=fake.port
        ) as client:
            with pytest.raises(MaroCertificateError):
                await client.get_status()
        assert fake.requests == []


async def test_expired_certificate_rejected() -> None:
    expired_cert = create_server_certificate(not_before_days=-10, valid_days=-1)
    async with serve(expired_cert) as fake:
        async with MaroClient(
            "127.0.0.1", TOKEN, ca_cert=expired_cert.ca_pem, port=fake.port
        ) as client:
            with pytest.raises(MaroCertificateError):
                await client.get_status()
        assert fake.requests == []


@pytest.mark.parametrize("ca_cert", ["", "   ", "not a pem", "ä", "\x00"])
def test_invalid_ca_cert_rejected(ca_cert: str) -> None:
    with pytest.raises(MaroCertificateError):
        MaroClient("127.0.0.1", TOKEN, ca_cert=ca_cert)


def test_ssl_context_matches_default_context() -> None:
    expected = ssl.create_default_context(cadata=ROOT_CA)
    expected.minimum_version = ssl.TLSVersion.TLSv1_3
    actual = _client_ssl_context(ROOT_CA)

    assert actual.minimum_version == ssl.TLSVersion.TLSv1_3
    for attr in (
        "protocol",
        "verify_mode",
        "check_hostname",
        "verify_flags",
        "options",
        "minimum_version",
        "maximum_version",
        "hostname_checks_common_name",
    ):
        assert getattr(actual, attr) == getattr(expected, attr), attr
    assert actual.get_ca_certs() == expected.get_ca_certs()


async def test_leaf_certificate_trusted(
    maro: FakeMaro, certificate: ServerCertificate
) -> None:
    async with MaroClient(
        "127.0.0.1", TOKEN, ca_cert=certificate.cert_pem, port=maro.port
    ) as client:
        status = await client.get_status()
    assert status.status is MachineStatus.SLEEPING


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
            ca_cert=certificate.ca_pem,
            port=maro.port,
        ) as client:
            await client.get_status()
        assert not session.closed


async def test_owned_session_is_closed(
    maro: FakeMaro, certificate: ServerCertificate
) -> None:
    client = MaroClient("127.0.0.1", TOKEN, ca_cert=certificate.ca_pem, port=maro.port)
    await client.get_status()
    session = client._session
    assert session is not None
    await client.close()
    assert session.closed


async def test_closed_client_opens_no_new_session(client: MaroClient) -> None:
    await client.get_status()
    await client.close()
    with pytest.raises(MaroConnectionError, match="closed"):
        await client.get_status()
    assert client._session is None
    await client.close()
