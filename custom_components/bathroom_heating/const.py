"""Constants for the Bathroom Heating integration."""

DOMAIN = "bathroom_heating"
PLATFORMS = ["climate", "sensor"]

CONF_HEATER_SWITCH = "heater_switch"
CONF_TEMPERATURE_SENSOR = "temperature_sensor"
CONF_POWER_SENSOR = "power_sensor"
CONF_ENERGY_SENSOR = "energy_sensor"
CONF_CURRENT_SENSOR = "current_sensor"

DEFAULT_MANUAL_DURATION = 45
DEFAULT_SCHEDULE_START = "19:30"
DEFAULT_SCHEDULE_END = "22:30"
DEFAULT_COMFORT_TEMPERATURE = 24.5
DEFAULT_ECO_TEMPERATURE = 20.0
DEFAULT_SLEEP_TEMPERATURE = 18.0
