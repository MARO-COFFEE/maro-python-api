"""Tests of the certificate helpers."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from cryptography import x509
from cryptography.x509.verification import PolicyBuilder, Store

from maro_api import (
    ROOT_CA,
    MaroConnectionError,
    async_fetch_certificate,
    certificate_info,
)

from .certs import REAL_MACHINE_CERT
from .fake_maro import FakeMaro


def test_root_ca_issued_the_real_machines() -> None:
    ca_info = certificate_info(ROOT_CA)
    assert ca_info.subject == "CN=MARO Root CA"
    assert ca_info.fingerprint == (
        "51:0F:C8:5E:B6:AB:CD:26:D7:13:EA:D3:83:91:06:65:"
        "BA:75:8B:8C:43:C5:C1:28:BC:6F:A8:D5:2E:2A:58:C6"
    )

    info = certificate_info(REAL_MACHINE_CERT)
    assert info.subject == "CN=MARO Model 1 REST API"
    assert info.issuer == "CN=MARO Root CA"
    assert "maro-api" in info.dns_names

    verifier = (
        PolicyBuilder()
        .store(Store([x509.load_pem_x509_certificate(ROOT_CA.encode())]))
        .time(datetime(2027, 1, 1, tzinfo=UTC))
        .build_server_verifier(x509.DNSName("maro-api"))
    )
    verifier.verify(x509.load_pem_x509_certificate(REAL_MACHINE_CERT.encode()), [])


async def test_fetch_certificate(maro: FakeMaro) -> None:
    pem = await async_fetch_certificate("127.0.0.1", maro.port)
    assert certificate_info(pem) == certificate_info(maro.certificate.cert_pem)
    assert maro.requests == []


async def test_fetch_certificate_unreachable(maro: FakeMaro) -> None:
    port = maro.port
    await maro.stop()
    with pytest.raises(MaroConnectionError):
        await async_fetch_certificate("127.0.0.1", port)
