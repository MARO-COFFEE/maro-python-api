"""Based on the community integration by Zaunei, MIT licensed.

https://github.com/Zaunei/hass_integration_maro_community
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from cryptography import x509
from cryptography.hazmat.primitives import hashes

from .exceptions import MaroCertificateError

# The MARO Root CA every machine's certificate is issued by.
# https://cloud.maro.coffee/maro-root-ca.crt
ROOT_CA = """-----BEGIN CERTIFICATE-----
MIICDTCCAZKgAwIBAgIUSkubkV+uXfPPi83G6ZoebHIF6zEwCgYIKoZIzj0EAwMw
FzEVMBMGA1UEAwwMTUFSTyBSb290IENBMCAXDTI2MTIwNDE4NTQyOVoYDzIxMjYx
MjA1MTg1NDI5WjAXMRUwEwYDVQQDDAxNQVJPIFJvb3QgQ0EwdjAQBgcqhkjOPQIB
BgUrgQQAIgNiAARyIoCBlw3S8e+EHg0oy2WAu8OUdx5ZwqcPLz1JhDZdWD/It+l1
6x8vEu0K6lshBde9w1ymtvQ1Y2Do9kA2X51e97b/D7HtPpa4zbUffcOJQsY/GgB7
BNgod7ystx3FNnujgZwwgZkwHwYDVR0jBBgwFoAU4jvVXYGWUjgoJnpbTUfXQ8DX
ogswEgYDVR0TAQH/BAgwBgEB/wIBADAOBgNVHQ8BAf8EBAMCAQYwMwYDVR0eAQH/
BCkwJ6AlMAqCCG1hcm8tYXBpMAuCCWxvY2FsaG9zdDAKhwh/AAAB/////zAdBgNV
HQ4EFgQU4jvVXYGWUjgoJnpbTUfXQ8DXogswCgYIKoZIzj0EAwMDaQAwZgIxAJ6F
m3+GnHw6u/ICMRdJzY884Lzdb5mgaB8L/qHrG+nmmHSqckW6X3KXiWO+sNJYjAIx
AP+5BUnVZp0L5nxkuQVZjztRYIW2t2WBObY9VWVK/byUbtueD5afvvZFfVH4CZ3s
og==
-----END CERTIFICATE-----
"""


@dataclass(frozen=True, slots=True)
class CertificateInfo:
    subject: str
    issuer: str
    not_before: datetime
    not_after: datetime
    fingerprint: str
    dns_names: list[str]


def certificate_info(pem: str) -> CertificateInfo:
    try:
        cert = x509.load_pem_x509_certificate(pem.encode())
    except ValueError as err:
        raise MaroCertificateError("Invalid certificate") from err

    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)
        dns_names = san.value.get_values_for_type(x509.DNSName)
    except x509.ExtensionNotFound:
        dns_names = []

    return CertificateInfo(
        subject=cert.subject.rfc4514_string(),
        issuer=cert.issuer.rfc4514_string(),
        not_before=cert.not_valid_before_utc,
        not_after=cert.not_valid_after_utc,
        fingerprint=cert.fingerprint(hashes.SHA256()).hex(":").upper(),
        dns_names=dns_names,
    )
