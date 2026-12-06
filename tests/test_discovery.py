from __future__ import annotations

from maro_api import SERVICE_TYPE, DiscoveredMachine, Model, parse_service


def test_parse_service() -> None:
    machine = parse_service(
        f"MM1-EG-0-0001.{SERVICE_TYPE}", {"model": "mm1"}, "192.168.1.50", 443
    )
    assert machine == DiscoveredMachine("MM1-EG-0-0001", Model.MM1, "192.168.1.50", 443)


def test_unknown_model_is_kept() -> None:
    machine = parse_service(f"M2-1.{SERVICE_TYPE}", {"model": "mm2"}, "::1", 443)
    assert machine is not None
    assert machine.model == "mm2"
    assert machine.model not in list(Model)


def test_other_service() -> None:
    assert (
        parse_service("printer._ipp._tcp.local.", {"model": "mm1"}, "::1", 631) is None
    )


def test_no_model() -> None:
    assert parse_service(f"MM1-EG-0-0001.{SERVICE_TYPE}", {}, "::1", 443) is None
    assert (
        parse_service(f"MM1-EG-0-0001.{SERVICE_TYPE}", {"model": None}, "::1", 443)
        is None
    )
