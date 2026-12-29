"""Config flow for Bathroom Heating."""

from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_CURRENT_SENSOR, CONF_ENERGY_SENSOR, CONF_HEATER_SWITCH,
    CONF_POWER_SENSOR, CONF_TEMPERATURE_SENSOR,
    CONF_SCHEDULE_ENABLED, CONF_SCHEDULE_START, CONF_SCHEDULE_END,
    CONF_COMFORT_TEMPERATURE, CONF_ECO_TEMPERATURE, CONF_SLEEP_TEMPERATURE,
    CONF_MANUAL_DURATION, CONF_HYSTERESIS, CONF_MINIMUM_ON_TIME,
    CONF_MINIMUM_OFF_TIME, CONF_MAX_CONTINUOUS_ON_TIME,
    CONF_MIN_TARGET_TEMPERATURE, CONF_MAX_TARGET_TEMPERATURE,
    DEFAULT_SCHEDULE_ENABLED, DEFAULT_SCHEDULE_START, DEFAULT_SCHEDULE_END,
    DEFAULT_COMFORT_TEMPERATURE, DEFAULT_ECO_TEMPERATURE, DEFAULT_SLEEP_TEMPERATURE,
    DEFAULT_MANUAL_DURATION, DEFAULT_HYSTERESIS, DEFAULT_MINIMUM_ON_TIME,
    DEFAULT_MINIMUM_OFF_TIME, DEFAULT_MAX_CONTINUOUS_ON_TIME,
    DEFAULT_MIN_TARGET_TEMPERATURE, DEFAULT_MAX_TARGET_TEMPERATURE, DOMAIN,
)


def _entity_selector(domain: str) -> selector.EntitySelector:
    """Return an entity selector restricted to a domain."""
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=domain))


