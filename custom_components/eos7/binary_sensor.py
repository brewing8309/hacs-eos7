"""Problem sensors (active faults / notices) for the Brunner EOS 7."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import Eos7ConfigEntry, Eos7Coordinator, device_info
from .models import Eos7Binary


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Eos7ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create problem sensors and drop the ones disabled in the options."""
    coordinator = entry.runtime_data
    entities = [Eos7BinaryEntity(coordinator, b) for b in coordinator.binaries]
    wanted = {e.unique_id for e in entities}
    registry = er.async_get(hass)
    for reg in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg.domain == "binary_sensor" and reg.unique_id not in wanted:
            registry.async_remove(reg.entity_id)
    async_add_entities(entities)


class Eos7BinaryEntity(CoordinatorEntity[Eos7Coordinator], BinarySensorEntity):
    """On while any bit of the fault/notice bitfields is set."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: Eos7Coordinator, binary: Eos7Binary) -> None:
        super().__init__(coordinator)
        self._binary = binary
        self._attr_unique_id = f"{coordinator.config_entry.unique_id}_{binary.key}"
        self._attr_translation_key = binary.key
        self._attr_device_info = device_info(coordinator)

    @property
    def _bits(self) -> dict[str, list[int]] | None:
        data = self.coordinator.data
        return self._binary.active_bits(data.raw) if data else None

    @property
    def available(self) -> bool:
        return super().available and self._bits is not None

    @property
    def is_on(self) -> bool | None:
        bits = self._bits
        return None if bits is None else bool(bits)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Set bits per register and, with para_export.xml, their texts."""
        bits = self._bits or {}
        attrs: dict[str, Any] = {"active_bits": bits}
        lex = self.coordinator.lexicon
        if lex is not None:
            texts: list[str] = []
            for reg, idx in bits.items():
                m, i, p = (int(x) for x in reg.split("."))
                d = lex.get((m, i, p))
                texts += [_bit_text(d.options.get(b) if d else None, reg, b) for b in idx]
            attrs["active"] = texts
        return attrs


def _bit_text(text: str | None, reg: str, bit: int) -> str:
    """Option text of a bit; placeholders such as "Fehlertextx1" (ERROR4) are unknown."""
    if not text or text.lower().startswith("fehlertext"):
        return f"{reg} bit {bit}"
    return text
