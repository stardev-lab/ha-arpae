/**
 * ARPAe Emilia-Romagna Meteo — Built-in Home Assistant Lovelace Card
 * Zero external dependencies; auto-registered by the integration.
 */

const PLATFORM = "arpae_meteo";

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

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function safeColor(level, fallback = "#757575") {
  const key = String(level ?? "").toLowerCase();
  return ALERT_COLORS[key] || fallback;
}

function safeImageUrl(url) {
  if (typeof url !== "string") return null;
  const trimmed = url.trim();
  if (trimmed.startsWith("/") || trimmed.startsWith("https://") || trimmed.startsWith("http://")) {
    return escapeHtml(trimmed);
  }
  return null;
}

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
    let weatherEntity = null;
    if (hass?.entities) {
      const match = Object.values(hass.entities).find(
        (e) => e?.platform === PLATFORM && e?.entity_id?.startsWith("weather.")
      );
      weatherEntity = match?.entity_id || null;
    }
    if (!weatherEntity && hass?.states) {
      weatherEntity = Object.keys(hass.states).find((id) => id.startsWith("weather."));
    }
    return {
      entity: weatherEntity || "weather.arpae_bologna_meteo",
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
      throw new Error("Please specify a weather entity (e.g. weather.arpae_bologna_meteo)");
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

  _getRelatedDeviceIds() {
    const ids = new Set();
    const entities = this._hass?.entities;
    const devices = this._hass?.devices;
    const weatherMeta = entities?.[this._config.entity];
    const hubDeviceId = weatherMeta?.device_id;
    if (!hubDeviceId) return ids;

    ids.add(hubDeviceId);
    if (devices) {
      for (const dev of Object.values(devices)) {
        if (dev && (dev.id === hubDeviceId || dev.via_device_id === hubDeviceId)) {
          ids.add(dev.id);
        }
      }
    }
    return ids;
  }

  _stateObj(domain, translationKey) {
    if (!this._hass) return null;
    const entities = this._hass.entities;
    if (entities) {
      const relatedDevices = this._getRelatedDeviceIds();
      const prefix = `${domain}.`;
      let fallbackEntityId = null;

      for (const meta of Object.values(entities)) {
        if (
          !meta ||
          meta.platform !== PLATFORM ||
          meta.translation_key !== translationKey ||
          !meta.entity_id?.startsWith(prefix)
        ) {
          continue;
        }
        if (relatedDevices.size > 0) {
          if (relatedDevices.has(meta.device_id)) {
            return this._hass.states[meta.entity_id] || null;
          }
        } else if (!fallbackEntityId) {
          fallbackEntityId = meta.entity_id;
        }
      }
      if (fallbackEntityId) {
        return this._hass.states[fallbackEntityId] || null;
      }
    }
    return null;
  }

  _fmt(val, unit = "") {
    if (val === undefined || val === null || val === "unknown" || val === "unavailable") {
      return "—";
    }
    return escapeHtml(`${val}${unit}`);
  }

  _render() {
    if (!this._hass || !this._config.entity) return;
    const weather = this._hass.states[this._config.entity];
    if (!weather) {
      this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">Entity not found: ${escapeHtml(this._config.entity)}</div></ha-card>`;
      return;
    }

    const attrs = weather.attributes || {};
    const title = escapeHtml(this._config.name || attrs.friendly_name || "ARPAe Meteo");
    const weatherStation = escapeHtml(attrs.weather_station || "Emilia-Romagna");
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

    const rawAlertState = alertSensor?.state ?? attrs.alert_level;
    const alertKnown =
      rawAlertState && rawAlertState !== "unknown" && rawAlertState !== "unavailable";
    const alertLevelText = alertKnown ? escapeHtml(String(rawAlertState).toUpperCase()) : "—";
    const alertColor = safeColor(alertKnown ? rawAlertState : "");

    const forecastHtml =
      this._config.show_forecast && this._dailyForecast.length
        ? `<div class="section">
          <div class="forecast-grid">
            ${this._dailyForecast
              .slice(0, 7)
              .map((f) => {
                const dt = new Date(f.datetime);
                const day = escapeHtml(
                  dt.toLocaleDateString("it-IT", { weekday: "short", day: "numeric" })
                );
                const ic = CONDITION_ICONS[f.condition] || "mdi:weather-partly-cloudy";
                const hi = f.temperature ?? f.native_temperature;
                const lo = f.templow ?? f.native_templow;
                return `<div class="fc-item">
                <div class="fc-day">${day}</div>
                <ha-icon icon="${ic}"></ha-icon>
                <div class="fc-temp"><b>${this._fmt(hi, "°")}</b> / ${this._fmt(lo, "°")}</div>
              </div>`;
              })
              .join("")}
          </div>
        </div>`
        : "";

    const alertZone = escapeHtml(alertSensor?.attributes?.zone_id || "");
    const alertTitle = escapeHtml(alertSensor?.attributes?.title || "");
    const alertsHtml =
      this._config.show_alerts && alertSensor
        ? `<div class="alert-bar" style="border-left: 4px solid ${alertColor};">
          <span class="dot" style="background:${alertColor}"></span>
          <div>
            <strong>Allerta ER (${alertZone}): ${alertLevelText}</strong>
            <div class="sub">${alertTitle}</div>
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

    const trafficColor = safeColor(traffic?.state, "#888");
    const aqHtml =
      this._config.show_air_quality && (pm10 || pm25 || no2 || o3 || traffic)
        ? `<div class="section">
          <div class="sec-title">Qualità Aria &amp; Traffico</div>
          <div class="pills">
            ${pm10 ? `<span class="pill">PM10: <b>${this._fmt(pm10.state, " µg/m³")}</b></span>` : ""}
            ${pm25 ? `<span class="pill">PM2.5: <b>${this._fmt(pm25.state, " µg/m³")}</b></span>` : ""}
            ${no2 ? `<span class="pill">NO₂: <b>${this._fmt(no2.state, " µg/m³")}</b></span>` : ""}
            ${o3 ? `<span class="pill">O₃: <b>${this._fmt(o3.state, " µg/m³")}</b></span>` : ""}
            ${traffic ? `<span class="pill" style="border-color:${trafficColor}">Traffico: <b>${this._fmt(traffic.state)}</b></span>` : ""}
          </div>
        </div>`
        : "";

    const riverStation = escapeHtml(river?.attributes?.station || "Fiume");
    const riverAlertLevel = river?.attributes?.alert_level;
    const riverColor = safeColor(riverAlertLevel);
    const hydroHtml =
      this._config.show_hydro && river
        ? `<div class="section">
          <div class="sec-title">Idrometria — ${riverStation}</div>
          <div class="pills">
            <span class="pill">Livello: <b>${this._fmt(river.state, " m")}</b></span>
            <span class="pill">Trend: <b>${this._fmt(river.attributes?.trend)}</b></span>
            <span class="pill" style="border-color:${riverColor}">Stato: <b>${this._fmt(riverAlertLevel)}</b></span>
          </div>
        </div>`
        : "";

    const pollenStation = escapeHtml(pollen?.attributes?.station || "");
    const pollenFamily = pollen?.attributes?.dominant_family
      ? `(${escapeHtml(pollen.attributes.dominant_family)})`
      : "";
    const pollenSummary = pollen?.attributes?.summary
      ? `<div class="sub">${escapeHtml(pollen.attributes.summary)}</div>`
      : "";
    const pollenHtml =
      this._config.show_pollen && pollen
        ? `<div class="section">
          <div class="sec-title">Pollini — ${pollenStation}</div>
          <div class="sub">Livello: <b>${this._fmt(pollen.state)}</b> ${pollenFamily}</div>
          ${pollenSummary}
        </div>`
        : "";

    const coastalHtml =
      this._config.show_coastal && (wave || seaTemp || tide || bathing)
        ? `<div class="section">
          <div class="sec-title">Mare &amp; Balneazione</div>
          <div class="pills">
            ${wave ? `<span class="pill">Onde: <b>${this._fmt(wave.state, " m")}</b></span>` : ""}
            ${seaTemp ? `<span class="pill">T. Mare: <b>${this._fmt(seaTemp.state, "°C")}</b></span>` : ""}
            ${tide ? `<span class="pill">Marea: <b>${this._fmt(tide.state, " m")}</b></span>` : ""}
            ${bathing ? `<span class="pill">Balneazione: <b>${this._fmt(bathing.state)}</b></span>` : ""}
          </div>
        </div>`
        : "";

    const radarSrc = safeImageUrl(radar?.attributes?.entity_picture);
    const radarHtml =
      this._config.show_radar && radarSrc
        ? `<div class="section">
          <div class="sec-title">Radar Precipitazioni ARPAe</div>
          <img class="radar" src="${radarSrc}" alt="Radar ARPAe" />
        </div>`
        : "";

    const bulletinHtml =
      this._config.show_bulletin && attrs.summary_sky
        ? `<div class="section">
          <div class="sec-title">Bollettino Regionale</div>
          <div class="sub">${escapeHtml(attrs.summary_sky)}</div>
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
            <div class="sub">${weatherStation}</div>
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
