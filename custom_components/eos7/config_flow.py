"""Config and options flow for the Brunner EOS 7."""

from __future__ import annotations

import logging
import uuid
from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector
from pyeos7 import EOS7_NODE, AuthError, Eos7Error, Gecan, Lexicon

from .const import (
    CONF_CUSTOM_SENSORS,
    CONF_ENABLED_DEFAULTS,
    CONF_LEXICON_PATH,
    CONF_SCAN_INTERVAL,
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
    DEFAULT_ENABLED,
    DEFAULT_LEXICON_PATH,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DOMAIN,
    MIN_SCAN_INTERVAL,
    NONE_OPTION,
)
from .lexicon import async_load_lexicon
from .models import BUILTIN, BUILTIN_BINARY

_LOGGER = logging.getLogger(__name__)

CONF_SENSOR = "sensor"
CONF_LEXICON_PARAM = "lexicon_param"


class CannotConnect(Exception):
    """Device not reachable."""


class InvalidAuth(Exception):
    """Handshake/login rejected."""


def validate_connection(host: str, port: int) -> str:
    """Blocking: connect + login, return server version."""
    try:
        with Gecan(host, port, timeout=DEFAULT_TIMEOUT) as dev:
            if EOS7_NODE not in dev.online_nodes():
                _LOGGER.warning("EOS 7 node %s not online on %s", EOS7_NODE, host)
            return dev.version or ""
    except AuthError as err:
        raise InvalidAuth from err
    except (OSError, Eos7Error) as err:
        raise CannotConnect from err


