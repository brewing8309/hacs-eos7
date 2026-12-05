"""Polling coordinator: one TCP session per update, read-only."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from pyeos7 import AuthError, Eos7Error, Gecan, Lexicon

from .const import (
    CONF_CUSTOM_SENSORS,
    CONF_ENABLED_DEFAULTS,
    CONF_SCAN_INTERVAL,
    DEFAULT_ENABLED,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DOMAIN,
)
from .models import (
    BUILTIN,
    BUILTIN_BINARY,
    Address,
    Eos7Binary,
    Eos7Sensor,
    custom_sensor,
)

_LOGGER = logging.getLogger(__name__)

type Eos7ConfigEntry = ConfigEntry[Eos7Coordinator]


@dataclass
class Eos7Data:
    """Result of one poll."""

    version: str | None
    raw: dict[Address, int] = field(default_factory=dict)
    errors: dict[Address, str] = field(default_factory=dict)


def sensors_from_options(options: dict) -> list[Eos7Sensor]:
    """Return all sensors configured for an entry."""
    enabled = options.get(CONF_ENABLED_DEFAULTS, list(DEFAULT_ENABLED))
    result = [BUILTIN[k] for k in BUILTIN if k in enabled]
    result += [custom_sensor(c) for c in options.get(CONF_CUSTOM_SENSORS, [])]
    return result


def binaries_from_options(options: dict) -> list[Eos7Binary]:
    """Return the enabled problem sensors."""
    enabled = options.get(CONF_ENABLED_DEFAULTS, list(DEFAULT_ENABLED))
    return [b for k, b in BUILTIN_BINARY.items() if k in enabled]


def read_addresses(host: str, port: int, addresses: list[Address]) -> Eos7Data:
    """Blocking: connect, log in, read all addresses, disconnect."""
    data = Eos7Data(version=None)
    with Gecan(host, port, timeout=DEFAULT_TIMEOUT) as dev:
        data.version = dev.version
        for addr in addresses:
            try:
                data.raw[addr] = dev.get_para(*addr)
            except Eos7Error as err:
                # A single bad parameter must not take down all sensors.
                data.errors[addr] = str(err)
    return data


class Eos7Coordinator(DataUpdateCoordinator[Eos7Data]):
    """Fetch all configured parameters in a single session."""

    config_entry: Eos7ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: Eos7ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.host: str = entry.data[CONF_HOST]
        self.port: int = entry.data[CONF_PORT]
        self.sensors = sensors_from_options(dict(entry.options))
        self.binaries = binaries_from_options(dict(entry.options))
        #: Optional para_export.xml, used for fault/notice texts.
        self.lexicon: Lexicon | None = None

    @property
    def addresses(self) -> list[Address]:
        addrs = {s.address for s in self.sensors}
        addrs |= {s.function_address for s in self.sensors if s.function_address}
        addrs |= {a for b in self.binaries for a in b.addresses}
        return sorted(addrs)

    async def _async_update_data(self) -> Eos7Data:
        try:
            return await self.hass.async_add_executor_job(
                read_addresses, self.host, self.port, self.addresses
            )
        except AuthError as err:
            raise UpdateFailed(
                f"Login rejected by {self.host} (check system clock / UTC): {err}"
            ) from err
        except (OSError, Eos7Error) as err:
            raise UpdateFailed(f"Error communicating with {self.host}: {err}") from err


def device_info(coordinator: Eos7Coordinator) -> DeviceInfo:
    """Device shared by all entities of an entry."""
    entry = coordinator.config_entry
    return DeviceInfo(
        identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
        manufacturer="Brunner",
        model="EOS 7",
        name="EOS 7",
        sw_version=coordinator.data.version if coordinator.data else None,
    )
