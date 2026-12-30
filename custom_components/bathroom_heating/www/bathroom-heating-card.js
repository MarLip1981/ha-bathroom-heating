/* Bathroom Heating dashboard card — bundled with the integration. */
class BathroomHeatingCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._thermostat = null;
    this._historyCard = null;
    this._helpersPromise = null;
    this._built = false;
    this._loading = false;
  }
  static getStubConfig(hass, entities, entitiesFallback) {
    const available = [...(entities || []), ...(entitiesFallback || [])];
    const climate = available.find((entityId) => entityId.startsWith("climate."));
    return { entity: climate || "" };
  }

  static getConfigForm() {
    return {
      schema: [
        {
          name: "entity",
          required: true,
          selector: {
            entity: {
              domain: "climate",
            },
          },
        },
      ],
      computeHelper: (schema) =>
        schema.name === "entity"
          ? "Wybierz encję termostatu utworzoną przez integrację Bathroom Heating."
          : undefined,
    };
  }

  setConfig(config) {
    if (!config || typeof config.entity !== "string" || !config.entity.startsWith("climate.")) {
      throw new Error("Wybierz encję climate integracji Bathroom Heating.");
    }
    this._config = { ...config };
    this._render();
    this._loadEmbeddedCards();
  }
  set hass(hass) {
    this._hass = hass;
    this._render();
    if (this._thermostat) this._thermostat.hass = hass;
    if (this._historyCard) this._historyCard.hass = hass;
    this._loadEmbeddedCards();
  }
  getCardSize() {
    // Masonry sizing uses 50 px units. Measure the rendered card so the
    // dashboard does not place the next card over this long, responsive card.
    const card = this.shadowRoot?.querySelector("ha-card");
    const height = card?.getBoundingClientRect().height || card?.scrollHeight || 400;
    return Math.max(1, Math.ceil(height / 50));
  }

  getGridOptions() {
    // Sections view must follow the actual content height. A fixed row count
    // made the dashboard grid shorter than this card and caused overlap.
    return { columns: 12, rows: "auto", min_columns: 6 };
  }

  _build() {
    if (this._built) return;
    this.shadowRoot.innerHTML = `
      <style>
        :host { display:block; min-width:0; max-width:100%; box-sizing:border-box; color:var(--primary-text-color); }
        ha-card { box-sizing:border-box; max-width:100%; min-width:0; }
        ha-card { overflow:hidden; padding:12px; }
        .heading { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:2px 4px 10px; }
        .heading h2 { margin:0; font-size:1.15rem; font-weight:600; }
        .live { display:flex; align-items:center; gap:7px; color:var(--secondary-text-color); font-size:.82rem; }
        .dot { width:8px; height:8px; border-radius:50%; background:var(--success-color, #43a047); }
        .dot.off { background:var(--disabled-text-color); }
        .thermostat { width:100%; }
        .controls { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-top:12px; }
        .control-group { min-width:0; }
        .group-label { color:var(--secondary-text-color); font-size:.76rem; letter-spacing:.04em; text-transform:uppercase; margin:0 0 7px 2px; }
        .choices { display:flex; flex-wrap:wrap; gap:6px; }
        button { border:1px solid var(--divider-color); border-radius:10px; padding:9px 11px; background:var(--secondary-background-color); color:var(--primary-text-color); font:inherit; font-size:.84rem; cursor:pointer; min-height:38px; }
        button[aria-pressed="true"] { background:var(--primary-color); border-color:var(--primary-color); color:var(--text-primary-color, white); }
        button:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
        .status { display:flex; align-items:flex-start; gap:10px; margin-top:14px; padding:11px 12px; border-radius:12px; background:var(--secondary-background-color); }
        .status-icon { font-size:1.1rem; line-height:1.2; }
        .status-main { min-width:0; }
        .status-title { font-weight:600; font-size:.9rem; }
        .status-detail { color:var(--secondary-text-color); font-size:.8rem; margin-top:3px; overflow-wrap:anywhere; }
        .status.fault { border:1px solid var(--error-color); }
        .stats { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:8px; margin-top:12px; }
        .stat { min-width:0; padding:10px; border-radius:11px; background:var(--secondary-background-color); }
        .stat-label { color:var(--secondary-text-color); font-size:.72rem; }
        .stat-value { margin-top:4px; font-size:1.05rem; font-weight:600; overflow-wrap:anywhere; }
        .energy-periods { display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-top:10px; }
        .energy-periods:empty { display:none; }
        .history { margin-top:12px; }
        .history:empty { display:none; }
        .history-title { margin:14px 2px 6px; font-size:.88rem; font-weight:600; }
        .empty { color:var(--secondary-text-color); font-size:.82rem; padding:10px 2px; }
        @media (max-width:520px) {
          ha-card { padding:9px; }
          .controls { grid-template-columns:1fr; gap:10px; }
          .stats { grid-template-columns:repeat(2,minmax(0,1fr)); }
          .energy-periods { grid-template-columns:1fr 1fr; }
          button { flex:1 1 auto; }
        }
      </style>
      <ha-card>
        <div class="heading">
          <h2 class="title">Ogrzewanie</h2>
          <div class="live"><span class="dot"></span><span class="live-label">Łączenie…</span></div>
        </div>
        <div class="thermostat"></div>
        <div class="controls">
          <section class="control-group">
            <div class="group-label">Tryb pracy</div>
            <div class="choices modes">
              <button data-mode="auto" aria-pressed="false">AUTO</button>
              <button data-mode="heat" aria-pressed="false">RĘCZNY</button>
              <button data-mode="off" aria-pressed="false">WYŁ.</button>
            </div>
          </section>
          <section class="control-group">
            <div class="group-label">Temperatura</div>
            <div class="choices presets">
              <button data-preset="comfort" aria-pressed="false">Komfort</button>
              <button data-preset="eco" aria-pressed="false">ECO</button>
              <button data-preset="sleep" aria-pressed="false">Noc</button>
            </div>
          </section>
        </div>
        <div class="status">
          <div class="status-icon">●</div>
          <div class="status-main">
            <div class="status-title">Status regulatora</div>
            <div class="status-detail">Oczekiwanie na dane…</div>
          </div>
        </div>
        <div class="stats"></div>
        <div class="energy-periods"></div>
        <div class="history"></div>
      </ha-card>`;
    this.shadowRoot.querySelectorAll("[data-mode]").forEach((button) => {
      button.addEventListener("click", () => this._setMode(button.dataset.mode));
    });
    this.shadowRoot.querySelectorAll("[data-preset]").forEach((button) => {
      button.addEventListener("click", () => this._setPreset(button.dataset.preset));
    });
    this._built = true;
  }

  async _loadEmbeddedCards() {
    if (!this._config || !this._hass || this._loading || this._thermostat) return;
    this._loading = true;
    try {
      if (!this._helpersPromise) this._helpersPromise = window.loadCardHelpers();
      const helpers = await this._helpersPromise;
      const thermostat = await helpers.createCardElement({
        type: "thermostat",
        entity: this._config.entity,
        name: this._hass.states[this._config.entity]?.attributes?.friendly_name || "Termostat",
      });
      this._thermostat = thermostat;
      const slot = this.shadowRoot.querySelector(".thermostat");
      if (slot) slot.replaceChildren(thermostat);
      thermostat.hass = this._hass;
      const powerEntity = this._findRelatedEntity("_power");
      if (powerEntity) {
        const history = await helpers.createCardElement({
          type: "history-graph",
          title: "Historia poboru mocy",
          hours_to_show: 24,
          refresh_interval: 60,
          entities: [{ entity: powerEntity }],
        });
        this._historyCard = history;
        const historySlot = this.shadowRoot.querySelector(".history");
        if (historySlot) {
          const label = document.createElement("div");
          label.className = "history-title";
          label.textContent = "Ostatnie 24 godziny";
          historySlot.replaceChildren(label, history);
        }
        history.hass = this._hass;
      }
      const energyEntity = this._findRelatedEntity("_energy");
      const energyState = energyEntity && this._hass.states[energyEntity];
      const energyClass = energyState?.attributes?.state_class;
      if (energyEntity && ["total", "total_increasing"].includes(energyClass)) {
        const periodConfigs = [
          {
            type: "statistic",
            entity: energyEntity,
            name: "Zużycie dzisiaj",
            stat_type: "change",
            period: { calendar: { period: "day" } },
          },
          {
            type: "statistic",
            entity: energyEntity,
            name: "Zużycie w tym miesiącu",
            stat_type: "change",
            period: { calendar: { period: "month" } },
          },
        ];
        const periodCards = await Promise.all(
          periodConfigs.map((config) => helpers.createCardElement(config))
        );
        const periodSlot = this.shadowRoot.querySelector(".energy-periods");
        if (periodSlot) periodSlot.replaceChildren(...periodCards);
        this._energyPeriodCards = periodCards;
        periodCards.forEach((card) => { card.hass = this._hass; });
      }
    } catch (error) {
      console.error("Bathroom Heating: nie udało się załadować natywnego termostatu", error);
      const slot = this.shadowRoot.querySelector(".thermostat");
      if (slot) slot.innerHTML = '<div class="empty">Nie udało się załadować natywnej karty termostatu. Sprawdź konsolę przeglądarki.</div>';
    } finally {
      this._loading = false;
      this._render();
    }
  }

  _findRelatedEntity(suffix) {
    // Measurement source IDs are exposed by our climate entity from the
    // exact selectors saved in the integration options. This avoids relying
    // on the frontend's optional entity-registry cache being present.
    const climate = this._hass?.states?.[this._config.entity];
    const attrs = climate?.attributes || {};
    const configuredSources = {
      "_power": attrs.power_sensor,
      "_energy": attrs.energy_sensor,
      "_current": attrs.current_sensor,
    };
    if (configuredSources[suffix]) return configuredSources[suffix];

    // Diagnostic entities created by this integration (for example the
    // remaining manual timer) can still be resolved through entity registry.
    const registry = this._hass?.entities;
    const climateEntity = registry?.[this._config.entity];
    if (!registry || !climateEntity?.device_id) return null;
    for (const [entityId, item] of Object.entries(registry)) {
      if (item.device_id === climateEntity.device_id && item.unique_id?.endsWith(suffix)) return entityId;
    }
    return null;
  }

  _setMode(mode) {
    if (!this._hass || !this._config) return;
    this._hass.callService("climate", "set_hvac_mode", { entity_id: this._config.entity, hvac_mode: mode });
  }

  _setPreset(preset) {
    if (!this._hass || !this._config) return;
    this._hass.callService("climate", "set_preset_mode", { entity_id: this._config.entity, preset_mode: preset });
  }

  _formatState(entityId, fallback = "—") {
    const state = entityId && this._hass?.states?.[entityId];
    if (!state || ["unknown", "unavailable"].includes(state.state)) return fallback;
    const unit = state.attributes?.unit_of_measurement;
    return state.state + (unit ? " " + unit : "");
  }

  _render() {
    if (!this._config || !this._hass) return;
    this._build();
    const climate = this._hass.states[this._config.entity];
    const title = climate?.attributes?.friendly_name || "Ogrzewanie";
    this.shadowRoot.querySelector(".title").textContent = title;
    const mode = climate?.state || "unknown";
    const attrs = climate?.attributes || {};
    const switchEntity = attrs.physical_switch;
    const switchState = switchEntity ? this._hass.states[switchEntity]?.state : null;
    const isHeating = switchState === "on";
    this.shadowRoot.querySelector(".dot").classList.toggle("off", !isHeating);
    this.shadowRoot.querySelector(".live-label").textContent =
      isHeating ? "Grzałka pracuje" : mode === "off" ? "Ogrzewanie wyłączone" : "Czuwanie";
    this.shadowRoot.querySelectorAll("[data-mode]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    });
    this.shadowRoot.querySelectorAll("[data-preset]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.preset === attrs.preset_mode));
    });
    const status = this.shadowRoot.querySelector(".status");
    status.classList.toggle("fault", Boolean(attrs.fault));
    this.shadowRoot.querySelector(".status-icon").textContent = attrs.fault ? "!" : isHeating ? "●" : "○";
    this.shadowRoot.querySelector(".status-title").textContent = attrs.fault ? "Uwaga — zabezpieczenie" : "Status regulatora";
    this.shadowRoot.querySelector(".status-detail").textContent = attrs.fault || attrs.status || "Brak informacji o stanie regulatora";

    const values = [
      ["Moc", this._formatState(this._findRelatedEntity("_power"))],
      ["Energia łącznie", this._formatState(this._findRelatedEntity("_energy"))],
      ["Prąd", this._formatState(this._findRelatedEntity("_current"))],
      ["Ręczny timer", this._formatState(this._findRelatedEntity("_remaining_minutes"), "0 min")],
    ];
    const stats = this.shadowRoot.querySelector(".stats");
    stats.replaceChildren();
    for (const [label, value] of values) {
      const item = document.createElement("div");
      item.className = "stat";
      const caption = document.createElement("div");
      caption.className = "stat-label";
      caption.textContent = label;
      const reading = document.createElement("div");
      reading.className = "stat-value";
      reading.textContent = value;
      item.append(caption, reading);
      stats.append(item);
    }
    if (this._thermostat) this._thermostat.hass = this._hass;
    if (this._historyCard) this._historyCard.hass = this._hass;
    this._energyPeriodCards?.forEach((card) => { card.hass = this._hass; });
  }
}
// Home Assistant 2026.8+ may replace window.customElements during startup
// with its scoped-registry polyfill. If this module runs before that swap, the
// initial definition becomes invisible to Lovelace. Re-define on the active
// registry after the HA element appears or when a bounded fallback poll detects
// that the registry object has changed.
const bathroomHeatingInitialRegistry = customElements;
const bathroomHeatingPendingDefinitions = new Map();
let bathroomHeatingRegistryPolls = 0;
let bathroomHeatingRegistryWatcherStarted = false;

