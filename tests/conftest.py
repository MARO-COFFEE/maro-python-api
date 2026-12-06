"""Fixtures: a fake machine over real TLS and clients of it."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from maro_api import MaroClient

from .certs import ServerCertificate, create_server_certificate
from .fake_maro import TOKEN, FakeMaro, server_ssl_context


@pytest.fixture(scope="session")
def certificate() -> ServerCertificate:
    """Return the fake machine's certificate."""
    return create_server_certificate()


@pytest.fixture
async def maro(certificate: ServerCertificate) -> AsyncIterator[FakeMaro]:
    """Run a fake machine on 127.0.0.1."""
    fake = FakeMaro(certificate, server_ssl_context(certificate))
    await fake.start()
    yield fake
    await fake.stop()


@pytest.fixture
async def client(
    maro: FakeMaro, certificate: ServerCertificate
) -> AsyncIterator[MaroClient]:
    """Return a client trusting the fake machine, with its own session."""
    async with MaroClient(
        "127.0.0.1",
        TOKEN,
        fingerprint=certificate.fingerprint,
        port=maro.port,
        stream_read_timeout=1.0,
    ) as client:
        yield client
