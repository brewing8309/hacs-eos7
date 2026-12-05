"""Brunner EOS 7 (unofficial, read-only) integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_ENABLED_DEFAULTS,
    CONF_LEXICON_PATH,
    DEFAULT_LEXICON_PATH,
    NEW_DEFAULTS,
)
from .coordinator import Eos7ConfigEntry, Eos7Coordinator
from .lexicon import async_load_lexicon

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]
CURRENT_MINOR = max(NEW_DEFAULTS)


async def async_setup_entry(hass: HomeAssistant, entry: Eos7ConfigEntry) -> bool:
    """Set up an EOS 7 from a config entry."""
    coordinator = Eos7Coordinator(hass, entry)
    coordinator.lexicon = await async_load_lexicon(
        hass, entry.options.get(CONF_LEXICON_PATH, DEFAULT_LEXICON_PATH)
    )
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
    """Migrate older entries: enable built-in entities added in later versions."""
    if entry.version > 1:
        return False
    if entry.minor_version < CURRENT_MINOR:
        options = dict(entry.options)
        if CONF_ENABLED_DEFAULTS in options:
            enabled = list(options[CONF_ENABLED_DEFAULTS])
            for minor in range(entry.minor_version + 1, CURRENT_MINOR + 1):
                enabled += [k for k in NEW_DEFAULTS.get(minor, ()) if k not in enabled]
            options[CONF_ENABLED_DEFAULTS] = enabled
        hass.config_entries.async_update_entry(
            entry, options=options, minor_version=CURRENT_MINOR
        )
    return True
