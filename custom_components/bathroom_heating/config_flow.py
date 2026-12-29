"""Config flow for Bathroom Heating."""

from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_CURRENT_SENSOR,
    CONF_ENERGY_SENSOR,
    CONF_HEATER_SWITCH,
    CONF_POWER_SENSOR,
    CONF_TEMPERATURE_SENSOR,
    DOMAIN,
)


def _entity_selector(domain: str) -> selector.EntitySelector:
    """Return an entity selector restricted to a domain."""
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain=domain)
    )


class BathroomHeatingConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up one independently controlled room."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Collect the room and source entities."""
        if user_input is not None:
            room_name = user_input["name"].strip()
            await self.async_set_unique_id(slugify(room_name))
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=room_name,
                data={
                    "name": room_name,
                    CONF_HEATER_SWITCH: user_input[CONF_HEATER_SWITCH],
                    CONF_TEMPERATURE_SENSOR: user_input[CONF_TEMPERATURE_SENSOR],
                },
                options={
                    key: user_input.get(key)
                    for key in (
                        CONF_POWER_SENSOR,
                        CONF_ENERGY_SENSOR,
                        CONF_CURRENT_SENSOR,
                    )
                },
            )

        schema = vol.Schema(
            {
                vol.Required("name"): str,
                vol.Required(CONF_HEATER_SWITCH): _entity_selector("switch"),
                vol.Required(CONF_TEMPERATURE_SENSOR): _entity_selector("sensor"),
                vol.Required(CONF_HEATER_SWITCH): _entity_selector("switch"),
                vol.Required(CONF_TEMPERATURE_SENSOR): _entity_selector("sensor"),
                vol.Optional(CONF_POWER_SENSOR): _entity_selector("sensor"),
                vol.Optional(CONF_ENERGY_SENSOR): _entity_selector("sensor"),
                vol.Optional(CONF_CURRENT_SENSOR): _entity_selector("sensor"),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Create an options flow."""
        return BathroomHeatingOptionsFlow()


class BathroomHeatingOptionsFlow(config_entries.OptionsFlowWithReload):
    """Edit optional measurement entities and reload the room."""

    async def async_step_init(self, user_input=None):
        """Update optional measurement entities."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_HEATER_SWITCH: user_input[CONF_HEATER_SWITCH],
                    CONF_TEMPERATURE_SENSOR: user_input[CONF_TEMPERATURE_SENSOR],
                    **{
                        key: user_input.get(key)
                        for key in (
                            CONF_POWER_SENSOR,
                            CONF_ENERGY_SENSOR,
                            CONF_CURRENT_SENSOR,
                        )
                    },
                },
            )

        schema = vol.Schema(
            {
                vol.Optional(CONF_POWER_SENSOR): _entity_selector("sensor"),
                vol.Optional(CONF_ENERGY_SENSOR): _entity_selector("sensor"),
                vol.Optional(CONF_CURRENT_SENSOR): _entity_selector("sensor"),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema,
                {
                    CONF_HEATER_SWITCH: self.config_entry.data[CONF_HEATER_SWITCH],
                    CONF_TEMPERATURE_SENSOR: self.config_entry.data[CONF_TEMPERATURE_SENSOR],
                    **self.config_entry.options,
                },
            ),
        )
