"""Brunner EOS 7 (unofficial, read-only) integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_ENABLED_DEFAULTS
from .coordinator import Eos7ConfigEntry, Eos7Coordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: Eos7ConfigEntry) -> bool:
    """Set up an EOS 7 from a config entry."""
    coordinator = Eos7Coordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: Eos7ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: Eos7ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: Eos7ConfigEntry) -> bool:
    """Migrate older entries: 1.1 -> 1.2 enables the new phase sensor."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        options = dict(entry.options)
        enabled = list(options.get(CONF_ENABLED_DEFAULTS, []))
        if CONF_ENABLED_DEFAULTS in options and "phase" not in enabled:
            options[CONF_ENABLED_DEFAULTS] = ["phase", *enabled]
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    return True
