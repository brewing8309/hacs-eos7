"""Fixtures for eos7 tests."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import patch

import pytest
from pyeos7 import AuthError


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom_components/eos7."""
    yield


class FakeGecan:
    """Stands in for pyeos7.Gecan."""

    values: dict[tuple[int, int, int, int], int] = {}
    fail: Exception | None = None
    sessions = 0

    def __init__(self, host: str, port: int = 5434, timeout: float = 8.0) -> None:
        self.host, self.port = host, port
        self.version = "libgecan-1.3"
        self.level = 1

    def __enter__(self) -> FakeGecan:
        if FakeGecan.fail:
            raise FakeGecan.fail
        FakeGecan.sessions += 1
        return self

    def __exit__(self, *exc) -> None:
        return None

    def online_nodes(self) -> list[int]:
        return [23]

    def get_para(self, node: int, module: int, instance: int, para: int) -> int:
        return FakeGecan.values.get((node, module, instance, para), 0)


@pytest.fixture
def fake_gecan() -> Generator[type[FakeGecan]]:
    FakeGecan.values = {
        (23, 3, 0, 0): 865,  # combustion chamber 86.5
        (23, 3, 0, 1): 594,  # boiler 59.4
        (23, 3, 0, 3): 13500,  # t4 not connected
        (23, 3, 0, 5): 0xFFFFFF9C,  # t6 -10.0
        (23, 3, 0, 16): 78,  # battery 7.8 V
        (23, 5, 0, 12): 250,
        (23, 5, 0, 20): 2,  # phase: stage 1 heating up
        (23, 5, 0, 14): 1,  # T4 = buffer bottom
        (23, 5, 0, 15): 3,  # T6 = buffer middle
        (23, 5, 0, 16): 0,  # T7 unused
    }
    FakeGecan.fail = None
    FakeGecan.sessions = 0
    with (
        patch("custom_components.eos7.config_flow.Gecan", FakeGecan),
        patch("custom_components.eos7.coordinator.Gecan", FakeGecan),
    ):
        yield FakeGecan


__all__ = ["AuthError", "FakeGecan"]
