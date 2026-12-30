"""Climate platform for Bathroom Heating."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .controller import RoomController

SCAN_INTERVAL = timedelta(seconds=10)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the room thermostat."""
    controller: RoomController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([BathroomHeatingClimate(entry, controller)])


class BathroomHeatingClimate(ClimateEntity):
    """Native Home Assistant thermostat for one room."""

    _attr_has_entity_name = True
    _attr_native_temperature_unit = "°C"
    _attr_min_temp = 5
    _attr_max_temp = 30
    _attr_target_temperature_step = 0.5
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
    )
    _attr_hvac_modes = [HVACMode.AUTO, HVACMode.HEAT, HVACMode.OFF]
    _attr_preset_modes = ["comfort", "eco", "sleep"]
    _attr_should_poll = True

    def __init__(self, entry: ConfigEntry, controller: RoomController) -> None:
        """Initialize the thermostat."""
        self._controller = controller
        self._attr_min_temp = controller.minimum_target_temperature
        self._attr_max_temp = controller.maximum_target_temperature
        self._attr_unique_id = entry.entry_id
        self._attr_name = entry.data["name"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data["name"],
            manufacturer="Bathroom Heating",
            model="Virtual room thermostat",
        )

    @property
    def hvac_mode(self) -> HVACMode:
        """Return the selected operating mode."""
        return HVACMode(self._controller.hvac_mode)

    @property
    def preset_mode(self) -> str | None:
        """Return the selected temperature preset."""
        return self._controller.preset_mode

    @property
    def native_current_temperature(self) -> float | None:
        """Return the measured room temperature in Celsius."""
        return self._controller.current_temperature

    @property
    def native_target_temperature(self) -> float:
        """Return the requested room temperature in Celsius."""
        return self._controller.target_temperature

    @property
    def hvac_action(self) -> HVACAction:
        """Return whether the heater relay is currently active."""
        if self._controller.hvac_mode == "off":
            return HVACAction.OFF
        if self._controller.is_heater_on:
            return HVACAction.HEATING
        return HVACAction.IDLE

    @property
    def extra_state_attributes(self) -> dict:
        """Expose useful controller diagnostics."""
        return {
            "status": self._controller.status,
            "fault": self._controller.fault,
            "manual_until": (
                self._controller.manual_until.isoformat()
                if self._controller.manual_until else None
            ),
            "physical_switch": self._controller.switch_entity,
            "temperature_sensor": self._controller.temperature_entity,
            "power_sensor": self._controller.power_entity,
            "energy_sensor": self._controller.energy_entity,
            "current_sensor": self._controller.current_entity,
            "stop_latched": self._controller.stop_latched,
        }

    async def async_update(self) -> None:
        """Refresh state from the controller."""

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Handle AUTO, MANUAL (HEAT), and OFF."""
        self._controller.async_select_mode(hvac_mode.value)
        await self._controller._async_tick(dt_util.utcnow())
        self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Select Comfort, Eco, or Sleep temperature."""
        self._controller.async_select_preset(preset_mode)
        self.async_write_ha_state()

    async def async_set_temperature(self, **kwargs) -> None:
        """Set a custom target temperature from the native dial."""
        temperature = kwargs.get("temperature")
        if temperature is not None:
            self._controller.async_set_target_temperature(temperature)
            self.async_write_ha_state()
