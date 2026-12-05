# Brunner EOS 7 for Home Assistant (unofficial)

Home Assistant custom integration that reads live values from a **Brunner EOS 7**
wood stove controller over your local network. It uses the library
[pyeos7](https://github.com/brewing8309/pyeos7) and talks directly to the
controller — no cloud involved.

> **UNOFFICIAL — not affiliated with, authorized or endorsed by Brunner GmbH.**
> All product names and trademarks belong to their respective owners.
> Use at your own risk.

## ⚠️ Safety: read-only

The EOS 7 drives real stove air dampers. This integration **only reads** values.
It contains no write or service functions, and none should be added for use
against a live stove.

## Requirements

- Home Assistant 2025.2 or newer.
- The controller is reachable from Home Assistant on **TCP port 5434**.
- **Correct system clock.** The login key is derived from the current UTC hour;
  the controller accepts roughly ±1 hour. If Home Assistant's clock is off by
  more, login fails (“Login rejected”). Use NTP.

## Installation

### HACS (custom repository)

1. HACS → ⋮ → **Custom repositories**
2. Repository `https://github.com/brewing8309/hacs-eos7`, type **Integration** → **Add**
3. Search for **Brunner EOS 7 (unofficial)** → **Download**
4. Restart Home Assistant

### Manual

Copy `custom_components/eos7` into `<config>/custom_components/` and restart
Home Assistant.

The integration installs `pyeos7` automatically from its GitHub release.

## Setup

**Settings → Devices & services → Add integration → Brunner EOS 7 (unofficial)**,
then enter the controller's IP address (port 5434 is the default). The connection
and login are tested before the entry is created.

## Sensors

Built-in sensors (node 23, module 3):

| Sensor | Default | Unit |
|---|---|---|
| Combustion chamber (Brennraum) | on | °C |
| Boiler (Kessel) | on | °C |
| T4, T6, T7 | on | °C |
| TKTY | on | °C |
| Battery voltage (VBAT) | on | V |
| Chimney (Schornstein) | off | °C |
| Room (T5) | off | °C |
| PROZK2 | off | % (scaling unverified) |

Temperatures use `state_class: measurement`, so they appear in long-term statistics.
A temperature probe that is not connected (raw value 13500) is shown as
**unavailable**, not as 1350 °C. If the controller is unreachable, all entities
become unavailable until the next successful poll.

Which probe is wired to T4/T6/T7 depends on the installation — rename entities
as you like in the entity settings.

## Options

**Settings → Devices & services → Brunner EOS 7 → Configure** opens a menu:

- **General settings** — poll interval (default 30 s, minimum 10 s) and the
  path of an optional parameter lexicon.
- **Built-in sensors** — choose which built-in sensors are created.
- **Add / edit / remove custom parameter** — read any parameter by its address
  `node / module.instance.parameter` with your own name, factor, unit,
  device class and state class. Value = raw (optionally signed 16-bit) × factor.
- **Add parameter from lexicon** — pick a parameter by name (only shown when a
  lexicon is available, see below).

Choose **Save and close** to apply; the integration reloads.

Each poll opens **one** connection, logs in, reads all configured parameters and
disconnects, to keep the load on the controller low.

### Parameter lexicon (optional)

The controller transmits only numbers — no names or units. The vendor's parameter
list `para_export.xml` is part of the Brunner firmware package and is **not**
included here. If you have it, copy it to
`<config>/eos7/para_export.xml` (or set another path under *General settings*).
Then *Add parameter from lexicon* lists all parameters by name and pre-fills
factor and unit.

## Known limitations

- Tested with one EOS 7 (libgecan-1.3, node 23) only.
- No write access by design.

## Development

```bash
python -m venv .venv
.venv/bin/pip install pytest-homeassistant-custom-component \
  "pyeos7 @ https://github.com/brewing8309/pyeos7/releases/download/v0.1.1/pyeos7-0.1.1-py3-none-any.whl"
.venv/bin/python -m pytest
EOS7_HOST=192.0.2.24 .venv/bin/python -m pytest tests/test_live.py -s   # against a real controller
```

## License

MIT — see [LICENSE](LICENSE).
