"""Constants for the ARPAe Emilia-Romagna Meteo integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "arpae_meteo"
INTEGRATION_NAME = "ARPAe Emilia-Romagna Meteo"
ATTRIBUTION = "Dati forniti da ARPAe Emilia-Romagna e Allerta Meteo ER"

CARD_FILENAME = "arpae-meteo-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILENAME}"

# Official public endpoints (no API key required)
ARPAE_REST_BASE = "https://apps.arpae.it/REST"
ALLERTA_ER_BASE = "https://allertameteo.regione.emilia-romagna.it"
OPEN_METEO_BASE = "https://api.open-meteo.com/v1/forecast"

ENDPOINT_BOLLETTINI = f"{ARPAE_REST_BASE}/meteo_bollettini_homepage"
ENDPOINT_STAZIONI_ANAGRAFICA = f"{ARPAE_REST_BASE}/meteo_anagrafica_stazioni"
ENDPOINT_METEO_OSSERVATI = f"{ARPAE_REST_BASE}/meteo_osservati"
ENDPOINT_IDRO_LIVELLO = f"{ARPAE_REST_BASE}/meteo_opendata_stazioni_livello_idrometrico"
ENDPOINT_NEVE = f"{ARPAE_REST_BASE}/meteo_opendata_stazioni_spessore_totale_neve_istantaneo"
ENDPOINT_RADAR_PIOGGIA = f"{ARPAE_REST_BASE}/meteo_radar_stima_pioggia"
ENDPOINT_QA_STAZIONI = f"{ARPAE_REST_BASE}/qa_stazioni"
ENDPOINT_QA_BOLLETTINI = f"{ARPAE_REST_BASE}/bollettini_qa"
ENDPOINT_QA_TRAFFICO = f"{ARPAE_REST_BASE}/qa_limitazioni_traffico"
ENDPOINT_QA_DUST = f"{ARPAE_REST_BASE}/qa_episodi_dust"
ENDPOINT_POLLINI_STAZIONI = f"{ARPAE_REST_BASE}/pollini_stazioni"
ENDPOINT_POLLINI_BOLLETTINI = f"{ARPAE_REST_BASE}/bollettini_pollini"
ENDPOINT_UV_PREVISIONI = f"{ARPAE_REST_BASE}/radiazioni_uv_previsioni"
ENDPOINT_ONDE_CALORE = f"{ARPAE_REST_BASE}/onde_calore"
ENDPOINT_BALNEAZIONE = f"{ARPAE_REST_BASE}/balneazione"
ENDPOINT_MAREOGRAMMI = f"{ARPAE_REST_BASE}/meteo_mareogrammi"
ENDPOINT_MAREFE = f"{ARPAE_REST_BASE}/meteo_marefe"

ENDPOINT_ALLERTA_STATO = f"{ALLERTA_ER_BASE}/o/get-stato-allerta"
ENDPOINT_ALLERTA_IDRO_SOGLIE = (
    f"{ALLERTA_ER_BASE}/o/api/allerta/get-sensor-values-no-time"
    "?variabile=254,0,0/1,-,-,-/B13215"
)

# Config keys
CONF_LOCATION_NAME = "location_name"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_PROVINCE = "province"
CONF_TERRAIN_ZONE = "terrain_zone"
CONF_ALERT_ZONE = "alert_zone"

CONF_WEATHER_STATION_ID = "weather_station_id"
CONF_HYDRO_STATION_ID = "hydro_station_id"
CONF_AQ_STATION_ID = "aq_station_id"
CONF_POLLEN_STATION_ID = "pollen_station_id"
CONF_SNOW_STATION_ID = "snow_station_id"
CONF_MARINE_BUOY_ID = "marine_buoy_id"
CONF_BATHING_STATION_ID = "bathing_station_id"

# Feature toggles (all configurable in OptionsFlow)
CONF_ENABLE_ALERTS = "enable_alerts"
CONF_ENABLE_RADAR = "enable_radar"
CONF_ENABLE_AIR_QUALITY = "enable_air_quality"
CONF_ENABLE_HYDRO = "enable_hydro"
CONF_ENABLE_POLLEN = "enable_pollen"
CONF_ENABLE_UV_HEATWAVE = "enable_uv_heatwave"
CONF_ENABLE_SNOW = "enable_snow"
CONF_ENABLE_COASTAL = "enable_coastal"
CONF_ENABLE_ICON2I_HOURLY = "enable_icon2i_hourly"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_SCAN_INTERVAL_MIN = 15
DEFAULT_UPDATE_INTERVAL = timedelta(minutes=DEFAULT_SCAN_INTERVAL_MIN)

# Per-module minimum refresh intervals (seconds) to avoid hammering slower-changing feeds
REFRESH_WEATHER_OBS = 15 * 60       # 15 min
REFRESH_RADAR = 10 * 60             # 10 min
REFRESH_ALERTS = 15 * 60            # 15 min
REFRESH_HYDRO = 15 * 60             # 15 min
REFRESH_BULLETIN = 60 * 60          # 1 hour
REFRESH_ICON2I = 60 * 60            # 1 hour
REFRESH_AIR_QUALITY = 60 * 60       # 1 hour
REFRESH_SNOW = 30 * 60              # 30 min
REFRESH_COASTAL = 30 * 60           # 30 min
REFRESH_UV_HEATWAVE = 3 * 60 * 60   # 3 hours
REFRESH_POLLEN = 6 * 60 * 60        # 6 hours

# Emilia-Romagna provinces
PROVINCES: dict[str, str] = {
    "BO": "Bologna",
    "FC": "Forlì-Cesena",
    "FE": "Ferrara",
    "MO": "Modena",
    "PC": "Piacenza",
    "PR": "Parma",
    "RA": "Ravenna",
    "RE": "Reggio Emilia",
    "RN": "Rimini",
}

# Province centroids (lat, lon) for automatic nearest-province detection
PROVINCE_CENTROIDS: dict[str, tuple[float, float]] = {
    "BO": (44.4949, 11.3426),
    "FC": (44.2227, 12.0407),
    "FE": (44.8381, 11.6198),
    "MO": (44.6471, 10.9252),
    "PC": (45.0526, 9.6930),
    "PR": (44.8015, 10.3279),
    "RA": (44.4184, 12.2035),
    "RE": (44.6989, 10.6297),
    "RN": (44.0678, 12.5695),
}

# Terrain zones inside provincial bulletins
TERRAIN_ZONES: dict[str, str] = {
    "P": "Pianura e capoluogo",
    "C": "Collina",
    "R": "Rilievi / Montagna",
    "M": "Costa",
}

# Official Allerta Meteo ER alert sub-zones (A1..H2)
ALERT_ZONES: dict[str, str] = {
    "A1": "A1 - Montagna romagnola (FC-RN)",
    "A2": "A2 - Alta collina romagnola (FC-RN)",
    "B1": "B1 - Bassa collina e pianura romagnola (RA-FC-RN)",
    "B2": "B2 - Costa romagnola (RA-FC-RN)",
    "C1": "C1 - Montagna bolognese (BO-RA)",
    "C2": "C2 - Collina bolognese (BO-RA)",
    "D1": "D1 - Pianura bolognese (BO-FE-RA)",
    "D2": "D2 - Costa ferrarese (FE)",
    "D3": "D3 - Pianura ferrarese (FE)",
    "E1": "E1 - Montagna emiliana centrale (RE-MO)",
    "E2": "E2 - Collina emiliana centrale (RE-MO)",
    "F1": "F1 - Pianura modenese (MO)",
    "F2": "F2 - Pianura reggiana (RE)",
    "F3": "F3 - Pianura reggiana di Po (RE)",
    "G1": "G1 - Montagna emiliana occidentale (PC-PR)",
    "G2": "G2 - Collina emiliana occidentale (PC-PR)",
    "H1": "H1 - Bassa collina piacentino-parmense (PC-PR)",
    "H2": "H2 - Pianura piacentino-parmense (PC-PR)",
}

# Default alert zone per province (used as smart pre-selection in ConfigFlow)
PROVINCE_DEFAULT_ALERT_ZONE: dict[str, str] = {
    "BO": "D1",
    "FC": "B1",
    "FE": "D3",
    "MO": "F1",
    "PC": "H2",
    "PR": "H2",
    "RA": "B1",
    "RE": "F2",
    "RN": "B2",
}

# Alert severity rank (for computing overall level)
ALERT_LEVEL_RANK: dict[str, int] = {
    "green": 0,
    "yellow": 1,
    "orange": 2,
    "red": 3,
}

# EU Air Quality thresholds (µg/m³)
EU_PM10_DAILY_LIMIT = 50.0
EU_PM25_ANNUAL_LIMIT = 25.0
EU_NO2_HOURLY_LIMIT = 200.0
EU_O3_INFO_LIMIT = 180.0
