from __future__ import annotations

import asyncio
import ssl
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from types import TracebackType
from typing import Any, Self

import aiohttp
from mashumaro.exceptions import InvalidFieldValue, MissingField
from yarl import URL

from ._operations import Operations
from .certificate_info import FINGERPRINT
from .exceptions import (
    STATUS_ERRORS,
    MaroCertificateError,
    MaroConnectionError,
    MaroError,
    MaroResponseError,
    MaroUnreachableError,
)

DEFAULT_PORT = 443
CERT_HOSTNAME = "maro-api"
REQUEST_TIMEOUT = 10.0


class MaroClient(Operations):
    def __init__(
        self,
        host: str,
        token: str,
        *,
        session: aiohttp.ClientSession | None = None,
        fingerprint: str = FINGERPRINT,
        port: int = DEFAULT_PORT,
        request_timeout: float = REQUEST_TIMEOUT,
    ) -> None:
        self.host = host
        self.fingerprint = fingerprint
        self._ssl = aiohttp.Fingerprint(bytes.fromhex(fingerprint.replace(":", "")))
        self._token = token
        self._session = session
        self._owns_session = session is None
        self._base_url = URL.build(scheme="https", host=host, port=port)
        self._request_timeout = request_timeout

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    async def _request[T](
        self,
        method: str,
        path: str,
        decode: Callable[[Any], T],
        *,
        errors: frozenset[int],
        json: dict[str, Any] | None = None,
    ) -> T:
        with _translate_errors(f"{method} {path}"):
            async with self._get_session().request(
                method,
                self._base_url.with_path(path),
                json=json,
                headers={"Authorization": f"Bearer {self._token}"},
                ssl=self._ssl,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=self._request_timeout),
            ) as response:
                _raise_for_status(response, method, path, errors)
                return decode(await response.json())

    def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session


def _raise_for_status(
    response: aiohttp.ClientResponse, method: str, path: str, errors: frozenset[int]
) -> None:
    if response.status == 200:
        return
    message = f"{method} {path}: {response.status} {response.reason}"
    if response.status in errors and response.status in STATUS_ERRORS:
        raise STATUS_ERRORS[response.status](message, response.status)
    raise MaroResponseError(message, response.status)


@contextmanager
def _translate_errors(request: str) -> Iterator[None]:
    try:
        yield
    except MaroError:
        raise
    except aiohttp.ServerFingerprintMismatch as err:
        raise MaroCertificateError(
            f"The machine's certificate is not the trusted one: {err.got.hex(':')}"
        ) from err
    except (aiohttp.ClientSSLError, ssl.SSLError) as err:
        raise MaroConnectionError(f"TLS error during {request}: {err}") from err
    except (
        aiohttp.ContentTypeError,
        ValueError,
        MissingField,
        InvalidFieldValue,
    ) as err:
        raise MaroConnectionError(f"Invalid answer to {request}: {err}") from err
    except TimeoutError as err:
        raise MaroUnreachableError(f"Timeout during {request}") from err
    except aiohttp.ClientConnectionError as err:
        raise MaroUnreachableError(f"Error during {request}: {err}") from err
    except aiohttp.ClientError as err:
        raise MaroConnectionError(f"Error during {request}: {err}") from err


# Based on the community integration by Zaunei, MIT licensed.
async def async_fetch_certificate(host: str, port: int = DEFAULT_PORT) -> str:
    """Fetch the certificate the machine presents, without trusting it."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    try:
        async with asyncio.timeout(REQUEST_TIMEOUT):
            _, writer = await asyncio.open_connection(
                host, port, ssl=context, server_hostname=CERT_HOSTNAME
            )
    except (TimeoutError, OSError) as err:
        raise MaroConnectionError(f"Cannot connect to {host}:{port}: {err}") from err

    try:
        ssl_object: ssl.SSLObject | None = writer.get_extra_info("ssl_object")
        der = ssl_object.getpeercert(binary_form=True) if ssl_object else None
    finally:
        writer.close()
        with suppress(OSError, ssl.SSLError):
            await writer.wait_closed()

    if not der:
        raise MaroCertificateError("The machine did not present a certificate")
    return ssl.DER_cert_to_PEM_cert(der)
