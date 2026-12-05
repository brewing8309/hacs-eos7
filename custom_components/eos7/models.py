"""Sensor descriptions shared by the coordinator and the sensor platform."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from pyeos7 import EOS7_NODE, SENSORS, SensorDef, s16
from pyeos7.sensors import (
    DISCONNECTED_SENTINEL,
    PHASE_ADDRESS,
    PHASES,
    PROBE_FUNCTION_ADDRESS,
    SENSOR_INSTANCE,
    SENSOR_MODULE,
    Kind,
    probe_function_from_raw,
)

from .const import (
    CS_DEVICE_CLASS,
    CS_FACTOR,
    CS_INSTANCE,
    CS_KEY,
    CS_MODULE,
    CS_NAME,
    CS_NODE,
    CS_PARAMETER,
    CS_SIGNED,
    CS_STATE_CLASS,
    CS_UNIT,
    NONE_OPTION,
)

Address = tuple[int, int, int, int]  # node, module, instance, parameter

_KIND_CLASS = {
    Kind.TEMPERATURE: SensorDeviceClass.TEMPERATURE,
    Kind.VOLTAGE: SensorDeviceClass.VOLTAGE,
    Kind.PERCENT: None,
}


@dataclass(frozen=True)
class Eos7Sensor:
    """Everything needed to read and present one value."""

    key: str
    name: str
    address: Address
    factor: float
    signed: bool
    unit: str | None
    device_class: SensorDeviceClass | None
    state_class: SensorStateClass | None
    builtin: bool
    #: For enum sensors: state key per raw value (index = raw value).
    states: tuple[str, ...] | None = None
    #: For configurable probes (T4/T6/T7): address of the function parameter.
    function_address: Address | None = None
    #: Shown under "diagnostic" (e.g. board temperature).
    diagnostic: bool = False

    def function(self, raw: int | None) -> str | None:
        """Function key of a configurable probe (e.g. "buffer_top")."""
        if self.function_address is None or raw is None:
            return None
        return probe_function_from_raw(self.key, raw)

    @property
    def precision(self) -> int:
        """Decimal places implied by the factor (0.1 -> 1, 0.01 -> 2, 1 -> 0)."""
        if self.factor <= 0 or self.factor >= 1:
            return 0
        return min(6, max(0, math.ceil(-math.log10(self.factor) - 1e-9)))

    def convert(self, raw: int) -> float | str | None:
        """Scale a raw value; ``None`` if a temperature probe is not connected."""
        if self.states is not None:
            return self.states[raw] if 0 <= raw < len(self.states) else None
        if self.device_class is SensorDeviceClass.TEMPERATURE and (
            raw & 0xFFFF
        ) == DISCONNECTED_SENTINEL:
            return None
        value = s16(raw) if self.signed else raw
        return round(value * self.factor, 6)


DIAGNOSTIC = frozenset({"tkty"})


def builtin_sensor(sdef: SensorDef) -> Eos7Sensor:
    """Wrap a pyeos7 built-in sensor."""
    return Eos7Sensor(
        key=sdef.key,
        name=sdef.name,
        address=(EOS7_NODE, SENSOR_MODULE, SENSOR_INSTANCE, sdef.para),
        factor=sdef.factor,
        signed=sdef.signed,
        unit=sdef.unit,
        device_class=_KIND_CLASS[sdef.kind],
        state_class=SensorStateClass.MEASUREMENT,
        builtin=True,
        function_address=(
            (EOS7_NODE, *PROBE_FUNCTION_ADDRESS[sdef.key])
            if sdef.key in PROBE_FUNCTION_ADDRESS
            else None
        ),
        diagnostic=sdef.key in DIAGNOSTIC,
    )


PHASE = Eos7Sensor(
    key="phase",
    name="Combustion phase",
    address=(EOS7_NODE, *PHASE_ADDRESS),
    factor=1.0,
    signed=False,
    unit=None,
    device_class=SensorDeviceClass.ENUM,
    state_class=None,
    builtin=True,
    states=PHASES,
)

BUILTIN: dict[str, Eos7Sensor] = {
    PHASE.key: PHASE,
    **{s.key: builtin_sensor(s) for s in SENSORS},
}


def _opt(value: Any) -> str | None:
    return None if value in (None, "", NONE_OPTION) else str(value)


def custom_sensor(cfg: dict[str, Any]) -> Eos7Sensor:
    """Build a sensor from a custom definition stored in the options."""
    dc = _opt(cfg.get(CS_DEVICE_CLASS))
    sc = _opt(cfg.get(CS_STATE_CLASS))
    return Eos7Sensor(
        key=f"custom_{cfg[CS_KEY]}",
        name=cfg[CS_NAME],
        address=(
            int(cfg[CS_NODE]),
            int(cfg[CS_MODULE]),
            int(cfg[CS_INSTANCE]),
            int(cfg[CS_PARAMETER]),
        ),
        factor=float(cfg.get(CS_FACTOR, 1.0)),
        signed=bool(cfg.get(CS_SIGNED, True)),
        unit=_opt(cfg.get(CS_UNIT)),
        device_class=SensorDeviceClass(dc) if dc else None,
        state_class=SensorStateClass(sc) if sc else None,
        builtin=False,
    )
