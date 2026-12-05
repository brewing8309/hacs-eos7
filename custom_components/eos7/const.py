"""Constants for the Brunner EOS 7 integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "eos7"

CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_ENABLED_DEFAULTS: Final = "enabled_defaults"
CONF_CUSTOM_SENSORS: Final = "custom_sensors"
CONF_LEXICON_PATH: Final = "lexicon_path"

DEFAULT_PORT: Final = 5434
DEFAULT_SCAN_INTERVAL: Final = 30
MIN_SCAN_INTERVAL: Final = 10
DEFAULT_TIMEOUT: Final = 8.0
DEFAULT_LEXICON_PATH: Final = "eos7/para_export.xml"

#: Built-in sensors (pyeos7 keys) that are created by default.
DEFAULT_ENABLED: Final = (
    "phase",
    "combustion_chamber",
    "boiler",
    "t4",
    "t6",
    "t7",
    "tkty",
    "battery_voltage",
    "system_status",
    "air_flap_k1_setpoint",
    "air_flap_k2_setpoint",
    "wood_type",
    "season",
    "fault",
    "notice",
)

#: Built-in entities added per config entry minor version (enabled on migration).
NEW_DEFAULTS: Final = {
    2: ("phase",),
    3: (
        "system_status",
        "air_flap_k1_setpoint",
        "air_flap_k2_setpoint",
        "wood_type",
        "season",
        "fault",
        "notice",
    ),
}

# Keys of a custom sensor definition (stored in entry.options).
CS_KEY: Final = "key"
CS_NAME: Final = "name"
CS_NODE: Final = "node"
CS_MODULE: Final = "module"
CS_INSTANCE: Final = "instance"
CS_PARAMETER: Final = "parameter"
CS_SIGNED: Final = "signed"
CS_FACTOR: Final = "factor"
CS_UNIT: Final = "unit"
CS_DEVICE_CLASS: Final = "device_class"
CS_STATE_CLASS: Final = "state_class"

NONE_OPTION: Final = "none"
