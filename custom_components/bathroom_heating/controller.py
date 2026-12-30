"""Runtime controller for one independently heated room."""

from __future__ import annotations

from datetime import datetime, time, timedelta
import logging

from homeassistant.core import Context, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    CONF_HEATER_SWITCH,
    CONF_TEMPERATURE_SENSOR,
    CONF_POWER_SENSOR,
    CONF_ENERGY_SENSOR,
    CONF_CURRENT_SENSOR,
    DEFAULT_COMFORT_TEMPERATURE,
    DEFAULT_ECO_TEMPERATURE,
    DEFAULT_MANUAL_DURATION,
    DEFAULT_SCHEDULE_END,
    DEFAULT_SCHEDULE_START,
    DEFAULT_SLEEP_TEMPERATURE,
    CONF_SCHEDULE_ENABLED, CONF_SCHEDULE_START, CONF_SCHEDULE_END,
    CONF_COMFORT_TEMPERATURE, CONF_ECO_TEMPERATURE, CONF_SLEEP_TEMPERATURE,
    CONF_MANUAL_DURATION, CONF_HYSTERESIS, CONF_MINIMUM_ON_TIME,
    CONF_MINIMUM_OFF_TIME, CONF_MAX_CONTINUOUS_ON_TIME,
    CONF_MIN_TARGET_TEMPERATURE, CONF_MAX_TARGET_TEMPERATURE,
    DEFAULT_SCHEDULE_ENABLED, DEFAULT_HYSTERESIS, DEFAULT_MINIMUM_ON_TIME,
    DEFAULT_MINIMUM_OFF_TIME, DEFAULT_MAX_CONTINUOUS_ON_TIME,
    DEFAULT_MIN_TARGET_TEMPERATURE, DEFAULT_MAX_TARGET_TEMPERATURE,
)

_LOGGER = logging.getLogger(__name__)
TICK_INTERVAL = timedelta(seconds=10)
OWN_CONTEXT_TTL = timedelta(seconds=5)
TEMPERATURE_MAX_AGE = timedelta(minutes=15)


