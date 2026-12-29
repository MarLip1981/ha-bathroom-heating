"""Bathroom Heating integration."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    CoreState,
    EVENT_HOMEASSISTANT_STARTED,
    Event,
    HomeAssistant,
)

from .const import DOMAIN, PLATFORMS
from .controller import RoomController

_LOGGER = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).parent / "www"
FRONTEND_URL = "/bathroom_heating"
CARD_VERSION = "0.2.4"
CARD_URL = f"{FRONTEND_URL}/bathroom-heating-card.js?v={CARD_VERSION}"
CARD_RESOURCE_REGISTERED = f"{DOMAIN}_card_resource_registered"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Serve the dashboard card JavaScript."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(FRONTEND_DIR), False)]
    )
    return True


async def _async_register_card_resource(hass: HomeAssistant) -> None:
    """Register the card as a Lovelace resource after Lovelace has loaded."""
    lovelace = hass.data.get("lovelace")
    if lovelace is None:
        _LOGGER.warning("Lovelace is not available; Bathroom Heating card was not registered")
        return
    if hass.data.get(CARD_RESOURCE_REGISTERED):
        return
    hass.data[CARD_RESOURCE_REGISTERED] = "registering"

    if lovelace.resource_mode == "yaml":
        # YAML resources are read-only. Keep the integration-provided module
        # available globally as a fallback for YAML-managed dashboards.
        add_extra_js_url(hass, CARD_URL)
        hass.data[CARD_RESOURCE_REGISTERED] = True
        return

    resources = lovelace.resources
    # This also forces lazy loading of the storage collection. Registering
    # before it is loaded can overwrite resources belonging to other cards.
    try:
        await resources.async_get_info()
        # Remove older versions of this integration's own card resource. Keeping
        # stale versioned URLs would load multiple copies of the same custom element.
        card_url_prefix = f"{FRONTEND_URL}/bathroom-heating-card.js"
        for item in resources.async_items():
            item_url = item.get("url", "")
            if item_url.startswith(card_url_prefix) and item_url != CARD_URL:
                await resources.async_delete_item(item["id"])
        if not any(item.get("url") == CARD_URL for item in resources.async_items()):
            await resources.async_create_item({"res_type": "module", "url": CARD_URL})
        hass.data[CARD_RESOURCE_REGISTERED] = True
        _LOGGER.info("Bathroom Heating Lovelace card resource is registered: %s", CARD_URL)
    except Exception:
        hass.data.pop(CARD_RESOURCE_REGISTERED, None)
        _LOGGER.exception("Could not register the Bathroom Heating Lovelace card resource")


async def _async_remove_card_resource(hass: HomeAssistant) -> None:
    """Remove the Lovelace resource when the last integration entry unloads."""
    lovelace = hass.data.get("lovelace")
    if lovelace is None:
        return

    if lovelace.resource_mode == "yaml":
        remove_extra_js_url(hass, CARD_URL)
        return

    resources = lovelace.resources
    await resources.async_get_info()
    for item in resources.async_items():
        if item.get("url") == CARD_URL:
            await resources.async_delete_item(item["id"])
    hass.data.pop(CARD_RESOURCE_REGISTERED, None)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one independently controlled heating room."""
    controller = RoomController(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = controller
    await controller.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def register_when_started(_event: Event | None = None) -> None:
        await _async_register_card_resource(hass)

    if hass.state is CoreState.running:
        hass.async_create_task(register_when_started())
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, register_when_started)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload one heating room."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        controller: RoomController = hass.data[DOMAIN].pop(entry.entry_id)
        await controller.async_stop()
        if not hass.data[DOMAIN]:
            hass.data.pop(DOMAIN)
            await _async_remove_card_resource(hass)
    return unload_ok
