"""Coordinator and sensor tests."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eos7.const import (
    CONF_CUSTOM_SENSORS,
    CONF_ENABLED_DEFAULTS,
    CONF_SCAN_INTERVAL,
    DEFAULT_ENABLED,
    DOMAIN,
)

USER = {"host": "192.0.2.24", "port": 5434}
CUSTOM = {
    "key": "abc12345",
    "name": "Setpoint",
    "node": 23,
    "module": 5,
    "instance": 0,
    "parameter": 12,
    "signed": True,
    "factor": 0.1,
    "unit": "°C",
    "device_class": "temperature",
    "state_class": "none",
}


async def _setup(hass: HomeAssistant, **options) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="192.0.2.24:5434",
        data=USER,
        options={
            CONF_SCAN_INTERVAL: 30,
            CONF_ENABLED_DEFAULTS: list(DEFAULT_ENABLED),
            CONF_CUSTOM_SENSORS: [CUSTOM],
            **options,
        },
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _eid(hass: HomeAssistant, key: str) -> str:
    eid = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"192.0.2.24:5434_{key}")
    assert eid, key
    return eid


async def test_sensors(hass: HomeAssistant, fake_gecan) -> None:
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert fake_gecan.sessions == 1  # one session for all reads

    st = hass.states.get(_eid(hass, "combustion_chamber"))
    assert float(st.state) == 86.5
    assert st.attributes["device_class"] == "temperature"
    assert st.attributes["state_class"] == "measurement"
    assert st.attributes["unit_of_measurement"] == "°C"
    assert float(hass.states.get(_eid(hass, "boiler")).state) == 59.4
    assert float(hass.states.get(_eid(hass, "t6")).state) == -10.0
    assert hass.states.get(_eid(hass, "t4")).state == STATE_UNAVAILABLE  # sentinel 13500
    bat = hass.states.get(_eid(hass, "battery_voltage"))
    assert float(bat.state) == 7.8 and bat.attributes["device_class"] == "voltage"
    reg = er.async_get(hass)
    prec = reg.async_get(_eid(hass, "battery_voltage")).options["sensor"]
    assert prec["suggested_display_precision"] == 1
    custom = hass.states.get(_eid(hass, "custom_abc12345"))
    assert float(custom.state) == 25.0
    assert "state_class" not in custom.attributes
    # configurable probes named after their function, unused probe unavailable
    t6 = hass.states.get(_eid(hass, "t6"))
    assert t6.attributes["friendly_name"] == "EOS 7 Buffer middle"
    assert hass.states.get(_eid(hass, "t4")).attributes["friendly_name"] == "EOS 7 Buffer bottom"
    assert hass.states.get(_eid(hass, "t7")).state == STATE_UNAVAILABLE
    reg = er.async_get(hass)
    assert reg.async_get(_eid(hass, "tkty")).entity_category == "diagnostic"
    phase = hass.states.get(_eid(hass, "phase"))
    assert phase.state == "stage_1_heating_up"
    assert phase.attributes["device_class"] == "enum"
    assert "stage_5_embers" in phase.attributes["options"]
    assert "unit_of_measurement" not in phase.attributes
    # not enabled by default
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "192.0.2.24:5434_chimney") is None


async def test_unavailable_on_error_and_recovery(hass: HomeAssistant, fake_gecan) -> None:
    entry = await _setup(hass)
    eid = _eid(hass, "boiler")
    fake_gecan.fail = OSError("timeout")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(eid).state == STATE_UNAVAILABLE
    fake_gecan.fail = None
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get(eid).state) == 59.4


async def test_setup_retry_when_unreachable(hass: HomeAssistant, fake_gecan) -> None:
    fake_gecan.fail = OSError("unreachable")
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_options_change_removes_entities(hass: HomeAssistant, fake_gecan) -> None:
    entry = await _setup(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_ENABLED_DEFAULTS: ["boiler"], CONF_CUSTOM_SENSORS: []}
    )
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    ids = {e.unique_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)}
    assert ids == {"192.0.2.24:5434_boiler"}


def test_precision_from_factor() -> None:
    from custom_components.eos7.models import BUILTIN, custom_sensor

    assert BUILTIN["boiler"].precision == 1
    assert BUILTIN["prozk2"].precision == 0
    base = {**CUSTOM}
    for factor, expected in ((1.0, 0), (0.1, 1), (0.01, 2), (0.5, 1), (10, 0)):
        assert custom_sensor({**base, "factor": factor}).precision == expected


async def test_phase_unknown_value_unavailable(hass: HomeAssistant, fake_gecan) -> None:
    fake_gecan.values[(23, 5, 0, 20)] = 99
    await _setup(hass)
    assert hass.states.get(_eid(hass, "phase")).state == STATE_UNAVAILABLE


async def test_migration_enables_phase(hass: HomeAssistant, fake_gecan) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="192.0.2.24:5434",
        data=USER,
        version=1,
        minor_version=1,
        options={CONF_SCAN_INTERVAL: 30, CONF_ENABLED_DEFAULTS: ["boiler"], CONF_CUSTOM_SENSORS: []},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == 3
    enabled = entry.options[CONF_ENABLED_DEFAULTS]
    assert enabled[:2] == ["boiler", "phase"]
    assert {"system_status", "fault", "notice", "wood_type"} <= set(enabled)
    assert "chimney" not in enabled
    assert hass.states.get(_eid(hass, "phase")).state == "stage_1_heating_up"


def _beid(hass: HomeAssistant, key: str) -> str:
    eid = er.async_get(hass).async_get_entity_id("binary_sensor", DOMAIN, f"192.0.2.24:5434_{key}")
    assert eid, key
    return eid


async def test_status_entities(hass: HomeAssistant, fake_gecan) -> None:
    fake_gecan.values.update({
        (23, 1, 0, 9): 3,  # sensor fault (second code)
        (23, 4, 0, 4): 40,
        (23, 4, 0, 5): 100,
        (23, 6, 0, 13): 2,
        (23, 6, 0, 21): 1,
        (23, 5, 0, 27): 0b101,
        (23, 5, 0, 22): 1 << 13,
    })
    entry = await _setup(hass)
    status = hass.states.get(_eid(hass, "system_status"))
    assert status.state == "sensor_fault"
    assert status.attributes["options"].count("sensor_fault") == 1
    k1 = hass.states.get(_eid(hass, "air_flap_k1_setpoint"))
    assert float(k1.state) == 40 and k1.attributes["unit_of_measurement"] == "%"
    assert float(hass.states.get(_eid(hass, "air_flap_k2_setpoint")).state) == 100
    assert hass.states.get(_eid(hass, "wood_type")).state == "hardwood"
    assert hass.states.get(_eid(hass, "season")).state == "summer"
    reg = er.async_get(hass)
    assert reg.async_get(_eid(hass, "wood_type")).entity_category == "diagnostic"

    fault = hass.states.get(_beid(hass, "fault"))
    assert fault.state == "on"
    assert fault.attributes["device_class"] == "problem"
    assert fault.attributes["active_bits"] == {"5.0.27": [0, 2]}
    notice = hass.states.get(_beid(hass, "notice"))
    assert notice.state == "on" and notice.attributes["active_bits"] == {"5.0.22": [13]}

    fake_gecan.values[(23, 5, 0, 27)] = 0
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(_beid(hass, "fault")).state == "off"


async def test_binary_disabled_in_options(hass: HomeAssistant, fake_gecan) -> None:
    entry = await _setup(hass)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_ENABLED_DEFAULTS: ["boiler", "fault"]}
    )
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    ids = {e.unique_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)}
    assert "192.0.2.24:5434_fault" in ids
    assert "192.0.2.24:5434_notice" not in ids


async def test_fault_texts_from_lexicon(hass: HomeAssistant, fake_gecan, tmp_path) -> None:
    hass.config.config_dir = str(tmp_path)
    (tmp_path / "eos7").mkdir()
    (tmp_path / "eos7" / "para_export.xml").write_text(
        """<gecanNetwork><node id="23"><module id="5"><instance id="0">
        <parameter id="27"><name>EOS7_COM_ERROR1</name><factor>1</factor>
        <unitSymbol>BITFELD</unitSymbol><view id="0"><options>
        <option id="0">F01 Fühlerbruch Thermoelement Brennraum</option>
        </options></view></parameter>
        <parameter id="30"><name>EOS7_COM_ERROR4</name><factor>1</factor>
        <unitSymbol>BITFELD</unitSymbol><view id="0"><options>
        <option id="0">Fehlertextx1</option>
        </options></view></parameter></instance></module></node></gecanNetwork>""",
        encoding="utf-8",
    )
    fake_gecan.values[(23, 5, 0, 27)] = 0b101
    fake_gecan.values[(23, 5, 0, 30)] = 0b1
    await _setup(hass, lexicon_path="eos7/para_export.xml")
    fault = hass.states.get(_beid(hass, "fault"))
    assert fault.attributes["active"] == [
        "F01 Fühlerbruch Thermoelement Brennraum",
        "5.0.27 bit 2",
        "5.0.30 bit 0",
    ]