class RoomController:
    """Control a heater switch while preserving external user overrides."""

    def __init__(self, hass: HomeAssistant, entry) -> None:
        self.hass = hass
        self.entry = entry
        self.switch_entity = entry.options.get(
            CONF_HEATER_SWITCH, entry.data[CONF_HEATER_SWITCH]
        )
        self.temperature_entity = entry.options.get(
            CONF_TEMPERATURE_SENSOR, entry.data[CONF_TEMPERATURE_SENSOR]
        )

        options = entry.options
        # Keep the explicitly selected plug telemetry entity IDs available to
        # the climate entity and dashboard card. Never guess sensor IDs. 
        self.power_entity = options.get(CONF_POWER_SENSOR)
        self.energy_entity = options.get(CONF_ENERGY_SENSOR)
        self.current_entity = options.get(CONF_CURRENT_SENSOR)
        self.hvac_mode = "off"
        self.preset_mode = "comfort"
        self.minimum_target_temperature = float(options.get(
            CONF_MIN_TARGET_TEMPERATURE, DEFAULT_MIN_TARGET_TEMPERATURE
        ))
        self.maximum_target_temperature = float(options.get(
            CONF_MAX_TARGET_TEMPERATURE, DEFAULT_MAX_TARGET_TEMPERATURE
        ))
        self.target_temperature = float(options.get(
            CONF_COMFORT_TEMPERATURE, DEFAULT_COMFORT_TEMPERATURE
        ))
        self.hysteresis = float(options.get(CONF_HYSTERESIS, DEFAULT_HYSTERESIS))
        self.minimum_on_time = timedelta(seconds=int(options.get(
            CONF_MINIMUM_ON_TIME, DEFAULT_MINIMUM_ON_TIME
        )))
        self.minimum_off_time = timedelta(seconds=int(options.get(
            CONF_MINIMUM_OFF_TIME, DEFAULT_MINIMUM_OFF_TIME
        )))
        self.maximum_continuous_on_time = timedelta(minutes=int(options.get(
            CONF_MAX_CONTINUOUS_ON_TIME, DEFAULT_MAX_CONTINUOUS_ON_TIME
        )))
        self.manual_duration = timedelta(minutes=int(options.get(
            CONF_MANUAL_DURATION, DEFAULT_MANUAL_DURATION
        )))
        self.schedule_start = time.fromisoformat(options.get(
            CONF_SCHEDULE_START, DEFAULT_SCHEDULE_START
        ))
        self.schedule_end = time.fromisoformat(options.get(
            CONF_SCHEDULE_END, DEFAULT_SCHEDULE_END
        ))
        self.schedule_enabled = bool(options.get(
            CONF_SCHEDULE_ENABLED, DEFAULT_SCHEDULE_ENABLED
        ))
        self._preset_temperatures = {
            "comfort": float(options.get(CONF_COMFORT_TEMPERATURE, DEFAULT_COMFORT_TEMPERATURE)),
            "eco": float(options.get(CONF_ECO_TEMPERATURE, DEFAULT_ECO_TEMPERATURE)),
            "sleep": float(options.get(CONF_SLEEP_TEMPERATURE, DEFAULT_SLEEP_TEMPERATURE)),
        }

        self.status = "Uruchamianie"
        self.fault: str | None = None
        self.manual_until: datetime | None = None
        self.heater_on_since: datetime | None = None
        self.heater_off_since: datetime | None = dt_util.utcnow()
        self.stop_latched = True
        self._own_contexts: dict[str, tuple[str, datetime]] = {}
        self._unsubscribers = []

    @property
    def preset_temperatures(self) -> dict[str, float]:
        """Configured target temperatures for the available presets."""
        return self._preset_temperatures

    @property
    def is_heater_on(self) -> bool:
        """Return the reported physical switch state."""
        state = self.hass.states.get(self.switch_entity)
        return state is not None and state.state == "on"

    @property
    def current_temperature(self) -> float | None:
        """Return a valid room temperature, or None when unavailable."""
        state = self.hass.states.get(self.temperature_entity)
        if state is None or state.state in ("unknown", "unavailable"):
            return None
        try:
            value = float(state.state)
        except (TypeError, ValueError):
            return None
        if not -20 <= value <= 60:
            return None
        last_reported = getattr(state, "last_reported", state.last_updated)
        if dt_util.utcnow() - last_reported > TEMPERATURE_MAX_AGE:
            return None
        return value

    async def async_start(self) -> None:
        """Start listeners and safely reconcile the physical switch."""
        self._unsubscribers.append(
            async_track_state_change_event(
                self.hass, [self.switch_entity], self._async_switch_changed
            )
        )
        self._unsubscribers.append(
            async_track_time_interval(self.hass, self._async_tick, TICK_INTERVAL)
        )

        # A persisted ON state is not proof of a fresh physical-button press.
        # Start fail-safe and never resume an old heating request implicitly.
        self.hvac_mode = "off"
        self.stop_latched = True
        if self.is_heater_on:
            await self.async_set_heater(False)
        self.status = "Wyłączone — bezpieczny start"

    async def async_stop(self) -> None:
        """Remove listeners when the config entry unloads."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()

    @callback
    def _async_switch_changed(self, event: Event) -> None:
        """Treat non-controller switch transitions as external user commands."""
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        if old_state is None or new_state is None or old_state.state == new_state.state:
            return
        if new_state.state not in ("on", "off"):
            self.fault = "Gniazdko jest niedostępne"
            self.status = self.fault
            return

        now = dt_util.utcnow()
        self._prune_own_contexts(now)
        context = new_state.context
        expected = self._own_contexts.get(context.id)
        if expected is None and context.parent_id:
            expected = self._own_contexts.get(context.parent_id)

        if expected and expected[0] == new_state.state and expected[1] >= now:
            self._own_contexts.pop(context.id, None)
            self.fault = None
            self._update_switch_timestamps(new_state.state, now)
            return

        # Some device integrations do not preserve service context on the
        # reported state. Use a short-lived, exact-target fallback. A state
        # change to the opposite value is never swallowed by this fallback.
        fallback = next(
            (
                key for key, (target, expires) in self._own_contexts.items()
                if target == new_state.state and expires >= now
            ),
            None,
        )
        if fallback is not None:
            self._own_contexts.pop(fallback, None)
            self.fault = None
            self._update_switch_timestamps(new_state.state, now)
            return

        # Home Assistant cannot universally identify a physical button press.
        # Unknown-origin changes are treated as an explicit external override.
        self._update_switch_timestamps(new_state.state, now)
        self.fault = None
        if new_state.state == "on":
            self.hvac_mode = "heat"
            self.stop_latched = False
            self.manual_until = now + self.manual_duration
            self.status = "Ręczne dogrzewanie — uruchomione z gniazdka"
        else:
            self.hvac_mode = "off"
            self.manual_until = None
            self.stop_latched = True
            self.status = "STOP — wyłączono przyciskiem gniazdka"

    def _prune_own_contexts(self, now: datetime) -> None:
        """Discard command contexts that were not observed in time."""
        self._own_contexts = {
            key: value for key, value in self._own_contexts.items()
            if value[1] >= now
        }

    def _update_switch_timestamps(self, state: str, now: datetime) -> None:
        """Track actual relay transitions for minimum-cycle and safety limits."""
        if state == "on":
            self.heater_on_since = now
            self.heater_off_since = None
        else:
            self.heater_off_since = now
            self.heater_on_since = None

    async def async_set_heater(self, turn_on: bool) -> None:
        """Command the physical switch and tag the service call context."""
        current = self.hass.states.get(self.switch_entity)
        desired = "on" if turn_on else "off"
        if current is None or current.state in ("unknown", "unavailable"):
            self.fault = "Gniazdko jest niedostępne"
            self.status = self.fault
            return
        if current.state == desired:
            return

        context = Context()
        self._own_contexts[context.id] = (desired, dt_util.utcnow() + OWN_CONTEXT_TTL)
        try:
            await self.hass.services.async_call(
                "switch",
                "turn_on" if turn_on else "turn_off",
                {"entity_id": self.switch_entity},
                blocking=True,
                context=context,
            )
        except Exception:
            self._own_contexts.pop(context.id, None)
            self.fault = "Nie udało się sterować gniazdkiem"
            self.status = self.fault
            _LOGGER.exception("Failed to command heater switch %s", self.switch_entity)

    def async_select_mode(self, mode: str) -> None:
        """Select AUTO, MANUAL, or OFF from the climate entity."""
        now = dt_util.utcnow()
        if mode == "off":
            self.hvac_mode = "off"
            self.manual_until = None
            self.stop_latched = True
            self.status = "STOP — wyłączone ręcznie"
        elif mode == "heat":
            self.hvac_mode = "heat"
            self.stop_latched = False
            self.manual_until = now + self.manual_duration
            self.status = "Ręczne dogrzewanie"
        elif mode == "auto":
            self.hvac_mode = "auto"
            self.manual_until = None
            self.stop_latched = False
            self.status = "Tryb automatyczny"
        else:
            raise ValueError(f"Unsupported HVAC mode: {mode}")

    def async_select_preset(self, preset: str) -> None:
        """Select a temperature preset."""
        if preset not in self.preset_temperatures:
            raise ValueError(f"Unsupported preset: {preset}")
        self.preset_mode = preset
        self.target_temperature = self.preset_temperatures[preset]

    def async_set_target_temperature(self, temperature: float) -> None:
        """Set a custom target temperature."""
        self.target_temperature = max(
            self.minimum_target_temperature,
            min(self.maximum_target_temperature, float(temperature)),
        )
        self.preset_mode = None

    def _schedule_active(self, now: datetime) -> bool:
        """Check a daily schedule, including ranges crossing midnight."""
        if not self.schedule_enabled:
            return False
        current = dt_util.as_local(now).time().replace(tzinfo=None)
        if self.schedule_start <= self.schedule_end:
            return self.schedule_start <= current < self.schedule_end
        return current >= self.schedule_start or current < self.schedule_end

    async def _async_tick(self, now: datetime) -> None:
        """Run safety checks and the thermostat hysteresis loop."""
        switch_state = self.hass.states.get(self.switch_entity)
        if switch_state is None or switch_state.state in ("unknown", "unavailable"):
            self.fault = "Gniazdko jest niedostępne"
            self.status = self.fault
            return
        if self.fault == "Gniazdko jest niedostępne":
            self.fault = None

        if self.hvac_mode == "heat" and self.manual_until and now >= self.manual_until:
            self.hvac_mode = "off"
            self.manual_until = None
            self.stop_latched = True
            self.status = f"Koniec {int(self.manual_duration.total_seconds() // 60)}-minutowego dogrzewania"
            await self.async_set_heater(False)
            return

        if self.hvac_mode == "auto" and not self._schedule_active(now):
            self.status = "AUTO — poza harmonogramem"
            await self.async_set_heater(False)
            return

        if self.hvac_mode == "off" or self.stop_latched:
            await self.async_set_heater(False)
            return

        temperature = self.current_temperature
        if temperature is None:
            self.fault = "Brak aktualnego odczytu temperatury"
            self.status = self.fault
            await self.async_set_heater(False)
            return
        if self.fault == "Brak aktualnego odczytu temperatury":
            self.fault = None

        if self.heater_on_since and self.is_heater_on:
            if now - self.heater_on_since >= self.maximum_continuous_on_time:
                self.hvac_mode = "off"
                self.manual_until = None
                self.stop_latched = True
                self.fault = f"Przekroczono limit {int(self.maximum_continuous_on_time.total_seconds() // 60)} minut ciągłego grzania"
                self.status = self.fault
                await self.async_set_heater(False)
                return

        should_heat = self.is_heater_on
        if temperature <= self.target_temperature - self.hysteresis:
            should_heat = True
        elif temperature >= self.target_temperature + self.hysteresis:
            should_heat = False

        if should_heat == self.is_heater_on:
            self.status = (
                "Grzanie — regulator utrzymuje temperaturę"
                if self.is_heater_on else "Oczekiwanie — temperatura osiągnięta"
            )
            return

        if should_heat and self.heater_off_since:
            if now - self.heater_off_since < self.minimum_off_time:
                self.status = "Oczekiwanie na minimalny czas wyłączenia"
                return
        if not should_heat and self.heater_on_since:
            if now - self.heater_on_since < self.minimum_on_time:
                self.status = "Grzanie — minimalny czas załączenia"
                return

        await self.async_set_heater(should_heat)
        if self.fault is None:
            self.status = "Grzanie" if should_heat else "Regulator wyłączył grzałkę"
