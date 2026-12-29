# Bathroom Heating for Home Assistant

A lightweight, multi-room Home Assistant custom integration for electric heaters controlled by a switch and an external temperature sensor.

> Status: the integration and physical-control behavior have been tested by the project owner. The bundled dashboard card is now in its first implementation pass; its appearance and interaction still need validation in the target Home Assistant frontend.

## Goals

- Configure rooms through Home Assistant Config Flow and Options Flow; no YAML configuration.
- Create one native `climate` entity per configured room.
- Select the heater `switch`, room temperature sensor, and optional power, energy, and current sensors.
- Support multiple independent rooms in one Home Assistant installation.
- Provide a bundled Lovelace card using Home Assistant's native thermostat card for the temperature dial, with room controls, live status, and statistics below it.
- Keep runtime and dependencies lightweight.

## Operating model

### HVAC modes

- `auto`: follow the configured weekly schedule and its target temperature.
- `heat`: manual heating session with a configurable duration (initial default: 45 minutes).
- `off`: explicit stop. Heating must remain stopped until a deliberate new user action.

### Presets

- `comfort`
- `eco`
- `sleep`

Preset temperatures are configurable per room. There is deliberately no Boost preset: the resistive heater always operates at its rated power; a Boost label would not increase its physical output.

### Physical switch priority (non-negotiable)

The physical button on the smart plug is the highest-priority control:

1. A physical transition to ON must cancel any previous mode/session and put the thermostat into manual heating.
2. A physical transition to OFF must immediately stop heating, cancel the current session, and latch an explicit stop. The schedule must not turn the heater back on after this event.
3. A normal ON/OFF cycle commanded by the thermostat's own temperature regulator is not a physical-button action and must not change the selected operating mode or cancel timers.
4. A new deliberate selection of AUTO or MANUAL in Home Assistant may clear the stop latch. A physical ON also clears it by explicitly selecting MANUAL.
5. On Home Assistant startup, the integration must not infer a new manual request merely because the plug is already ON. It must reconcile safely and never energize an OFF plug as an automatic side effect of setup.

**Important implementation constraint:** a state change of a switch entity does not, by itself, prove that its physical button was pressed. The integration must correlate its own service commands with resulting state changes (using Home Assistant context where available and a bounded expected-command tracker as a fallback). If the underlying plug integration cannot distinguish an external physical change from a service command or delayed report, this limitation must be exposed and tested; the integration must fail safe rather than claim reliable physical-button detection.

## Control and safety rules

- The thermostat controls the selected physical switch with hysteresis.
- Minimum ON/OFF times and maximum continuous heating duration are independent safeguards.
- An invalid, unavailable, or stale temperature reading disables heating.
- An unavailable heater switch is reported as a fault; no repeated blind ON commands.
- A physical OFF and explicit OFF mode take priority over schedule and temperature demand.
- After restart, do not automatically resume a heating session unless a deliberate, documented restore policy is later implemented.
- Software safeguards do not replace the heater's own thermal protection, suitable wiring, or a correctly rated smart plug.

## Initial schedule

The first profile will support a daily schedule with an initial example of 19:30–22:30 and a 24.5 °C target. Schedule days, times, and target remain configurable. Overnight ranges must be handled correctly.

## Initial implementation stages

1. Repository contract, integration skeleton, translations, and static validation.
2. Config Flow / Options Flow with entity selectors and validation.
3. Native climate entity and a single-room control loop with explicit command-origin tracking.
4. Multi-room support and optional measurement/diagnostic sensors.
5. Bundled dashboard card with the native thermostat dial, room controls, status, measurements, and history.
6. Dashboard validation on mobile/desktop, daily and monthly energy summaries, final HACS packaging, and documentation.

## Development principles

- Work directly on `main`; use small, reviewable commits.
- Do not modify unrelated repositories or projects.
- Prefer Home Assistant core APIs and avoid heavyweight dependencies.
- Test each stage before adding the next feature.


## Bundled dashboard card

The integration includes its own Lovelace card. It is served and registered automatically when at least one Bathroom Heating config entry is loaded; no separate card repository or `button-card` dependency is required.

Add the card from the dashboard card picker (search for **Bathroom Heating**) or use:

```yaml
type: custom:bathroom-heating-card
entity: climate.your_room_thermostat
```

The `entity` must be the climate entity created by this integration. The card embeds Home Assistant's native thermostat card for the temperature dial and adds AUTO / MANUAL / OFF controls, temperature presets, controller status, available power/current/energy readings, the manual timer, and a 24-hour power history graph when a power sensor is configured.

Daily and monthly energy values are shown using Home Assistant long-term statistics (`change`) when the selected energy sensor exposes a compatible `total` or `total_increasing` state class. The cumulative source reading remains visible as the lifetime meter. These period values depend on Recorder statistics being enabled and available for that sensor.
