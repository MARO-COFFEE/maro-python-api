"""Tests of the event-stream parser against the WHATWG rules."""

from __future__ import annotations

import pytest

from maro_api.sse import EventStreamParser, ServerSentEvent


def _parse(*chunks: bytes) -> list[ServerSentEvent]:
    parser = EventStreamParser()
    return [event for chunk in chunks for event in parser.feed(chunk)]


def test_event_and_data() -> None:
    assert _parse(b'event: status\ndata: {"status": "idle"}\n\n') == [
        ServerSentEvent("status", '{"status": "idle"}', "")
    ]


def test_default_event_is_message() -> None:
    assert _parse(b"data: x\n\n") == [ServerSentEvent("message", "x", "")]


def test_comments_are_ignored() -> None:
    assert _parse(b": a comment\n\n: another\ndata: x\n\n") == [
        ServerSentEvent("message", "x", "")
    ]


def test_multi_line_data() -> None:
    assert _parse(b"data: a\ndata:b\ndata\n\n")[0].data == "a\nb\n"


def test_only_one_space_is_stripped() -> None:
    assert _parse(b"data:  two\n\n")[0].data == " two"


def test_no_data_dispatches_nothing() -> None:
    assert _parse(b"event: status\n\nevent: other\nid: 1\n\n") == []


def test_event_type_resets() -> None:
    events = _parse(b"event: status\ndata: a\n\ndata: b\n\n")
    assert [e.event for e in events] == ["status", "message"]


@pytest.mark.parametrize("ending", [b"\r\n", b"\r", b"\n"])
def test_line_endings(ending: bytes) -> None:
    raw = b"event: e" + ending + b"data: x" + ending + ending
    assert _parse(raw) == [ServerSentEvent("e", "x", "")]


def test_crlf_split_across_chunks() -> None:
    assert _parse(b"data: x\r", b"\n\r", b"\n") == [ServerSentEvent("message", "x", "")]


def test_byte_by_byte_with_multibyte_utf8() -> None:
    raw = "event: profiles\r\ndata: Kaffeerösterei ☕\r\n\r\n".encode()
    events = _parse(*(raw[i : i + 1] for i in range(len(raw))))
    assert events == [ServerSentEvent("profiles", "Kaffeerösterei ☕", "")]


def test_leading_bom_is_skipped() -> None:
    assert _parse(b"\xef\xbb\xbfdata: x\n\n") == [ServerSentEvent("message", "x", "")]


def test_id_and_retry() -> None:
    parser = EventStreamParser()
    events = parser.feed(b"id: 7\nretry: 1500\nretry: soon\ndata: x\n\ndata: y\n\n")
    assert [e.id for e in events] == ["7", "7"]
    assert parser.retry == 1500


def test_id_with_nul_is_ignored() -> None:
    assert _parse(b"id: a\0b\ndata: x\n\n")[0].id == ""


def test_unknown_field_is_ignored() -> None:
    assert _parse(b"foo: bar\ndata: x\n\n") == [ServerSentEvent("message", "x", "")]


def test_incomplete_event_waits() -> None:
    parser = EventStreamParser()
    assert parser.feed(b"data: x\n") == []
    assert parser.feed(b"\n") == [ServerSentEvent("message", "x", "")]