const checkBathroomHeatingRegistry = () => {
  const activeRegistry = window.customElements;
  if (activeRegistry === bathroomHeatingInitialRegistry) {
    // No registry swap: once HA itself is defined, there is nothing left to wait for.
    if (bathroomHeatingInitialRegistry.get("home-assistant")) {
      bathroomHeatingPendingDefinitions.clear();
    }
    return;
  }

  for (const [name, constructor] of bathroomHeatingPendingDefinitions) {
    if (activeRegistry.get(name)) {
      bathroomHeatingPendingDefinitions.delete(name);
      continue;
    }
    try {
      activeRegistry.define(name, constructor);
      bathroomHeatingPendingDefinitions.delete(name);
      console.info(
        `Bathroom Heating: ponownie zarejestrowano ${name} po zmianie rejestru customElements.`
      );
    } catch (error) {
      console.warn(`Bathroom Heating: ponowna rejestracja ${name} nie powiodła się.`, error);
    }
  }
};

const watchBathroomHeatingRegistry = () => {
  if (
    bathroomHeatingRegistryWatcherStarted ||
    bathroomHeatingInitialRegistry.get("home-assistant")
  ) {
    return;
  }
  bathroomHeatingRegistryWatcherStarted = true;

  // This signal is fast when the active registry is already HA's polyfilled one.
  // If the registry is replaced after this module runs, the bounded poll catches it.
  bathroomHeatingInitialRegistry
    .whenDefined("home-assistant")
    .then(checkBathroomHeatingRegistry)
    .catch(() => undefined);

  const poll = () => {
    if (!bathroomHeatingPendingDefinitions.size || bathroomHeatingRegistryPolls >= 30) {
      bathroomHeatingPendingDefinitions.clear();
      return;
    }
    bathroomHeatingRegistryPolls += 1;
    window.setTimeout(() => {
      checkBathroomHeatingRegistry();
      poll();
    }, 1000);
  };
  poll();
};

const defineBathroomHeatingElement = (name, constructor) => {
  try {
    if (!bathroomHeatingInitialRegistry.get(name)) {
      bathroomHeatingInitialRegistry.define(name, constructor);
      bathroomHeatingPendingDefinitions.set(name, constructor);
      watchBathroomHeatingRegistry();
    }
  } catch (error) {
    console.warn(`Bathroom Heating: rejestracja elementu ${name} nie powiodła się.`, error);
  }
};

defineBathroomHeatingElement("bathroom-heating-card", BathroomHeatingCard);

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "bathroom-heating-card")) {
  window.customCards.push({
    type: "bathroom-heating-card",
    name: "Bathroom Heating",
    description: "Sterowanie termostatem, tryby pracy, status i statystyki ogrzewania.",
    preview: false,
  });
}
