"""Diagnostic and optional measurement sensor platform."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
    CONF_CURRENT_SENSOR,
    CONF_ENERGY_SENSOR,
    CONF_POWER_SENSOR,
    DOMAIN,
)
from .controller import RoomController

SCAN_INTERVAL = timedelta(seconds=10)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up diagnostics and selected measurement mirrors."""
    controller: RoomController = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        BathroomHeatingStatusSensor(entry, controller),
        BathroomHeatingRemainingSensor(entry, controller),
    ]
    for key, suffix, label in (
        (CONF_POWER_SENSOR, "power", "Power"),
        (CONF_ENERGY_SENSOR, "energy", "Energy"),
        (CONF_CURRENT_SENSOR, "current", "Current"),
    ):
        source = entry.options.get(key)
        if source:
            entities.append(
                BathroomHeatingSourceSensor(
                    entry, controller, source, suffix, label
                )
            )
    async_add_entities(entities)


class BathroomHeatingBaseSensor(SensorEntity):
    """Common device and identity metadata."""

    _attr_has_entity_name = True

    def __init__(
        self, entry: ConfigEntry, controller: RoomController, suffix: str, name: str
    ) -> None:
        self._controller = controller
        self._attr_unique_id = f"{entry.entry_id}_{suffix}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data["name"],
            manufacturer="Bathroom Heating",
            model="Virtual room thermostat",
        )


class BathroomHeatingStatusSensor(BathroomHeatingBaseSensor):
    """Expose the current human-readable controller status."""

    _attr_icon = "mdi:state-machine"

    def __init__(self, entry: ConfigEntry, controller: RoomController) -> None:
        super().__init__(entry, controller, "status", "Status")

    @property
    def native_value(self) -> str:
        """Return the controller status."""
        return self._controller.status


class BathroomHeatingRemainingSensor(BathroomHeatingBaseSensor):
    """Expose remaining manual heating time in minutes."""

    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:timer-outline"

    def __init__(self, entry: ConfigEntry, controller: RoomController) -> None:
        super().__init__(entry, controller, "remaining_minutes", "Manual time remaining")

    @property
    def native_value(self) -> float:
        """Return remaining manual time, rounded up to whole minutes."""
        until = self._controller.manual_until
        if until is None:
            return 0
        from homeassistant.util import dt as dt_util

        seconds = max(0, (until - dt_util.utcnow()).total_seconds())
        return int((seconds + 59) // 60)


class BathroomHeatingSourceSensor(BathroomHeatingBaseSensor):
    """Mirror an optional user-selected measurement sensor."""

    def __init__(
        self,
        entry: ConfigEntry,
        controller: RoomController,
        source_entity: str,
        suffix: str,
        name: str,
    ) -> None:
        super().__init__(entry, controller, suffix, name)
        self._source_entity = source_entity

    @property
    def available(self) -> bool:
        """Follow source availability."""
        state = self.hass.states.get(self._source_entity)
        return state is not None and state.state not in ("unknown", "unavailable")

    @property
    def native_value(self) -> float | None:
        """Return the numeric source reading."""
        state = self.hass.states.get(self._source_entity)
        if state is None or state.state in ("unknown", "unavailable"):
            return None
        try:
            return float(state.state)
        except (TypeError, ValueError):
            return None

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Preserve the source sensor's unit."""
        state = self.hass.states.get(self._source_entity)
        return state.attributes.get("unit_of_measurement") if state else None

    @property
    def device_class(self):
        """Preserve the source sensor's device class."""
        state = self.hass.states.get(self._source_entity)
        value = state.attributes.get("device_class") if state else None
        if value is None:
            return None
        try:
            return SensorDeviceClass(value)
        except ValueError:
            return None

    @property
    def state_class(self):
        """Preserve the source sensor's state class."""
        state = self.hass.states.get(self._source_entity)
        value = state.attributes.get("state_class") if state else None
        if value is None:
            return None
        try:
            return SensorStateClass(value)
        except ValueError:
            return None
