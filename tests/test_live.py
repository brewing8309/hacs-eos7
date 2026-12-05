"""Live test against a real controller. Runs only if EOS7_HOST is set."""

from __future__ import annotations

import os

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pyeos7 import Gecan, read_sensors

from custom_components.eos7.const import DOMAIN

HOST = os.environ.get("EOS7_HOST")
pytestmark = pytest.mark.skipif(not HOST, reason="EOS7_HOST not set")


@pytest.fixture
def allow_device() -> None:
    """pytest-homeassistant only allows 127.0.0.1; add the controller."""
    import pytest_socket

    pytest_socket.socket_allow_hosts(["127.0.0.1", HOST], allow_unix_socket=True)


async def test_live_setup(hass: HomeAssistant, socket_enabled, allow_device) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": HOST, "port": 5434}
    )
    assert result["type"] == "create_entry", result
    await hass.async_block_till_done()
    entry = result["result"]

    direct = await hass.async_add_executor_job(lambda: _direct(HOST))
    reg = er.async_get(hass)
    phase = hass.states.get(reg.async_get_entity_id("sensor", DOMAIN, f"{entry.unique_id}_phase"))
    print("phase", phase.state)
    assert phase.state in phase.attributes["options"]
    for key in ("system_status", "air_flap_k1_setpoint", "air_flap_k2_setpoint", "wood_type", "season"):
        st = hass.states.get(reg.async_get_entity_id("sensor", DOMAIN, f"{entry.unique_id}_{key}"))
        print(key, st.state)
        assert st.state != "unavailable"
    for key in ("fault", "notice"):
        st = hass.states.get(reg.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.unique_id}_{key}"))
        print(key, st.state, st.attributes["active_bits"])
        assert st.state in ("on", "off")
    for key in ("combustion_chamber", "boiler", "t4", "t6", "t7", "tkty", "battery_voltage"):
        eid = reg.async_get_entity_id("sensor", DOMAIN, f"{entry.unique_id}_{key}")
        st = hass.states.get(eid)
        print(eid, st.state, st.attributes.get("unit_of_measurement"), "| cli:", direct[key])
        if key == "phase":
            continue
        if direct[key] is None:
            assert st.state == "unavailable"
        else:
            # values may move slightly between the two reads
            assert abs(float(st.state) - direct[key]) <= 2.0


def _direct(host: str) -> dict[str, float | None]:
    with Gecan(host) as dev:
        return {k: r.value for k, r in read_sensors(dev).items()}
