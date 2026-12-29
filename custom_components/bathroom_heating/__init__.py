"""Bathroom Heating integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PLATFORMS
from .controller import RoomController

FRONTEND_DIR = Path(__file__).parent / "www"
FRONTEND_URL = "/bathroom_heating"
CARD_VERSION = "0.2.0"
CARD_URL = f"{FRONTEND_URL}/bathroom-heating-card.js?v={CARD_VERSION}"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Serve the bundled dashboard card."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(FRONTEND_DIR), False)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one independently controlled heating room."""
    add_extra_js_url(hass, CARD_URL)
    controller = RoomController(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = controller
    await controller.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload one heating room."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        controller: RoomController = hass.data[DOMAIN].pop(entry.entry_id)
        await controller.async_stop()
        if not hass.data[DOMAIN]:
            hass.data.pop(DOMAIN)
            remove_extra_js_url(hass, CARD_URL)
    return unload_ok
