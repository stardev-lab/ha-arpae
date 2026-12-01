/**
 * ARPAe Emilia-Romagna Meteo — Built-in Home Assistant Lovelace Card
 * Zero external dependencies; auto-registered by the integration.
 */

const CONDITION_ICONS = {
  sunny: "mdi:weather-sunny",
  "clear-night": "mdi:weather-night",
  partlycloudy: "mdi:weather-partly-cloudy",
  cloudy: "mdi:weather-cloudy",
  fog: "mdi:weather-fog",
  rainy: "mdi:weather-rainy",
  pouring: "mdi:weather-pouring",
  snowy: "mdi:weather-snowy",
  "snowy-rainy": "mdi:weather-snowy-rainy",
  "lightning-rainy": "mdi:weather-lightning-rainy",
  hail: "mdi:weather-hail",
  windy: "mdi:weather-windy",
};

const ALERT_COLORS = {
  green: "#2e7d32",
  yellow: "#f9a825",
  orange: "#ef6c00",
  red: "#c62828",
  verde: "#2e7d32",
  giallo: "#f9a825",
  rosso: "#c62828",
};

class ArpaeMeteoCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._dailyForecast = [];
    this._unsubForecast = null;
    this._subscribedEntity = null;
  }

  static getConfigElement() {
    return document.createElement("arpae-meteo-card-editor");
  }

  static getStubConfig(hass) {
    const weatherEntity = Object.keys(hass?.states || {}).find((id) =>
      id.startsWith("weather.arpae_")
    );
    return {
      entity: weatherEntity || "weather.arpae_bologna",
      show_alerts: true,
      show_details: true,
      show_forecast: true,
      show_air_quality: true,
      show_hydro: true,
      show_pollen: true,
      show_coastal: false,
      show_radar: true,
      show_bulletin: false,
    };
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("Please specify a weather entity (e.g. weather.arpae_bologna)");
    }
    this._config = {
      show_alerts: true,
      show_details: true,
      show_forecast: true,
      show_air_quality: true,
      show_hydro: true,
      show_pollen: true,
      show_coastal: false,
      show_radar: true,
      show_bulletin: false,
      ...config,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (
      this._config.entity &&
      this._subscribedEntity !== this._config.entity &&
      hass.connection
    ) {
      this._subscribeForecast();
    }
    this._render();
  }

  disconnectedCallback() {
    if (this._unsubForecast) {
      this._unsubForecast();
      this._unsubForecast = null;
      this._subscribedEntity = null;
    }
  }

  async _subscribeForecast() {
    if (this._unsubForecast) {
      this._unsubForecast();
      this._unsubForecast = null;
    }
    this._subscribedEntity = this._config.entity;
    try {
      this._unsubForecast = await this._hass.connection.subscribeMessage(
        (event) => {
          this._dailyForecast = event?.forecast || [];
          this._render();
        },
        {
          type: "weather/subscribe_forecast",
          forecast_type: "daily",
          entity_id: this._config.entity,
        }
      );
    } catch (_err) {
      this._dailyForecast = [];
    }
  }

  _locationSlug() {
    const ent = (this._config.entity || "").replace(/^weather\./, "");
    // Strip trailing "_meteo" if present from multi-device naming
    return ent.replace(/_meteo$/, "");
  }

  _stateObj(domain, suffix) {
    if (!this._hass) return null;
    const slug = this._locationSlug();
    // 1. Direct match (legacy single-device or same device)
    const direct = this._hass.states[`${domain}.${slug}_${suffix}`];
    if (direct) return direct;
    // 2. Multi-device match: <domain>.<slug>_<category>_<suffix>
    const prefix = `${domain}.${slug}_`;
    const end = `_${suffix}`;
    for (const key of Object.keys(this._hass.states)) {
      if (key.startsWith(prefix) && key.endsWith(end)) {
        return this._hass.states[key];
      }
    }
    return null;
  }

  _fmt(val, unit = "") {
    if (val === undefined || val === null || val === "unknown" || val === "unavailable") {
      return "—";
    }
    return `${val}${unit}`;
  }

  _render() {
    if (!this._hass || !this._config.entity) return;
    const weather = this._hass.states[this._config.entity];
    if (!weather) {
      this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">Entity not found: ${this._config.entity}</div></ha-card>`;
      return;
    }

    const attrs = weather.attributes || {};
    const title = this._config.name || attrs.friendly_name || "ARPAe Meteo";
    const condIcon = CONDITION_ICONS[weather.state] || "mdi:weather-partly-cloudy";

    const alertSensor = this._stateObj("sensor", "alert_level");
    const pm10 = this._stateObj("sensor", "pm10");
    const pm25 = this._stateObj("sensor", "pm25");
    const no2 = this._stateObj("sensor", "no2");
    const o3 = this._stateObj("sensor", "o3");
    const traffic = this._stateObj("sensor", "traffic_restrictions");
    const river = this._stateObj("sensor", "river_level");
    const pollen = this._stateObj("sensor", "pollen_level");
    const wave = this._stateObj("sensor", "wave_height");
    const seaTemp = this._stateObj("sensor", "sea_temperature");
    const tide = this._stateObj("sensor", "tide_level");
    const bathing = this._stateObj("sensor", "bathing_water_quality");
    const radar = this._stateObj("image", "weather_radar");

    const alertLevel = (alertSensor?.state || attrs.alert_level || "green").toLowerCase();
    const alertColor = ALERT_COLORS[alertLevel] || "#2e7d32";

    const forecastHtml = this._config.show_forecast && this._dailyForecast.length
      ? `<div class="section">
          <div class="forecast-grid">
            ${this._dailyForecast.slice(0, 7).map((f) => {
              const dt = new Date(f.datetime);
              const day = dt.toLocaleDateString("it-IT", { weekday: "short", day: "numeric" });
              const ic = CONDITION_ICONS[f.condition] || "mdi:weather-partly-cloudy";
              const hi = f.temperature ?? f.native_temperature;
              const lo = f.templow ?? f.native_templow;
              return `<div class="fc-item">
                <div class="fc-day">${day}</div>
                <ha-icon icon="${ic}"></ha-icon>
                <div class="fc-temp"><b>${this._fmt(hi, "°")}</b> / ${this._fmt(lo, "°")}</div>
              </div>`;
            }).join("")}
          </div>
        </div>`
      : "";

    const alertsHtml = this._config.show_alerts && alertSensor
      ? `<div class="alert-bar" style="border-left: 4px solid ${alertColor};">
          <span class="dot" style="background:${alertColor}"></span>
          <div>
            <strong>Allerta ER (${alertSensor.attributes?.zone_id || ""}): ${alertLevel.toUpperCase()}</strong>
            <div class="sub">${alertSensor.attributes?.title || ""}</div>
          </div>
        </div>`
      : "";

    const detailsHtml = this._config.show_details
      ? `<div class="metrics">
          <div><span>Umidità</span><strong>${this._fmt(attrs.humidity, "%")}</strong></div>
          <div><span>Vento</span><strong>${this._fmt(attrs.wind_speed, " km/h")}</strong></div>
          <div><span>Pressione</span><strong>${this._fmt(attrs.pressure, " hPa")}</strong></div>
          <div><span>Percepita</span><strong>${this._fmt(attrs.apparent_temperature, "°C")}</strong></div>
        </div>`
      : "";

    const aqHtml = this._config.show_air_quality && (pm10 || traffic)
      ? `<div class="section">
          <div class="sec-title">Qualità Aria & Traffico</div>
          <div class="pills">
            ${pm10 ? `<span class="pill">PM10: <b>${this._fmt(pm10.state, " µg/m³")}</b></span>` : ""}
            ${pm25 ? `<span class="pill">PM2.5: <b>${this._fmt(pm25.state, " µg/m³")}</b></span>` : ""}
            ${no2 ? `<span class="pill">NO₂: <b>${this._fmt(no2.state, " µg/m³")}</b></span>` : ""}
            ${o3 ? `<span class="pill">O₃: <b>${this._fmt(o3.state, " µg/m³")}</b></span>` : ""}
            ${traffic ? `<span class="pill" style="border-color:${ALERT_COLORS[traffic.state] || '#888'}">Traffico: <b>${traffic.state}</b></span>` : ""}
          </div>
        </div>`
      : "";

    const hydroHtml = this._config.show_hydro && river
      ? `<div class="section">
          <div class="sec-title">Idrometria — ${river.attributes?.station || "Fiume"}</div>
          <div class="pills">
            <span class="pill">Livello: <b>${this._fmt(river.state, " m")}</b></span>
            <span class="pill">Trend: <b>${this._fmt(river.attributes?.trend)}</b></span>
            <span class="pill" style="border-color:${ALERT_COLORS[river.attributes?.alert_level] || '#2e7d32'}">Stato: <b>${river.attributes?.alert_level || "green"}</b></span>
          </div>
        </div>`
      : "";

    const pollenHtml = this._config.show_pollen && pollen
      ? `<div class="section">
          <div class="sec-title">Pollini — ${pollen.attributes?.station || ""}</div>
          <div class="sub">Livello: <b>${pollen.state}</b> ${pollen.attributes?.dominant_family ? `(${pollen.attributes.dominant_family})` : ""}</div>
          ${pollen.attributes?.summary ? `<div class="sub">${pollen.attributes.summary}</div>` : ""}
        </div>`
      : "";

    const coastalHtml = this._config.show_coastal && (wave || seaTemp || tide || bathing)
      ? `<div class="section">
          <div class="sec-title">Mare & Balneazione</div>
          <div class="pills">
            ${wave ? `<span class="pill">Onde: <b>${this._fmt(wave.state, " m")}</b></span>` : ""}
            ${seaTemp ? `<span class="pill">T. Mare: <b>${this._fmt(seaTemp.state, "°C")}</b></span>` : ""}
            ${tide ? `<span class="pill">Marea: <b>${this._fmt(tide.state, " m")}</b></span>` : ""}
            ${bathing ? `<span class="pill">Balneazione: <b>${this._fmt(bathing.state)}</b></span>` : ""}
          </div>
        </div>`
      : "";

    const radarHtml = this._config.show_radar && radar?.attributes?.entity_picture
      ? `<div class="section">
          <div class="sec-title">Radar Precipitazioni ARPAe</div>
          <img class="radar" src="${radar.attributes.entity_picture}" alt="Radar ARPAe" />
        </div>`
      : "";

    const bulletinHtml = this._config.show_bulletin && attrs.summary_sky
      ? `<div class="section">
          <div class="sec-title">Bollettino Regionale</div>
          <div class="sub">${attrs.summary_sky}</div>
        </div>`
      : "";

    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 16px; font-family: var(--paper-font-body1_-_font-family, sans-serif); }
        .header { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
        .title { font-size: 1.15em; font-weight: 600; }
        .sub { font-size: 0.85em; color: var(--secondary-text-color); margin-top: 2px; }
        .temp-box { display: flex; align-items: center; gap: 8px; font-size: 2em; font-weight: 600; }
        .alert-bar { display: flex; align-items: center; gap: 10px; margin-top: 12px; padding: 8px 10px; background: var(--secondary-background-color); border-radius: 8px; }
        .dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
        .metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 12px; text-align: center; background: var(--secondary-background-color); padding: 8px; border-radius: 8px; }
        .metrics span { display: block; font-size: 0.75em; color: var(--secondary-text-color); }
        .section { margin-top: 14px; border-top: 1px solid var(--divider-color); padding-top: 10px; }
        .sec-title { font-size: 0.85em; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--secondary-text-color); margin-bottom: 6px; }
        .forecast-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(72px, 1fr)); gap: 6px; text-align: center; }
        .fc-item { background: var(--secondary-background-color); padding: 6px 4px; border-radius: 8px; }
        .fc-day { font-size: 0.78em; text-transform: capitalize; }
        .fc-temp { font-size: 0.82em; margin-top: 4px; }
        .pills { display: flex; flex-wrap: wrap; gap: 6px; }
        .pill { font-size: 0.82em; padding: 4px 8px; border-radius: 12px; border: 1px solid var(--divider-color); background: var(--secondary-background-color); }
        .radar { width: 100%; border-radius: 8px; background: #111; }
      </style>
      <ha-card>
        <div class="header">
          <div>
            <div class="title">${title}</div>
            <div class="sub">${attrs.weather_station || "Emilia-Romagna"}</div>
          </div>
          <div class="temp-box">
            <ha-icon icon="${condIcon}" style="--mdc-icon-size: 36px;"></ha-icon>
            <span>${this._fmt(attrs.temperature, "°C")}</span>
          </div>
        </div>
        ${alertsHtml}
        ${detailsHtml}
        ${forecastHtml}
        ${aqHtml}
        ${hydroHtml}
        ${pollenHtml}
        ${coastalHtml}
        ${radarHtml}
        ${bulletinHtml}
      </ha-card>
    `;
  }

  getCardSize() {
    return 6;
  }
}

const EDITOR_SCHEMA = [
  {
    name: "entity",
    required: true,
    selector: {
      entity: {
        domain: "weather",
      },
    },
  },
  {
    name: "name",
    selector: { text: {} },
  },
  { name: "show_alerts", selector: { boolean: {} } },
  { name: "show_details", selector: { boolean: {} } },
  { name: "show_forecast", selector: { boolean: {} } },
  { name: "show_air_quality", selector: { boolean: {} } },
  { name: "show_hydro", selector: { boolean: {} } },
  { name: "show_pollen", selector: { boolean: {} } },
  { name: "show_coastal", selector: { boolean: {} } },
  { name: "show_radar", selector: { boolean: {} } },
  { name: "show_bulletin", selector: { boolean: {} } },
];

const EDITOR_LABELS = {
  entity: "Entità Meteo (ARPAe)",
  name: "Titolo scheda (opzionale)",
  show_alerts: "Allerte Protezione Civile ER",
  show_details: "Dettagli Meteo Attuali",
  show_forecast: "Previsioni Giornaliere (7 giorni)",
  show_air_quality: "Qualità Aria & Traffico",
  show_hydro: "Idrometria / Fiumi",
  show_pollen: "Pollini e Spore",
  show_coastal: "Mare & Balneazione",
  show_radar: "Radar Precipitazioni",
  show_bulletin: "Bollettino Testuale",
};

class ArpaeMeteoCardEditor extends HTMLElement {
  constructor() {
    super();
    this._config = {};
    this._hass = null;
    this._form = null;
  }

  setConfig(config) {
    this._config = {
      show_alerts: true,
      show_details: true,
      show_forecast: true,
      show_air_quality: true,
      show_hydro: true,
      show_pollen: true,
      show_coastal: false,
      show_radar: true,
      show_bulletin: false,
      ...config,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) {
      this._form.hass = hass;
    } else {
      this._render();
    }
  }

  _emitConfig(newConfig) {
    this._config = newConfig;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: this._config },
        bubbles: true,
        composed: true,
      })
    );
  }

  _render() {
    if (!this._config || !this._hass) return;

    if (!this._form) {
      this.innerHTML = "";
      const form = document.createElement("ha-form");
      form.schema = EDITOR_SCHEMA;
      form.computeLabel = (schema) => EDITOR_LABELS[schema.name] || schema.name;
      form.addEventListener("value-changed", (ev) => {
        if (!ev.detail?.value) return;
        this._emitConfig({ ...this._config, ...ev.detail.value });
      });
      this._form = form;
      this.appendChild(form);
    }

    this._form.hass = this._hass;
    this._form.data = this._config;
  }
}

customElements.define("arpae-meteo-card", ArpaeMeteoCard);
customElements.define("arpae-meteo-card-editor", ArpaeMeteoCardEditor);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "arpae-meteo-card",
  name: "ARPAe Emilia-Romagna Meteo",
  description: "Meteo, allerte ER, radar, qualità aria, fiumi, pollini e mare da ARPAe.",
});
