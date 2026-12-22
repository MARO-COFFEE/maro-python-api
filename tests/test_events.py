"""Tests of the event stream and of listen()'s reconnects."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

import aiohttp
import pytest

from maro_api import (
    Connected,
    Disconnected,
    MachineStatus,
    MaroAuthError,
    MaroCertificateError,
    MaroClient,
    MaroConnectionError,
    MaroResponseError,
    MaroUnreachableError,
    ProfilesEvent,
    StatusEvent,
)

from .certs import ServerCertificate, create_server_certificate
from .fake_maro import TOKEN, FakeMaro, serve


async def _next[T](iterator: AsyncIterator[T]) -> T:
    return await asyncio.wait_for(anext(iterator), 5)


async def test_snapshot_then_changes(client: MaroClient, maro: FakeMaro) -> None:
    events = client.get_events()
    first = await _next(events)
    assert isinstance(first, StatusEvent)
    assert first.data.status is MachineStatus.SLEEPING
    second = await _next(events)
    assert isinstance(second, ProfilesEvent)
    assert second.data.active == "1/2/3"

    maro.push_status("preheating")
    third = await _next(events)
    assert isinstance(third, StatusEvent)
    assert third.data.status is MachineStatus.PREHEATING
    await events.aclose()  # type: ignore[attr-defined]


async def test_unknown_events_and_comments_skipped(
    client: MaroClient, maro: FakeMaro
) -> None:
    events = client.get_events()
    await _next(events)
    await _next(events)
    maro.send(b": a comment\n\nevent: temperature\ndata: {}\n\n")
    maro.push_status("idle")
    event = await _next(events)
    assert isinstance(event, StatusEvent)
    assert event.data.status is MachineStatus.IDLE
    await events.aclose()  # type: ignore[attr-defined]


async def test_stream_ends_when_machine_closes(
    client: MaroClient, maro: FakeMaro
) -> None:
    received = []

    async def read() -> None:
        async for event in client.get_events():
            received.append(event)
            if len(received) == 2:
                maro.close_streams()

    await asyncio.wait_for(read(), 5)
    assert len(received) == 2


async def test_silence_times_out(client: MaroClient, maro: FakeMaro) -> None:
    events = client.get_events()
    await _next(events)
    await _next(events)
    # Nothing within the client's 1 s read timeout.
    with pytest.raises(MaroUnreachableError):
        await _next(events)


async def test_resent_status_keeps_the_stream(
    client: MaroClient, maro: FakeMaro
) -> None:
    events = client.get_events()
    await _next(events)
    await _next(events)
    # Resent every 0.4 s, well within the client's 1 s read timeout, for 2 s.
    for _ in range(5):
        await asyncio.sleep(0.4)
        maro.push_status(maro.status)
        event = await _next(events)
        assert isinstance(event, StatusEvent)
        assert event.data.status is MachineStatus.SLEEPING
    await events.aclose()  # type: ignore[attr-defined]


async def test_wrong_token(maro: FakeMaro, certificate: ServerCertificate) -> None:
    async with MaroClient(
        "127.0.0.1", "wrong", ca_cert=certificate.ca_pem, port=maro.port
    ) as client:
        with pytest.raises(MaroAuthError):
            await _next(client.get_events())


def _listen(client: MaroClient) -> AsyncIterator[Any]:
    return client.listen(min_delay=0.01, max_delay=0.05)


async def test_listen_reconnects(client: MaroClient, maro: FakeMaro) -> None:
    events = _listen(client)
    assert isinstance(await _next(events), Connected)
    assert isinstance(await _next(events), StatusEvent)
    assert isinstance(await _next(events), ProfilesEvent)

    maro.close_streams()
    disconnected = await _next(events)
    assert isinstance(disconnected, Disconnected)
    assert disconnected.error is None
    assert isinstance(await _next(events), Connected)
    assert isinstance(await _next(events), StatusEvent)
    assert maro.streams_opened == 2
    await events.aclose()  # type: ignore[attr-defined]


async def test_listen_survives_a_switched_off_machine(
    client: MaroClient, maro: FakeMaro
) -> None:
    events = _listen(client)
    await _next(events)
    await _next(events)
    await _next(events)

    await maro.stop()
    disconnected = await _next(events)
    assert isinstance(disconnected, Disconnected)
    await asyncio.sleep(0.2)  # several failed attempts, reported once

    await maro.start()
    assert isinstance(await _next(events), Connected)
    assert isinstance(await _next(events), StatusEvent)
    await events.aclose()  # type: ignore[attr-defined]


async def test_listen_survives_a_long_outage(
    client: MaroClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 2.0**1024 does not fit into a float, so the backoff must not get there.
    get_events = client.get_events
    attempts = 0

    async def fail_often() -> AsyncIterator[Any]:
        nonlocal attempts
        attempts += 1
        if attempts <= 1100:
            raise MaroUnreachableError("switched off")
        async for event in get_events():
            yield event

    monkeypatch.setattr(client, "get_events", fail_often)
    events = client.listen(min_delay=1e-6, max_delay=1e-5)
    assert isinstance(await _next(events), Disconnected)
    assert isinstance(await _next(events), Connected)
    assert isinstance(await _next(events), StatusEvent)
    await events.aclose()  # type: ignore[attr-defined]


async def test_listen_reports_a_machine_down_from_the_start(
    client: MaroClient, maro: FakeMaro
) -> None:
    await maro.stop()
    events = _listen(client)
    disconnected = await _next(events)
    assert isinstance(disconnected, Disconnected)
    assert isinstance(disconnected.error, MaroUnreachableError)
    await events.aclose()  # type: ignore[attr-defined]


async def test_listen_gives_up_on_a_rejected_token(
    maro: FakeMaro, certificate: ServerCertificate
) -> None:
    async with MaroClient(
        "127.0.0.1", "wrong", ca_cert=certificate.ca_pem, port=maro.port
    ) as client:
        with pytest.raises(MaroAuthError):
            await _next(_listen(client))


async def test_listen_gives_up_on_untrusted_certificate(maro: FakeMaro) -> None:
    other = create_server_certificate()
    async with MaroClient(
        "127.0.0.1", TOKEN, ca_cert=other.ca_pem, port=maro.port
    ) as client:
        with pytest.raises(MaroCertificateError):
            await _next(_listen(client))


async def test_stream_checks_server_hostname() -> None:
    # The certificate still names 127.0.0.1, but the client checks for maro-api.
    wrong_host_cert = create_server_certificate(dns_names=("other.local",))
    async with (
        serve(wrong_host_cert) as fake,
        MaroClient(
            "127.0.0.1", TOKEN, ca_cert=wrong_host_cert.ca_pem, port=fake.port
        ) as client,
    ):
        with pytest.raises(MaroCertificateError):
            await _next(client.get_events())


async def test_stream_rejects_expired_certificate() -> None:
    expired_cert = create_server_certificate(not_before_days=-10, valid_days=-1)
    async with (
        serve(expired_cert) as fake,
        MaroClient(
            "127.0.0.1", TOKEN, ca_cert=expired_cert.ca_pem, port=fake.port
        ) as client,
    ):
        with pytest.raises(MaroCertificateError):
            await _next(client.get_events())


async def test_listen_gives_up_without_the_endpoint(
    client: MaroClient, maro: FakeMaro
) -> None:
    maro.answers["/api/v1/events"] = (404, "no such path")
    with pytest.raises(MaroResponseError):
        await _next(_listen(client))


async def test_listen_retries_server_errors(client: MaroClient, maro: FakeMaro) -> None:
    maro.answers["/api/v1/events"] = (503, "busy")
    events = _listen(client)
    disconnected = await _next(events)
    assert isinstance(disconnected, Disconnected)
    del maro.answers["/api/v1/events"]
    assert isinstance(await _next(events), Connected)
    await events.aclose()  # type: ignore[attr-defined]


async def _collect(events: AsyncIterator[Any], received: list[Any]) -> None:
    async for event in events:
        received.append(event)


async def test_close_ends_a_waiting_listen(client: MaroClient, maro: FakeMaro) -> None:
    received: list[Any] = []
    task = asyncio.create_task(_collect(_listen(client), received))
    await asyncio.sleep(0.2)
    assert len(received) == 3

    await client.close()
    await asyncio.wait_for(task, 0.5)  # sooner than the 1 s read timeout
    assert len(received) == 3
    assert maro.streams_opened == 1


async def test_close_ends_listen_during_the_backoff(
    client: MaroClient, maro: FakeMaro
) -> None:
    await maro.stop()
    events = client.listen(min_delay=60)
    assert isinstance(await _next(events), Disconnected)
    task = asyncio.create_task(_collect(events, []))
    await asyncio.sleep(0.05)

    await client.close()
    await asyncio.wait_for(task, 0.5)
    assert client._session is None


@pytest.mark.parametrize("received", [1, 4])
async def test_close_drops_the_events_already_received(
    client: MaroClient, maro: FakeMaro, received: int
) -> None:
    # Closed while the caller handles Connected or an event, with more to come.
    events = _listen(client)
    for _ in range(min(received, 3)):
        await _next(events)
    if received > 3:
        maro.send(b'event: status\ndata: {"status": "idle", "update": null}\n\n' * 3)
        await _next(events)

    await client.close()
    rest: list[Any] = []
    await asyncio.wait_for(_collect(events, rest), 0.5)
    assert rest == []


async def test_close_at_disconnected_skips_the_backoff(
    client: MaroClient, maro: FakeMaro
) -> None:
    await maro.stop()
    events = client.listen(min_delay=60)
    assert isinstance(await _next(events), Disconnected)

    await client.close()
    await asyncio.wait_for(_collect(events, []), 0.5)


async def test_close_ends_listen_while_connecting(
    certificate: ServerCertificate,
) -> None:
    async def never_answer(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.read()
        writer.close()

    server = await asyncio.start_server(never_answer, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    client = MaroClient("127.0.0.1", TOKEN, ca_cert=certificate.ca_pem, port=port)
    task = asyncio.create_task(_collect(_listen(client), []))
    await asyncio.sleep(0.1)

    await client.close()
    await asyncio.wait_for(task, 0.5)
    server.close()


async def test_close_fails_a_waiting_get_events(client: MaroClient) -> None:
    task = asyncio.create_task(_collect(client.get_events(), []))
    await asyncio.sleep(0.2)
    await client.close()
    with pytest.raises(MaroConnectionError, match="closed"):
        await asyncio.wait_for(task, 0.5)


async def test_close_ends_listen_but_not_an_injected_session(
    maro: FakeMaro, certificate: ServerCertificate
) -> None:
    async with aiohttp.ClientSession() as session:
        client = MaroClient(
            "127.0.0.1",
            TOKEN,
            session=session,
            ca_cert=certificate.ca_pem,
            port=maro.port,
        )
        task = asyncio.create_task(_collect(_listen(client), []))
        await asyncio.sleep(0.2)
        await client.close()
        await asyncio.wait_for(task, 0.5)
        assert not session.closed


@pytest.mark.parametrize("waiting", [True, False])
async def test_listen_ends_when_an_injected_session_is_closed(
    maro: FakeMaro, certificate: ServerCertificate, waiting: bool
) -> None:
    session = aiohttp.ClientSession()
    client = MaroClient(
        "127.0.0.1",
        TOKEN,
        session=session,
        ca_cert=certificate.ca_pem,
        port=maro.port,
        stream_read_timeout=0.5,
    )
    events = _listen(client)
    for _ in range(3):
        await _next(events)
    task = asyncio.create_task(_collect(events, []))
    if waiting:
        await asyncio.sleep(0.1)
    await session.close()
    # Nobody tells the client, so it notices at the read timeout.
    await asyncio.wait_for(task, 2)


async def test_invalid_event_is_skipped(
    client: MaroClient, maro: FakeMaro, caplog: pytest.LogCaptureFixture
) -> None:
    del maro.profiles[0]["coffee"]
    events = _listen(client)
    assert isinstance(await _next(events), Connected)
    assert isinstance(await _next(events), StatusEvent)

    # In one chunk with a valid event, which must not get lost.
    maro.send(
        b"event: profiles\ndata: not json\n\n"
        b'event: status\ndata: {"status": "panic", "update": null}\n\n'
    )
    event = await _next(events)
    assert isinstance(event, StatusEvent)
    assert event.data.status is MachineStatus.PANIC
    assert maro.streams_opened == 1
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "profiles" in warnings[0].getMessage()
    await events.aclose()  # type: ignore[attr-defined]


async def _delays(
    client: MaroClient, monkeypatch: pytest.MonkeyPatch, lasting: float
) -> list[float]:
    """The backoff's delays while each connection breaks after the given time."""
    delays: list[float] = []
    sleep = asyncio.sleep

    async def break_soon() -> AsyncIterator[Any]:
        yield "event"
        await sleep(lasting)

    async def record(delay: float) -> None:
        delays.append(delay)
        await sleep(0)

    monkeypatch.setattr(client, "get_events", break_soon)
    monkeypatch.setattr("maro_api.client.asyncio.sleep", record)
    monkeypatch.setattr("maro_api.client.random.uniform", lambda low, high: high)
    events = client.listen(min_delay=0.01, max_delay=0.05)
    while len(delays) < 5:
        await _next(events)
    await events.aclose()  # type: ignore[attr-defined]
    return delays


async def test_backoff_grows_while_connections_break_at_once(
    client: MaroClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    delays = await _delays(client, monkeypatch, lasting=0)
    assert delays == pytest.approx([0.01, 0.02, 0.04, 0.05, 0.05])


async def test_backoff_resets_after_a_lasting_connection(
    client: MaroClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    delays = await _delays(client, monkeypatch, lasting=0.07)
    assert delays == pytest.approx([0.01] * 5)
