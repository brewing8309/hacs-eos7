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
- Controller firmware with local access: tested with **Brunner_rel_Anlage-2.6.61**.
  According to Brunner's release notes, **release 7.125 (September 2026) and later
  no longer support local access** (cloud-only via myBRUNNER). Do not update if you
  want to keep using this integration.
- The controller is reachable from Home Assistant on **TCP port 5434**.
- **Correct system clock.** The login key is derived from the current UTC hour;
  the controller accepts roughly ±1 hour. If Home Assistant's clock is off by
  more, login fails (“Login rejected”). Use NTP.

## Installation

### HACS (custom repository)

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=brewing8309&repository=hacs-eos7&category=integration)

The button adds this repository to HACS in your Home Assistant. Then click
**Download** and restart Home Assistant. Or manually:

1. HACS → ⋮ → **Custom repositories**
2. Repository `https://github.com/brewing8309/hacs-eos7`, type **Integration** → **Add**
3. Search for **Brunner EOS 7 (unofficial)** → **Download**
4. Restart Home Assistant

### Manual

Copy `custom_components/eos7` into `<config>/custom_components/` and restart
Home Assistant.

The integration installs `pyeos7` automatically from its GitHub release.

## Setup

[![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eos7)

The button starts the setup in your Home Assistant. Or go to
**Settings → Devices & services → Add integration → Brunner EOS 7 (unofficial)**,
then enter the controller's IP address (port 5434 is the default). The connection
and login are tested before the entry is created.

## Sensors

Built-in sensors (node 23):

| Sensor | Default | Unit |
|---|---|---|
| Combustion phase (Abbrandphase) — e.g. *Stage 1 - Heating up*, *Stage 5 - Embers*, *Stove door open* | on | text |
| Combustion chamber (Brennraum) | on | °C |
| Boiler (Kessel) | on | °C |
| T4, T6, T7 — named after their function, e.g. *Buffer top* | on | °C |
| Board temperature (control board, diagnostic) | on | °C |
| Battery voltage (VBAT) | on | V |
| Chimney (Schornstein) | off | °C |
| Room (T5) | off | °C |
| Air flap K2 position (secondary air) | off | % |
| System status — OK, sensor fault, emergency program, stop, corrosion protection | on | text |
| Air flap K1 / K2 setpoint (primary / secondary air) | on | % |
| Wood type (softwood, mixed, hardwood) — diagnostic | on | text |
| Summer/winter mode — diagnostic | on | text |

Problem sensors (binary, on = problem):

| Sensor | Default | Attribute |
|---|---|---|
| Fault — any fault code active (registers 5.0.27–5.0.30) | on | `active_bits`, e.g. `{"5.0.27": [0, 2]}` |
| Notice — any notice / pop-up active, e.g. ash, battery, stove hot (5.0.21–5.0.24) | on | `active_bits` |

If the vendor file `para_export.xml` is available (see below), the attribute
`active` additionally lists the texts, e.g. `F01 Fühlerbruch Thermoelement Brennraum`.

Temperatures use `state_class: measurement`, so they appear in long-term statistics.
A temperature probe that is not connected (raw value 13500) is shown as
**unavailable**, not as 1350 °C. If the controller is unreachable, all entities
become unavailable until the next successful poll.

T4, T6 and T7 are configurable probes. The integration reads their function from
the controller and names them accordingly (buffer top / middle / bottom, room,
outdoor). A probe configured as unused is shown as unavailable. You can rename
any entity in the entity settings as usual.

## Options

**Settings → Devices & services → Brunner EOS 7 → Configure** opens a menu:

- **General settings** — poll interval (default 30 s, minimum 10 s) and the
  location of the optional `para_export.xml` file.
- **Built-in sensors** — choose which built-in sensors are created.
- **Add / edit / remove custom parameter** — read any parameter by its address
  `node / module.instance.parameter` with your own name, factor, unit,
  device class and state class. Value = raw (optionally signed 16-bit) × factor.
- **Add parameter by name (para_export.xml)** — pick a parameter from a list by name (only
  shown when the file `para_export.xml` is present, see below).

Choose **Save and close** to apply; the integration reloads.

Each poll opens **one** connection, logs in, reads all configured parameters and
disconnects, to keep the load on the controller low.

### Parameter names from the firmware file (optional)

**You don't need this for the built-in sensors.** It helps when you want to add
*more* values as custom parameters, and it provides the texts of active faults
and notices.

The controller only sends numbers: an address such as `5.0.12` and a raw value.
It does not say what the value means, its unit or its scaling. That information
is in a file named **`para_export.xml`**, which is part of Brunner's firmware
package (inside the firmware ZIP at
`opt/brunner/parametersets/1/00_EOS7/para_export.xml`). It is the vendor's file,
so it is not included in this repository.

If you have the file:

1. Copy it into your Home Assistant configuration folder as
   `eos7/para_export.xml` (i.e. `/config/eos7/para_export.xml`, e.g. via the
   *File editor* or *Samba* add-on).
2. Open **Configure** on the integration. A new menu entry
   **Add parameter by name (para_export.xml)** appears.
3. Pick a parameter from the list by its name — address, factor, sign and unit
   are filled in automatically. Check the values and save.
4. The *Fault* and *Notice* sensors show the texts of active codes in the
   attribute `active` (after the integration has reloaded).

Without the file, you can still add any parameter under
**Add custom parameter**, but you have to know its address and scaling yourself.
A different file location can be set under *General settings*.

## Known limitations

- Tested with one EOS 7 (firmware 2.6.61, libgecan-1.3, node 23) only.
- No write access by design.

## Development

```bash
python -m venv .venv
.venv/bin/pip install pytest-homeassistant-custom-component \
  "pyeos7 @ https://github.com/brewing8309/pyeos7/releases/download/v0.3.0/pyeos7-0.3.0-py3-none-any.whl"
.venv/bin/python -m pytest
EOS7_HOST=192.0.2.24 .venv/bin/python -m pytest tests/test_live.py -s   # against a real controller
```

## License

MIT — see [LICENSE](LICENSE).