def _settings_schema() -> vol.Schema:
    """Build the options schema for schedule, temperatures and safety limits."""
    return vol.Schema({
        vol.Required(CONF_SCHEDULE_ENABLED, default=DEFAULT_SCHEDULE_ENABLED): selector.BooleanSelector(),
        vol.Required(CONF_SCHEDULE_START, default=DEFAULT_SCHEDULE_START): selector.TimeSelector(),
        vol.Required(CONF_SCHEDULE_END, default=DEFAULT_SCHEDULE_END): selector.TimeSelector(),
        vol.Required(CONF_COMFORT_TEMPERATURE, default=DEFAULT_COMFORT_TEMPERATURE): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5, max=30, step=0.5, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_ECO_TEMPERATURE, default=DEFAULT_ECO_TEMPERATURE): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5, max=30, step=0.5, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_SLEEP_TEMPERATURE, default=DEFAULT_SLEEP_TEMPERATURE): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5, max=30, step=0.5, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_MANUAL_DURATION, default=DEFAULT_MANUAL_DURATION): selector.NumberSelector(
            selector.NumberSelectorConfig(min=1, max=240, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_HYSTERESIS, default=DEFAULT_HYSTERESIS): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.1, max=2, step=0.1, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_MINIMUM_ON_TIME, default=DEFAULT_MINIMUM_ON_TIME): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=600, step=5, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_MINIMUM_OFF_TIME, default=DEFAULT_MINIMUM_OFF_TIME): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=600, step=5, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_MAX_CONTINUOUS_ON_TIME, default=DEFAULT_MAX_CONTINUOUS_ON_TIME): selector.NumberSelector(
            selector.NumberSelectorConfig(min=1, max=360, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_MIN_TARGET_TEMPERATURE, default=DEFAULT_MIN_TARGET_TEMPERATURE): selector.NumberSelector(
            selector.NumberSelectorConfig(min=5, max=25, step=0.5, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_MAX_TARGET_TEMPERATURE, default=DEFAULT_MAX_TARGET_TEMPERATURE): selector.NumberSelector(
            selector.NumberSelectorConfig(min=10, max=35, step=0.5, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX)
        ),
    })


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
                    **_default_options(),
                    **{key: user_input.get(key) for key in (
                        CONF_POWER_SENSOR, CONF_ENERGY_SENSOR, CONF_CURRENT_SENSOR
                    )},
                },
            )

        schema = vol.Schema({
            vol.Required("name"): str,
            vol.Required(CONF_HEATER_SWITCH): _entity_selector("switch"),
            vol.Required(CONF_TEMPERATURE_SENSOR): _entity_selector("sensor"),
            vol.Optional(CONF_POWER_SENSOR): _entity_selector("sensor"),
            vol.Optional(CONF_ENERGY_SENSOR): _entity_selector("sensor"),
            vol.Optional(CONF_CURRENT_SENSOR): _entity_selector("sensor"),
        })
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Create an options flow."""
        return BathroomHeatingOptionsFlow()


def _default_options() -> dict:
    """Return all configurable defaults."""
    return {
        CONF_SCHEDULE_ENABLED: DEFAULT_SCHEDULE_ENABLED,
        CONF_SCHEDULE_START: DEFAULT_SCHEDULE_START,
        CONF_SCHEDULE_END: DEFAULT_SCHEDULE_END,
        CONF_COMFORT_TEMPERATURE: DEFAULT_COMFORT_TEMPERATURE,
        CONF_ECO_TEMPERATURE: DEFAULT_ECO_TEMPERATURE,
        CONF_SLEEP_TEMPERATURE: DEFAULT_SLEEP_TEMPERATURE,
        CONF_MANUAL_DURATION: DEFAULT_MANUAL_DURATION,
        CONF_HYSTERESIS: DEFAULT_HYSTERESIS,
        CONF_MINIMUM_ON_TIME: DEFAULT_MINIMUM_ON_TIME,
        CONF_MINIMUM_OFF_TIME: DEFAULT_MINIMUM_OFF_TIME,
        CONF_MAX_CONTINUOUS_ON_TIME: DEFAULT_MAX_CONTINUOUS_ON_TIME,
        CONF_MIN_TARGET_TEMPERATURE: DEFAULT_MIN_TARGET_TEMPERATURE,
        CONF_MAX_TARGET_TEMPERATURE: DEFAULT_MAX_TARGET_TEMPERATURE,
    }


class BathroomHeatingOptionsFlow(config_entries.OptionsFlowWithReload):
    """Edit source entities and every controller parameter."""

    async def async_step_init(self, user_input=None):
        """Update selected source entities and controller settings."""
        if user_input is not None:
            low = user_input[CONF_MIN_TARGET_TEMPERATURE]
            high = user_input[CONF_MAX_TARGET_TEMPERATURE]
            presets = (
                user_input[CONF_COMFORT_TEMPERATURE],
                user_input[CONF_ECO_TEMPERATURE],
                user_input[CONF_SLEEP_TEMPERATURE],
            )
            if low >= high or any(value < low or value > high for value in presets):
                return self.async_show_form(
                    step_id="init",
                    data_schema=self.add_suggested_values_to_schema(
                        self._schema(), {**self.config_entry.options, **user_input}
                    ),
                    errors={"base": "invalid_temperature_range"},
                )
            return self.async_create_entry(title="", data=user_input)

        current = {
            **_default_options(),
            **self.config_entry.data,
            **self.config_entry.options,
        }
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(self._schema(), current),
        )

    def _schema(self) -> vol.Schema:
        """Combine entity selectors with the controller settings."""
        schema = dict(_settings_schema().schema)
        schema.update({
            vol.Required(CONF_HEATER_SWITCH): _entity_selector("switch"),
            vol.Required(CONF_TEMPERATURE_SENSOR): _entity_selector("sensor"),
            vol.Optional(CONF_POWER_SENSOR): _entity_selector("sensor"),
            vol.Optional(CONF_ENERGY_SENSOR): _entity_selector("sensor"),
            vol.Optional(CONF_CURRENT_SENSOR): _entity_selector("sensor"),
        })
        return vol.Schema(schema)
