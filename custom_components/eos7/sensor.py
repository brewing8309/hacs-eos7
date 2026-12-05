"""Sensor entities for the Brunner EOS 7."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import Eos7ConfigEntry, Eos7Coordinator
from .models import Eos7Sensor


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Eos7ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create entities and drop the ones removed in the options."""
    coordinator = entry.runtime_data
    entities = [Eos7SensorEntity(coordinator, s) for s in coordinator.sensors]
    wanted = {e.unique_id for e in entities}
    registry = er.async_get(hass)
    for reg in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg.domain == "sensor" and reg.unique_id not in wanted:
            registry.async_remove(reg.entity_id)
    async_add_entities(entities)


class Eos7SensorEntity(CoordinatorEntity[Eos7Coordinator], SensorEntity):
    """One EOS 7 parameter."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: Eos7Coordinator, sensor: Eos7Sensor) -> None:
        super().__init__(coordinator)
        self._sensor = sensor
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.unique_id}_{sensor.key}"
        if sensor.builtin:
            # Configurable probes are named after their function (e.g. buffer top).
            func = sensor.function(self._data_raw(sensor.function_address))
            self._attr_translation_key = (
                f"probe_{func}" if func and func != "unused" else sensor.key
            )
        else:
            self._attr_name = sensor.name
        self._attr_native_unit_of_measurement = sensor.unit
        self._attr_device_class = sensor.device_class
        self._attr_state_class = sensor.state_class
        if sensor.states is not None:
            self._attr_options = list(sensor.states)
        else:
            self._attr_suggested_display_precision = sensor.precision
        node, module, instance, para = sensor.address
        self._attr_extra_state_attributes = {
            "address": f"{node}/{module}.{instance}.{para}"
        }
        if sensor.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            manufacturer="Brunner",
            model="EOS 7",
            name="EOS 7",
            sw_version=coordinator.data.version if coordinator.data else None,
            configuration_url=None,
        )

    def _data_raw(self, address: tuple[int, int, int, int] | None) -> int | None:
        data = self.coordinator.data
        return data.raw.get(address) if data and address else None

    @property
    def _raw(self) -> int | None:
        return self._data_raw(self._sensor.address)

    @property
    def available(self) -> bool:
        """Unavailable if polling failed, the read failed or the probe is missing."""
        raw = self._raw
        if self._sensor.function(self._data_raw(self._sensor.function_address)) == "unused":
            return False
        return (
            super().available and raw is not None and self._sensor.convert(raw) is not None
        )

    @property
    def native_value(self) -> float | str | None:
        raw = self._raw
        return None if raw is None else self._sensor.convert(raw)
