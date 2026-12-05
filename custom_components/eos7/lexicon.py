"""Optional parameter lexicon (para_export.xml) for picking parameters by name."""

from __future__ import annotations

from pathlib import Path

from homeassistant.core import HomeAssistant
from pyeos7 import EOS7_NODE, Lexicon, load_lexicon


async def async_load_lexicon(hass: HomeAssistant, rel_path: str) -> Lexicon | None:
    """Load the lexicon from the HA config dir; ``None`` if missing or invalid."""
    if not rel_path:
        return None
    path = Path(hass.config.path(rel_path))

    def _load() -> Lexicon | None:
        if not path.is_file():
            return None
        try:
            return load_lexicon(path, node=EOS7_NODE)
        except Exception:  # noqa: BLE001 - any parse error means "no lexicon"
            return None

    return await hass.async_add_executor_job(_load)
