from __future__ import annotations

import asyncio
import logging
import random
import ssl
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Self

import aiohttp
from mashumaro.exceptions import InvalidFieldValue, MissingField
from yarl import URL

from ._operations import Event, Operations
from .certificate_info import ROOT_CA
from .exceptions import (
    STATUS_ERRORS,
    MaroAuthError,
    MaroCertificateError,
    MaroConnectionError,
    MaroError,
    MaroResponseError,
    MaroUnreachableError,
)
from .sse import EventStreamParser

_LOGGER = logging.getLogger(__name__)

DEFAULT_PORT = 443
CERT_HOSTNAME = "maro-api"
REQUEST_TIMEOUT = 10.0
KEEP_ALIVE = 60.0
STREAM_READ_TIMEOUT = 2.5 * KEEP_ALIVE

_DECODE_ERRORS = (ValueError, MissingField, InvalidFieldValue)


@dataclass(frozen=True, slots=True)
class Connected:
    pass


@dataclass(frozen=True, slots=True)
class Disconnected:
    error: MaroError | None


class MaroClient(Operations):
    def __init__(
        self,
        host: str,
        token: str,
        *,
        session: aiohttp.ClientSession | None = None,
        ca_cert: str = ROOT_CA,
        port: int = DEFAULT_PORT,
        request_timeout: float = REQUEST_TIMEOUT,
        stream_read_timeout: float = STREAM_READ_TIMEOUT,
    ) -> None:
        self.host = host
        self.ca_cert = ca_cert
        self._ssl = _client_ssl_context(ca_cert)
        self._token = token
        self._session = session
        self._owns_session = session is None
        self._base_url = URL.build(scheme="https", host=host, port=port)
        self._request_timeout = request_timeout
        self._stream_read_timeout = stream_read_timeout
        self._closed = False
        self._waits: set[asyncio.Timeout] = set()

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
        """End every listen(), and close the session unless it was passed in."""
        self._closed = True
        now = asyncio.get_running_loop().time()
        for wait in self._waits:
            if not wait.expired():
                wait.reschedule(now)
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    async def listen(
        self, *, min_delay: float = 1.0, max_delay: float = 60.0
    ) -> AsyncIterator[Event | Connected | Disconnected]:
        """Yield the events, reconnecting until the client is closed.

        If only an injected session is closed, by its owner, this notices when
        the read timeout or the delay before reconnecting is over.
        """
        loop = asyncio.get_running_loop()
        connected: bool | None = None
        delay = min_delay
        while not self._is_closed():
            error: MaroError | None = None
            connected_at: float | None = None
            try:
                async for event in self.get_events():
                    if not connected:
                        connected, connected_at = True, loop.time()
                        yield Connected()
                        self._raise_if_closed()
                    yield event
            except (MaroAuthError, MaroCertificateError):
                raise
            except MaroResponseError as err:
                if err.status < 500:
                    raise
                error = err
            except MaroError as err:
                error = err
            if self._is_closed():
                return
            # The machine sends events right at connect, so receiving some does
            # not mean the connection is any good. Having lasted does.
            if connected_at is not None and loop.time() - connected_at > max_delay:
                delay = min_delay
            if connected is not False:
                connected = False
                yield Disconnected(error)
                if self._is_closed():
                    return
            delay = min(max_delay, delay)
            with suppress(MaroConnectionError):  # closed meanwhile
                await self._wait(asyncio.sleep(delay * random.uniform(0.5, 1.0)), None)
            delay *= 2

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
                server_hostname=CERT_HOSTNAME,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=self._request_timeout),
            ) as response:
                _raise_for_status(response, method, path, errors)
                return decode(await response.json())

    async def _stream(
        self,
        path: str,
        decode: Callable[[str, str], Event | None],
        *,
        errors: frozenset[int],
    ) -> AsyncIterator[Event]:
        with _translate_errors(f"GET {path}"):
            response = await self._wait(
                self._get_session().get(
                    self._base_url.with_path(path),
                    headers={
                        "Authorization": f"Bearer {self._token}",
                        "Accept": "text/event-stream",
                    },
                    ssl=self._ssl,
                    server_hostname=CERT_HOSTNAME,
                    allow_redirects=False,
                    timeout=aiohttp.ClientTimeout(
                        total=None, sock_connect=self._request_timeout
                    ),
                ),
                self._stream_read_timeout,
            )
            async with response:
                _raise_for_status(response, "GET", path, errors)
                parser = EventStreamParser()
                invalid: set[str] = set()
                while True:
                    self._raise_if_closed()
                    chunk = await self._wait(
                        response.content.readany(), self._stream_read_timeout
                    )
                    if not chunk:
                        return
                    for message in parser.feed(chunk):
                        try:
                            event = decode(message.event, message.data)
                        except _DECODE_ERRORS as err:
                            # Resent regularly, so warn only once per connection.
                            _LOGGER.log(
                                logging.DEBUG
                                if message.event in invalid
                                else logging.WARNING,
                                "Skipping an invalid %s event: %s",
                                message.event,
                                err,
                            )
                            invalid.add(message.event)
                            continue
                        if event is not None:
                            yield event
                            self._raise_if_closed()

    async def _wait[T](self, awaitable: Awaitable[T], timeout: float | None) -> T:  # noqa: ASYNC109
        """Await something of a stream, until the timeout or close().

        aiohttp's own read timeout does not do: closing the session cancels it
        without waking the reader, who would then wait forever.
        """
        try:
            async with asyncio.timeout(timeout) as wait:
                self._waits.add(wait)
                try:
                    return await awaitable
                finally:
                    self._waits.discard(wait)
        except TimeoutError:
            self._raise_if_closed()
            raise

    def _is_closed(self) -> bool:
        # An injected session can also be closed by its owner.
        return self._closed or (self._session is not None and self._session.closed)

    def _raise_if_closed(self) -> None:
        if self._is_closed():
            raise MaroConnectionError("The client is closed")

    def _get_session(self) -> aiohttp.ClientSession:
        self._raise_if_closed()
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
    except aiohttp.ClientConnectorCertificateError as err:
        raise MaroCertificateError(
            f"The machine's certificate is not trusted: {err.certificate_error}"
        ) from err
    except (aiohttp.ClientSSLError, ssl.SSLError) as err:
        raise MaroConnectionError(f"TLS error during {request}: {err}") from err
    except (aiohttp.ContentTypeError, *_DECODE_ERRORS) as err:
        raise MaroConnectionError(f"Invalid answer to {request}: {err}") from err
    except TimeoutError as err:
        raise MaroUnreachableError(f"Timeout during {request}") from err
    except aiohttp.ClientConnectionError as err:
        raise MaroUnreachableError(f"Error during {request}: {err}") from err
    except aiohttp.ClientError as err:
        raise MaroConnectionError(f"Error during {request}: {err}") from err


def _client_ssl_context(ca_cert: str) -> ssl.SSLContext:
    """Trust only the given CA, for the name all machines present."""
    if not ca_cert.strip():
        raise MaroCertificateError("Invalid CA certificate")
    try:
        # Built by hand rather than with create_default_context, which calls
        # load_verify_locations with positional arguments and triggers Home
        # Assistant's blocking-call detector even for in-memory cadata. The
        # flags match create_default_context: partial-chain mode is required
        # when trusting a machine's leaf certificate directly.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN | ssl.VERIFY_X509_STRICT
        context.load_verify_locations(cadata=ca_cert)
    except (ssl.SSLError, TypeError) as err:
        raise MaroCertificateError("Invalid CA certificate") from err
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    return context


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
