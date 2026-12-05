"""Based on the community integration by Zaunei, MIT licensed.

https://github.com/Zaunei/hass_integration_maro_community
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from cryptography import x509
from cryptography.hazmat.primitives import hashes

from .exceptions import MaroCertificateError

# The SHA-256 fingerprint of the certificate every machine presents.
FINGERPRINT = (
    "65:7B:DD:8D:FC:77:53:1A:E9:A4:9C:7D:C5:AC:60:1F:"
    "F2:02:36:31:64:85:E9:83:3E:72:46:15:87:A6:42:2E"
)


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