class Eos7ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up an EOS 7 by host/port."""

    VERSION = 1
    MINOR_VERSION = 3

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = int(user_input[CONF_PORT])
            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()
            try:
                await self.hass.async_add_executor_job(validate_connection, host, port)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=f"EOS 7 ({host})",
                    data={CONF_HOST: host, CONF_PORT: port},
                    options={
                        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                        CONF_ENABLED_DEFAULTS: list(DEFAULT_ENABLED),
                        CONF_CUSTOM_SENSORS: [],
                        CONF_LEXICON_PATH: DEFAULT_LEXICON_PATH,
                    },
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> Eos7OptionsFlow:
        return Eos7OptionsFlow()


def _int_box(lo: int, hi: int) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(min=lo, max=hi, step=1, mode=selector.NumberSelectorMode.BOX)
    )


def _select(options: list[str]) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN)
    )


DEVICE_CLASSES = [NONE_OPTION, *sorted(c.value for c in SensorDeviceClass)]
STATE_CLASSES = [NONE_OPTION, *(c.value for c in SensorStateClass)]


def custom_schema(d: dict[str, Any]) -> vol.Schema:
    """Form for a custom sensor, prefilled with ``d``."""
    return vol.Schema(
        {
            vol.Required(CS_NAME, default=d.get(CS_NAME, "")): str,
            vol.Required(CS_NODE, default=d.get(CS_NODE, EOS7_NODE)): _int_box(0, 255),
            vol.Required(CS_MODULE, default=d.get(CS_MODULE, 3)): _int_box(0, 255),
            vol.Required(CS_INSTANCE, default=d.get(CS_INSTANCE, 0)): _int_box(0, 255),
            vol.Required(CS_PARAMETER, default=d.get(CS_PARAMETER, 0)): _int_box(0, 65535),
            vol.Required(CS_SIGNED, default=d.get(CS_SIGNED, True)): bool,
            vol.Required(CS_FACTOR, default=d.get(CS_FACTOR, 1.0)): selector.NumberSelector(
                selector.NumberSelectorConfig(step="any", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(CS_UNIT, default=d.get(CS_UNIT) or ""): str,
            vol.Required(
                CS_DEVICE_CLASS, default=d.get(CS_DEVICE_CLASS) or NONE_OPTION
            ): _select(DEVICE_CLASSES),
            vol.Required(
                CS_STATE_CLASS, default=d.get(CS_STATE_CLASS) or NONE_OPTION
            ): _select(STATE_CLASSES),
        }
    )


def normalize_custom(user_input: dict[str, Any], key: str) -> dict[str, Any]:
    """Turn form input into a stored custom sensor definition."""
    return {
        CS_KEY: key,
        CS_NAME: user_input[CS_NAME].strip(),
        CS_NODE: int(user_input[CS_NODE]),
        CS_MODULE: int(user_input[CS_MODULE]),
        CS_INSTANCE: int(user_input[CS_INSTANCE]),
        CS_PARAMETER: int(user_input[CS_PARAMETER]),
        CS_SIGNED: bool(user_input[CS_SIGNED]),
        CS_FACTOR: float(user_input[CS_FACTOR]),
        CS_UNIT: (user_input.get(CS_UNIT) or "").strip(),
        CS_DEVICE_CLASS: user_input[CS_DEVICE_CLASS],
        CS_STATE_CLASS: user_input[CS_STATE_CLASS],
    }


class Eos7OptionsFlow(OptionsFlow):
    """Menu-driven options: settings, built-in sensors, custom sensors."""

    def __init__(self) -> None:
        self._options: dict[str, Any] | None = None
        self._lexicon: Lexicon | None = None
        self._edit_key: str | None = None
        self._prefill: dict[str, Any] = {}

    @property
    def opts(self) -> dict[str, Any]:
        if self._options is None:
            self._options = {
                CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                CONF_ENABLED_DEFAULTS: list(DEFAULT_ENABLED),
                CONF_LEXICON_PATH: DEFAULT_LEXICON_PATH,
                **self.config_entry.options,
            }
            self._options[CONF_CUSTOM_SENSORS] = [
                dict(c) for c in self.config_entry.options.get(CONF_CUSTOM_SENSORS, [])
            ]
        return self._options

    @property
    def customs(self) -> list[dict[str, Any]]:
        return self.opts[CONF_CUSTOM_SENSORS]

    def _save(self) -> ConfigFlowResult:
        return self.async_create_entry(data=self.opts)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._lexicon = await async_load_lexicon(self.hass, self.opts.get(CONF_LEXICON_PATH, ""))
        menu = ["settings", "builtin", "add_custom"]
        if self._lexicon:
            menu.append("add_from_lexicon")
        if self.customs:
            menu += ["edit_custom", "remove_custom"]
        menu.append("save")
        return self.async_show_menu(step_id="init", menu_options=menu)

    async def async_step_save(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self._save()

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self.opts[CONF_SCAN_INTERVAL] = int(user_input[CONF_SCAN_INTERVAL])
            self.opts[CONF_LEXICON_PATH] = (user_input.get(CONF_LEXICON_PATH) or "").strip()
            return await self.async_step_init()
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL, default=self.opts[CONF_SCAN_INTERVAL]
                ): _int_box(MIN_SCAN_INTERVAL, 3600),
                vol.Optional(CONF_LEXICON_PATH, default=self.opts.get(CONF_LEXICON_PATH, "")): str,
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)

    async def async_step_builtin(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self.opts[CONF_ENABLED_DEFAULTS] = list(user_input[CONF_ENABLED_DEFAULTS])
            return await self.async_step_init()
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_ENABLED_DEFAULTS, default=self.opts[CONF_ENABLED_DEFAULTS]
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[*BUILTIN, *BUILTIN_BINARY],
                        multiple=True,
                        translation_key="builtin_sensor",
                        mode=selector.SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="builtin", data_schema=schema)

    async def async_step_add_custom(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self.customs.append(normalize_custom(user_input, uuid.uuid4().hex[:8]))
            self._prefill = {}
            return await self.async_step_init()
        return self.async_show_form(step_id="add_custom", data_schema=custom_schema(self._prefill))

    async def async_step_add_from_lexicon(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._lexicon is not None
        if user_input is not None:
            m, i, p = (int(x) for x in user_input[CONF_LEXICON_PARAM].split("."))
            d = self._lexicon[(m, i, p)]
            self._prefill = {
                CS_NAME: d.name or d.symbol or f"{m}.{i}.{p}",
                CS_NODE: d.node,
                CS_MODULE: m,
                CS_INSTANCE: i,
                CS_PARAMETER: p,
                CS_FACTOR: round(d.multiplier, 6),
                CS_SIGNED: d.signed,
                CS_UNIT: d.unit,
            }
            if d.unit in ("°C", "°F"):
                self._prefill[CS_DEVICE_CLASS] = SensorDeviceClass.TEMPERATURE.value
                self._prefill[CS_STATE_CLASS] = SensorStateClass.MEASUREMENT.value
            return await self.async_step_add_custom()
        options = [
            selector.SelectOptionDict(
                value=f"{d.module}.{d.instance}.{d.parameter}",
                label=f"{d.module}.{d.instance}.{d.parameter} {d.name}"
                + (f" [{d.unit}]" if d.unit else ""),
            )
            for d in sorted(self._lexicon.values(), key=lambda d: d.address)
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_LEXICON_PARAM): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=options, mode=selector.SelectSelectorMode.DROPDOWN
                    )
                )
            }
        )
        return self.async_show_form(step_id="add_from_lexicon", data_schema=schema)

    def _custom_picker(self) -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(CONF_SENSOR): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            selector.SelectOptionDict(
                                value=c[CS_KEY],
                                label=f"{c[CS_NAME]} ({c[CS_NODE]}/{c[CS_MODULE]}.{c[CS_INSTANCE]}.{c[CS_PARAMETER]})",
                            )
                            for c in self.customs
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )

    async def async_step_edit_custom(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._edit_key = user_input[CONF_SENSOR]
            return await self.async_step_edit_custom_form()
        return self.async_show_form(step_id="edit_custom", data_schema=self._custom_picker())

    async def async_step_edit_custom_form(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        idx = next(n for n, c in enumerate(self.customs) if c[CS_KEY] == self._edit_key)
        if user_input is not None:
            self.customs[idx] = normalize_custom(user_input, self._edit_key or "")
            return await self.async_step_init()
        return self.async_show_form(
            step_id="edit_custom_form", data_schema=custom_schema(self.customs[idx])
        )

    async def async_step_remove_custom(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self.opts[CONF_CUSTOM_SENSORS] = [
                c for c in self.customs if c[CS_KEY] != user_input[CONF_SENSOR]
            ]
            return await self.async_step_init()
        return self.async_show_form(step_id="remove_custom", data_schema=self._custom_picker())
