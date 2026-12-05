"""Tests of the certificate helpers."""

from __future__ import annotations

import pytest

from maro_api import (
    FINGERPRINT,
    MaroConnectionError,
    async_fetch_certificate,
    certificate_info,
)

from .certs import REAL_MACHINE_CERT, REAL_MACHINE_FINGERPRINT
from .fake_maro import FakeMaro


def test_fleet_fingerprint_is_the_real_machines() -> None:
    info = certificate_info(REAL_MACHINE_CERT)
    assert info.fingerprint == REAL_MACHINE_FINGERPRINT == FINGERPRINT
    assert info.subject == "CN=MARO Model 1 REST API"
    assert info.issuer == "CN=MARO Root CA"
    assert "maro-api" in info.dns_names


async def test_fetch_certificate(maro: FakeMaro) -> None:
    pem = await async_fetch_certificate("127.0.0.1", maro.port)
    assert certificate_info(pem).fingerprint == maro.certificate.fingerprint
    assert maro.requests == []


async def test_fetch_certificate_unreachable(maro: FakeMaro) -> None:
    port = maro.port
    await maro.stop()
    with pytest.raises(MaroConnectionError):
        await async_fetch_certificate("127.0.0.1", port)
