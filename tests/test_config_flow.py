"""Config and options flow tests."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pyeos7 import AuthError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eos7.const import (
    CONF_CUSTOM_SENSORS,
    CONF_ENABLED_DEFAULTS,
    CONF_LEXICON_PATH,
    CONF_SCAN_INTERVAL,
    DEFAULT_ENABLED,
    DOMAIN,
)

USER = {"host": "192.0.2.24", "port": 5434}


async def test_user_flow_success(hass: HomeAssistant, fake_gecan) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == USER
    assert result["options"][CONF_ENABLED_DEFAULTS] == list(DEFAULT_ENABLED)
    assert result["result"].unique_id == "192.0.2.24:5434"


async def test_user_flow_cannot_connect(hass: HomeAssistant, fake_gecan) -> None:
    fake_gecan.fail = OSError("unreachable")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["errors"] == {"base": "cannot_connect"}
    fake_gecan.fail = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_invalid_auth(hass: HomeAssistant, fake_gecan) -> None:
    fake_gecan.fail = AuthError("level 0")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_already_configured(hass: HomeAssistant, fake_gecan) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id="192.0.2.24:5434", data=USER).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


def _entry(hass: HomeAssistant, **options) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="192.0.2.24:5434",
        data=USER,
        options={
            CONF_SCAN_INTERVAL: 30,
            CONF_ENABLED_DEFAULTS: list(DEFAULT_ENABLED),
            CONF_CUSTOM_SENSORS: [],
            CONF_LEXICON_PATH: "",
            **options,
        },
    )
    entry.add_to_hass(hass)
    return entry


CUSTOM = {
    "name": "Setpoint",
    "node": 23,
    "module": 5,
    "instance": 0,
    "parameter": 12,
    "signed": False,
    "factor": 0.1,
    "unit": "°C",
    "device_class": "temperature",
    "state_class": "measurement",
}


async def _menu(hass, flow_id, option):
    return await hass.config_entries.options.async_configure(flow_id, {"next_step_id": option})


async def test_options_add_edit_remove_custom(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert "add_from_lexicon" not in result["menu_options"]

    result = await _menu(hass, result["flow_id"], "add_custom")
    result = await hass.config_entries.options.async_configure(result["flow_id"], CUSTOM)
    assert result["type"] is FlowResultType.MENU
    assert "edit_custom" in result["menu_options"]

    result = await _menu(hass, result["flow_id"], "settings")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 60, CONF_LEXICON_PATH: ""}
    )
    result = await _menu(hass, result["flow_id"], "builtin")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_ENABLED_DEFAULTS: ["boiler", "chimney"]}
    )
    result = await _menu(hass, result["flow_id"], "save")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    opts = entry.options
    assert opts[CONF_SCAN_INTERVAL] == 60
    assert opts[CONF_ENABLED_DEFAULTS] == ["boiler", "chimney"]
    assert len(opts[CONF_CUSTOM_SENSORS]) == 1
    custom = opts[CONF_CUSTOM_SENSORS][0]
    assert custom["module"] == 5 and custom["parameter"] == 12 and custom["factor"] == 0.1
    key = custom["key"]

    # edit
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await _menu(hass, result["flow_id"], "edit_custom")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"sensor": key})
    assert result["step_id"] == "edit_custom_form"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**CUSTOM, "name": "Renamed", "parameter": 13}
    )
    result = await _menu(hass, result["flow_id"], "save")
    custom = entry.options[CONF_CUSTOM_SENSORS][0]
    assert (custom["name"], custom["parameter"], custom["key"]) == ("Renamed", 13, key)

    # remove
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await _menu(hass, result["flow_id"], "remove_custom")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"sensor": key})
    result = await _menu(hass, result["flow_id"], "save")
    assert entry.options[CONF_CUSTOM_SENSORS] == []


LEXICON = """<?xml version="1.0" encoding="UTF-8"?>
<gecanNetwork>
  <node id="23" system_type="20">
    <module id="5"><instance id="0">
      <parameter id="12">
        <name>EOS7_COM_KESSEL_SOLL</name><minValue>-300</minValue><maxValue>1200</maxValue>
        <factor>10</factor><unit nr="0"> °C</unit><unitSymbol>UNIT_CELSIUS</unitSymbol>
        <view id="0"><name>KSoll</name><longName>Kesselsoll</longName></view>
      </parameter>
    </instance></module>
    <module id="6"><instance id="0">
      <parameter id="1"><name>EOS7_MODE</name><factor>1</factor><view id="0"><name>Mode</name></view></parameter>
    </instance></module>
  </node>
</gecanNetwork>
"""


async def test_options_add_from_lexicon(hass: HomeAssistant, tmp_path) -> None:
    hass.config.config_dir = str(tmp_path)
    (tmp_path / "eos7").mkdir()
    (tmp_path / "eos7" / "para_export.xml").write_text(LEXICON, encoding="utf-8")
    entry = _entry(hass, **{CONF_LEXICON_PATH: "eos7/para_export.xml"})

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert "add_from_lexicon" in result["menu_options"]
    result = await _menu(hass, result["flow_id"], "add_from_lexicon")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"lexicon_param": "5.0.12"}
    )
    assert result["step_id"] == "add_custom"
    # the form is prefilled from the lexicon; submit it as suggested
    defaults = {k.schema: k.default() for k in result["data_schema"].schema if callable(getattr(k, "default", None))}
    assert defaults["name"] == "Kesselsoll"
    assert defaults["factor"] == 0.1
    assert defaults["signed"] is True
    assert defaults["unit"] == "°C"
    assert defaults["device_class"] == "temperature"
    result = await hass.config_entries.options.async_configure(result["flow_id"], defaults)
    result = await _menu(hass, result["flow_id"], "save")
    assert entry.options[CONF_CUSTOM_SENSORS][0]["name"] == "Kesselsoll"
