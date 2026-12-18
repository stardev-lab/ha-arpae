"""Async API client and pure data parsers for ARPAe Emilia-Romagna."""

from __future__ import annotations

import base64
from datetime import UTC, date, datetime, timedelta
import json
import logging
import math
import re
from typing import Any
from urllib.parse import quote

import aiohttp

from .conditions import map_arpae_condition, map_wmo_condition
from .const import (
    ALERT_LEVEL_RANK,
    ALLERTA_ER_BASE,
    ARPAE_REST_BASE,
    ENDPOINT_ALLERTA_IDRO_SOGLIE,
    ENDPOINT_ALLERTA_STATO,
    ENDPOINT_BALNEAZIONE,
    ENDPOINT_BOLLETTINI,
    ENDPOINT_IDRO_LIVELLO,
    ENDPOINT_MAREFE,
    ENDPOINT_MAREOGRAMMI,
    ENDPOINT_METEO_OSSERVATI,
    ENDPOINT_NEVE,
    ENDPOINT_ONDE_CALORE,
    ENDPOINT_POLLINI_BOLLETTINI,
    ENDPOINT_POLLINI_STAZIONI,
    ENDPOINT_QA_BOLLETTINI,
    ENDPOINT_QA_DUST,
    ENDPOINT_QA_STAZIONI,
    ENDPOINT_QA_TRAFFICO,
    ENDPOINT_RADAR_PIOGGIA,
    ENDPOINT_STAZIONI_ANAGRAFICA,
    ENDPOINT_UV_PREVISIONI,
    OPEN_METEO_BASE,
    PROVINCE_CENTROIDS,
)
from .models import (
    AirQualityData,
    AlertData,
    CoastalData,
    DailyForecastItem,
    HourlyForecastItem,
    HydroData,
    PollenData,
    RadarData,
    SnowData,
    StationInfo,
    UvHeatwaveData,
    WeatherBulletin,
    WeatherObservation,
)

_LOGGER = logging.getLogger(__name__)
DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=20)
USER_AGENT = "HomeAssistant-ARPAe-Meteo/0.1.0"


class ArpaeApiError(Exception):
    """Raised when an ARPAe / Allerta Meteo ER API request fails."""


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def detect_nearest_province(lat: float, lon: float) -> str:
    """Return the 2-letter Emilia-Romagna province code closest to (lat, lon)."""
    return min(
        PROVINCE_CENTROIDS,
        key=lambda code: haversine_km(
            lat, lon, PROVINCE_CENTROIDS[code][0], PROVINCE_CENTROIDS[code][1]
        ),
    )


def _to_float(val: Any) -> float | None:
    """Safely parse a float from string/number, returning None on blank or N/D."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return None if math.isnan(val) else float(val)
    s = str(val).strip().replace(",", ".")
    if not s or s.upper() in {"N/D", "ND", "NA", "N/A", "-", "NULL", "NONE", "<1"}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _to_int(val: Any) -> int | None:
    """Safely parse an int from string/number."""
    f = _to_float(val)
    return int(round(f)) if f is not None else None


def compute_dew_point(temp_c: float | None, humidity: float | None) -> float | None:
    """Compute dew point (°C) using the Magnus-Tetens approximation."""
    if temp_c is None or humidity is None or humidity <= 0:
        return None
    a, b = 17.27, 237.7
    gamma = (a * temp_c) / (b + temp_c) + math.log(humidity / 100.0)
    return round((b * gamma) / (a - gamma), 1)


def compute_apparent_temperature(
    temp_c: float | None, humidity: float | None, wind_kmh: float | None
) -> float | None:
    """Compute apparent temperature (windchill when cold, humidex when warm)."""
    if temp_c is None:
        return None
    if temp_c <= 10.0 and wind_kmh is not None and wind_kmh >= 4.8:
        wc = (
            13.12
            + 0.6215 * temp_c
            - 11.37 * (wind_kmh**0.16)
            + 0.3965 * temp_c * (wind_kmh**0.16)
        )
        return round(wc, 1)
    if temp_c >= 20.0 and humidity is not None and humidity > 0:
        dp = compute_dew_point(temp_c, humidity)
        if dp is not None:
            e = 6.11 * math.exp(5417.7530 * ((1 / 273.16) - (1 / (273.15 + dp))))
            hx = temp_c + 0.5555 * (e - 10.0)
            return round(hx, 1)
    return round(temp_c, 1)


def _extract_coords(geom: dict[str, Any] | None) -> tuple[float | None, float | None]:
    """Extract (lat, lon) from a GeoJSON Point {'coordinates': [lon, lat]}."""
    if not isinstance(geom, dict):
        return None, None
    coords = geom.get("coordinates")
    if isinstance(coords, (list, tuple)) and len(coords) >= 2:
        lon = _to_float(coords[0])
        lat = _to_float(coords[1])
        if lat is not None and lon is not None:
            return lat, lon
    return None, None


# ---------------------------------------------------------------------------
# Pure Parsers
# ---------------------------------------------------------------------------


def parse_weather_observation(item: dict[str, Any]) -> WeatherObservation:
    """Parse a single station document from `meteo_osservati/<id>`."""
    station_id = str(item.get("_id", ""))
    anag = item.get("anagrafica") or {}
    station_name = str(anag.get("nome") or station_id)

    dati = item.get("dati") or {}
    latest_ts: datetime | None = None
    latest_vals: dict[str, Any] = {}

    if isinstance(dati, dict) and dati:
        for day_key in sorted(dati.keys(), reverse=True):
            day_data = dati.get(day_key)
            if not isinstance(day_data, dict) or not day_data:
                continue
            for hour_key in sorted(day_data.keys(), reverse=True):
                vals = day_data.get(hour_key)
                if isinstance(vals, dict) and any(v is not None for v in vals.values()):
                    latest_vals = vals
                    try:
                        latest_ts = datetime.strptime(
                            f"{day_key}{hour_key}", "%Y%m%d%H%M"
                        ).replace(tzinfo=UTC)
                    except ValueError:
                        latest_ts = None
                    break
            if latest_vals:
                break

    temp = _to_float(latest_vals.get("temperatura_istantanea_2m"))
    hum = _to_float(latest_vals.get("umidita_istantanea_2m"))
    press = _to_float(
        latest_vals.get("pressione_atmosferica")
        if latest_vals.get("pressione_atmosferica") is not None
        else latest_vals.get("pressione_istantanea_2m")
    )
    wind_ms = _to_float(latest_vals.get("velocita_vento_istantanea_10m"))
    wind_kmh = round(wind_ms * 3.6, 1) if wind_ms is not None else None
    wind_dir = _to_float(latest_vals.get("direzione_vento_istantanea_10m"))
    rain_1h = _to_float(latest_vals.get("precipitazione_cumulata_1h"))
    rain_15m = _to_float(latest_vals.get("precipitazione_cumulata_15min"))
    solar = _to_float(
        latest_vals.get("radiazione_media_oraria_alto")
        if latest_vals.get("radiazione_media_oraria_alto") is not None
        else (
            latest_vals.get("irradianza_globale_visibile_alto_media_oraria")
            or latest_vals.get("radiazione_solare_globale")
        )
    )
    snow = _to_float(latest_vals.get("spessore_totale_neve_istantaneo"))

    return WeatherObservation(
        station_id=station_id,
        station_name=station_name,
        timestamp=latest_ts,
        temperature=temp,
        humidity=hum,
        pressure=press,
        wind_speed_kmh=wind_kmh,
        wind_bearing=wind_dir,
        precipitation_1h=rain_1h,
        precipitation_15m=rain_15m,
        solar_radiation=solar,
        snow_depth_cm=snow,
        dew_point=compute_dew_point(temp, hum),
        apparent_temperature=compute_apparent_temperature(temp, hum, wind_kmh),
    )


def _match_bulletin_temp(
    temp_map: dict[str, Any] | None, province: str, terrain_zone: str
) -> float | None:
    """Find best matching temperature from ARPAe bulletin `dati.temperatura_*`."""
    if not isinstance(temp_map, dict):
        return None
    prov_upper = province.upper()
    zone_kw = {
        "P": "pianura",
        "C": "collina",
        "R": "rilievi",
        "M": "costa",
    }.get(terrain_zone.upper(), "pianura")

    best_val: float | None = None
    fallback_val: float | None = None
    for entry in temp_map.values():
        if not isinstance(entry, dict):
            continue
        desc = str(entry.get("descrizione") or "").strip()
        val = _to_float(entry.get("dato"))
        if val is None:
            continue
        if prov_upper in desc.upper():
            if zone_kw in desc.lower():
                best_val = val
                break
            if fallback_val is None:
                fallback_val = val
    return best_val if best_val is not None else fallback_val


def parse_weather_bulletin(
    item: dict[str, Any],
    province: str = "BO",
    terrain_zone: str = "P",
    current_hour: int | None = None,
) -> WeatherBulletin:
    """Parse `meteo_bollettini_homepage` into a WeatherBulletin with daily forecasts."""
    bulletin_id = str(item.get("_id") or "")
    try:
        base_date = datetime.strptime(bulletin_id, "%Y%m%d").date()
    except ValueError:
        base_date = date.today()

    prov = province.upper()
    tz = terrain_zone.upper()
    hour = current_hour if current_hour is not None else datetime.now().hour

    # Period of day for current condition
    if hour < 13:
        current_period = "mattina"
    elif hour < 19:
        current_period = "pomeriggio"
    else:
        current_period = "sera"

    day_slots = [
        ("oggi", 0),
        ("domani", 1),
        ("dopodomani", 2),
        ("quartogiorno", 3),
    ]

    daily: list[DailyForecastItem] = []
    emission = ""
    summary_sky = ""
    summary_temp = ""
    summary_wind = ""
    summary_sea = ""
    current_condition: str | None = None

    for slot_key, offset in day_slots:
        slot = (item.get(slot_key) or {}).get("bollettino")
        if not isinstance(slot, dict):
            continue
        if not emission:
            emission = str(slot.get("emissione") or "")
        if slot_key == "oggi":
            reg_txt = (slot.get("regionale") or {}).get("testo") or {}
            summary_sky = str(reg_txt.get("cielo") or "")
            summary_temp = str(reg_txt.get("temperatura") or "")
            summary_wind = str(reg_txt.get("vento") or "")
            summary_sea = str(reg_txt.get("mare") or "")

        prov_data = (slot.get("provinciale") or {}).get(prov) or {}
        # Prefer afternoon for representative daily forecast, fallback to morning/evening
        rep_period = prov_data.get("pomeriggio") or prov_data.get("mattina") or {}
        zone_obj = rep_period.get(tz) or rep_period.get("P") or (
            next(iter(rep_period.values())) if isinstance(rep_period, dict) and rep_period else {}
        )
        icon_code = str(zone_obj.get("icona") or "")
        desc_it = str(zone_obj.get("it") or "")
        desc_en = str(zone_obj.get("en") or "")
        cond = map_arpae_condition(icon_code, desc_it, desc_en, is_night=False)

        if slot_key == "oggi":
            cur_p = (
                prov_data.get(current_period)
                or prov_data.get("pomeriggio")
                or prov_data.get("mattina")
                or {}
            )
            cur_z = cur_p.get(tz) or cur_p.get("P") or zone_obj
            current_condition = map_arpae_condition(
                cur_z.get("icona"),
                cur_z.get("it"),
                cur_z.get("en"),
                is_night=(hour >= 20 or hour < 6),
            )

        dati = slot.get("dati") or {}
        t_min = _match_bulletin_temp(dati.get("temperatura_minima"), prov, tz)
        t_max = _match_bulletin_temp(dati.get("temperatura_massima"), prov, tz)
        precip = _match_bulletin_temp(dati.get("precipitazioni"), prov, tz)
        wind = _match_bulletin_temp(dati.get("vento_massimo"), prov, tz)

        daily.append(
            DailyForecastItem(
                date=(base_date + timedelta(days=offset)).isoformat(),
                condition=cond,
                icon_code=icon_code,
                description_it=desc_it,
                description_en=desc_en,
                temp_max=t_max,
                temp_min=t_min,
                precipitation_mm=precip,
                wind_speed_kmh=wind,
                is_trend=False,
            )
        )

    # Trend days (days +3 .. +6; skip day +3 if already included by quartogiorno)
    existing_dates = {d.date for d in daily}
    trend_bol = (item.get("tendenza") or {}).get("bollettino") or {}
    trend_text = str(trend_bol.get("testo") or item.get("tendenza3g") or "")

    # Carry forward and project temperatures from the last known day using ARPAe's `tt` trend
    last_tmax = next((d.temp_max for d in reversed(daily) if d.temp_max is not None), None)
    last_tmin = next((d.temp_min for d in reversed(daily) if d.temp_min is not None), None)

    def _trend_delta(tt_raw: str) -> float:
        t = tt_raw.lower()
        if "aument" in t or "increase" in t:
            if "forte" in t or "marcat" in t:
                return 3.0
            if "liev" in t or "legger" in t:
                return 1.0
            return 1.5
        if "diminuz" in t or "calo" in t or "decreas" in t:
            if "forte" in t or "marcat" in t:
                return -3.0
            if "liev" in t or "legger" in t:
                return -1.0
            return -1.5
        return 0.0

    for idx in range(1, 5):
        g = trend_bol.get(f"giorno{idx}")
        if not isinstance(g, dict):
            continue
        target_date = (base_date + timedelta(days=2 + idx)).isoformat()
        if target_date in existing_dates:
            continue
        delta = _trend_delta(str(g.get("tt") or g.get("tt_it") or ""))
        if last_tmax is not None:
            last_tmax = round(last_tmax + delta, 1)
        if last_tmin is not None:
            last_tmin = round(last_tmin + delta, 1)
        icon_code = str(g.get("tm") or "")
        desc_it = str(g.get("tm_it") or "")
        desc_en = str(g.get("tm_en") or "")
        tt_it = str(g.get("tt_it") or "")
        tt_en = str(g.get("tt_en") or "")
        full_it = f"{desc_it} ({tt_it})" if desc_it and tt_it else (desc_it or tt_it)
        full_en = f"{desc_en} ({tt_en})" if desc_en and tt_en else (desc_en or tt_en)
        daily.append(
            DailyForecastItem(
                date=target_date,
                condition=map_arpae_condition(icon_code, desc_it, desc_en),
                icon_code=icon_code,
                description_it=full_it,
                description_en=full_en,
                temp_max=last_tmax,
                temp_min=last_tmin,
                is_trend=True,
            )
        )

    return WeatherBulletin(
        bulletin_date=base_date.isoformat(),
        emission=emission,
        summary_sky=summary_sky,
        summary_temp=summary_temp,
        summary_wind=summary_wind,
        summary_sea=summary_sea,
        trend_text=trend_text,
        current_condition=current_condition,
        daily=daily,
    )


def parse_icon2i_hourly(payload: dict[str, Any]) -> list[HourlyForecastItem]:
    """Parse Open-Meteo `italia_meteo_arpae_icon_2i` hourly forecast payload."""
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    hums = hourly.get("relative_humidity_2m") or []
    pressures = hourly.get("surface_pressure") or []
    winds = hourly.get("wind_speed_10m") or []
    wind_dirs = hourly.get("wind_direction_10m") or []
    precips = hourly.get("precipitation") or []
    precip_probs = hourly.get("precipitation_probability") or []
    codes = hourly.get("weather_code") or []
    is_days = hourly.get("is_day") or []

    items: list[HourlyForecastItem] = []
    for i, ts in enumerate(times):
        wmo = codes[i] if i < len(codes) else None
        is_night = (is_days[i] == 0) if i < len(is_days) else False
        items.append(
            HourlyForecastItem(
                datetime_iso=str(ts),
                condition=map_wmo_condition(wmo, is_night=is_night),
                temperature=_to_float(temps[i]) if i < len(temps) else None,
                humidity=_to_float(hums[i]) if i < len(hums) else None,
                pressure=_to_float(pressures[i]) if i < len(pressures) else None,
                wind_speed_kmh=_to_float(winds[i]) if i < len(winds) else None,
                wind_bearing=_to_float(wind_dirs[i]) if i < len(wind_dirs) else None,
                precipitation_mm=_to_float(precips[i]) if i < len(precips) else None,
                precipitation_probability=(
                    _to_int(precip_probs[i]) if i < len(precip_probs) else None
                ),
            )
        )
    return items


def parse_alerts(payload: dict[str, Any], zone_id: str) -> AlertData:
    """Parse `allertameteo.regione.emilia-romagna.it/o/get-stato-allerta`."""
    zone = zone_id.upper()
    zone_data = payload.get(zone)
    hazards: dict[str, str] = {}
    overall: str | None = None

    if isinstance(zone_data, dict):
        max_rank = -1
        hazard_keys = (
            "idraulica",
            "idrogeologica",
            "temporali",
            "vento",
            "temperature_estreme",
            "neve",
            "ghiaccio_pioggia_gela",
            "stato_mare",
            "mareggiate",
        )
        for k in hazard_keys:
            val = zone_data.get(k)
            if isinstance(val, str) and val.lower() in ALERT_LEVEL_RANK:
                lvl = val.lower()
                hazards[k] = lvl
                rank = ALERT_LEVEL_RANK[lvl]
                if rank > max_rank:
                    max_rank = rank
                    overall = lvl

    link = str(payload.get("link") or "")
    pdf_url = f"{ALLERTA_ER_BASE}{link}" if link.startswith("/") else link

    return AlertData(
        zone_id=zone,
        emission=str(payload.get("dataEmissione") or ""),
        title=str(payload.get("titolo") or ""),
        pdf_url=pdf_url,
        overall_level=overall,
        hazards=hazards,
    )


def parse_air_quality(
    bulletin_item: dict[str, Any] | None,
    traffic_item: dict[str, Any] | None,
    dust_item: dict[str, Any] | None,
    province: str,
    station_id: str,
    station_name: str = "",
) -> AirQualityData:
    """Parse `bollettini_qa`, `qa_limitazioni_traffico`, and `qa_episodi_dust`."""
    prov_lower = province.lower()
    prov_upper = province.upper()
    date_str = str((bulletin_item or {}).get("_id") or "")

    row: dict[str, Any] = {}
    if isinstance(bulletin_item, dict):
        # 1. Search across ALL provinces by exact station_id (supports nearby cross-province stations)
        for key, prov_entries in bulletin_item.items():
            if key.startswith("_") or not isinstance(prov_entries, list) or not prov_entries:
                continue
            latest_ver = prov_entries[-1]
            if not isinstance(latest_ver, dict):
                continue
            for r in latest_ver.get("data") or []:
                if str(r.get("idstazione")) == str(station_id):
                    row = r
                    break
            if row:
                break
        # 2. Fallback to first station in configured province if station_id not in daily bulletin
        if not row:
            prov_entries = bulletin_item.get(prov_lower)
            if isinstance(prov_entries, list) and prov_entries:
                latest_ver = prov_entries[-1]
                rows = (latest_ver.get("data") or []) if isinstance(latest_ver, dict) else []
                if rows:
                    row = rows[0]

    resolved_name = station_name or str(row.get("stazione") or station_id)

    traffic_status: str | None = None
    traffic_next: str | None = None
    if isinstance(traffic_item, dict):
        raw_t = traffic_item.get(prov_upper)
        if isinstance(raw_t, str):
            traffic_status = raw_t.lower()
        traffic_next = traffic_item.get("prossima_emissione")

    dust_episodes: int | None = None
    if isinstance(dust_item, dict):
        for d_row in dust_item.get("dati") or []:
            if not isinstance(d_row, dict):
                continue
            if str(d_row.get("id_stazione")) == str(station_id):
                dust_episodes = _to_int(d_row.get("numero_di_episodi"))
                break

    return AirQualityData(
        station_id=str(row.get("idstazione") or station_id),
        station_name=resolved_name,
        province=prov_upper,
        date=date_str,
        pm10=_to_float(row.get("pm10")),
        pm25=_to_float(row.get("pm25")),
        no2=_to_float(row.get("no2")),
        o3_max_1h=_to_float(row.get("o3mediaorariamax")),
        o3_max_8h=_to_float(row.get("o3media8oremax")),
        so2=_to_float(row.get("so2")),
        co=_to_float(row.get("co")),
        benzene=_to_float(row.get("benzene")),
        pm10_exceedances_year=_to_int(row.get("pm10supgiorni")),
        o3_exceedances_year=_to_int(row.get("o3supgiorni")),
        traffic_status=traffic_status,
        traffic_next_update=traffic_next,
        dust_episodes_year=dust_episodes,
    )


def parse_hydro_reading(
    readings: list[dict[str, Any]],
    thresholds_list: list[dict[str, Any]] | None,
    station_id: str,
    station_name: str = "",
) -> HydroData:
    """Parse latest river level readings and join with Allerta ER thresholds."""
    level_m: float | None = None
    prev_m: float | None = None
    ts: datetime | None = None

    if readings:
        latest = readings[0]
        level_m = _to_float(latest.get("value"))
        reftime = latest.get("reftime")
        if isinstance(reftime, str):
            try:
                ts = datetime.strptime(reftime, "%a, %d %b %Y %H:%M:%S %Z").replace(
                    tzinfo=UTC
                )
            except ValueError:
                ts = None
        if len(readings) > 1:
            prev_m = _to_float(readings[1].get("value"))

    trend: str | None = None
    if level_m is not None and prev_m is not None:
        diff = level_m - prev_m
        if diff > 0.02:
            trend = "rising"
        elif diff < -0.02:
            trend = "falling"
        else:
            trend = "steady"

    s1 = s2 = s3 = None
    resolved_name = station_name or station_id
    if isinstance(thresholds_list, list):
        for entry in thresholds_list:
            if not isinstance(entry, dict):
                continue
            if str(entry.get("idstazione")) == str(station_id):
                resolved_name = station_name or str(entry.get("nomestaz") or station_id)
                t1 = _to_float(entry.get("soglia1"))
                t2 = _to_float(entry.get("soglia2"))
                t3 = _to_float(entry.get("soglia3"))
                s1 = t1 if t1 and t1 > 0 else None
                s2 = t2 if t2 and t2 > 0 else None
                s3 = t3 if t3 and t3 > 0 else None
                break

    alert_level: str | None = None
    has_thresholds = any(t is not None for t in (s1, s2, s3))
    if level_m is not None and has_thresholds:
        if s3 is not None and level_m >= s3:
            alert_level = "red"
        elif s2 is not None and level_m >= s2:
            alert_level = "orange"
        elif s1 is not None and level_m >= s1:
            alert_level = "yellow"
        else:
            alert_level = "green"

    return HydroData(
        station_id=str(station_id),
        station_name=resolved_name,
        timestamp=ts,
        level_m=level_m,
        previous_level_m=prev_m,
        trend=trend,
        threshold_1=s1,
        threshold_2=s2,
        threshold_3=s3,
        alert_level=alert_level,
    )


def parse_pollen(
    bulletin_item: dict[str, Any],
    station_id: str,
    station_name: str = "",
) -> PollenData:
    """Parse `bollettini_pollini` for a specific pollen monitoring station."""
    resolved_name = station_name
    if not resolved_name:
        for st in bulletin_item.get("stazioni") or []:
            if str(st.get("_id")) == str(station_id):
                resolved_name = str(st.get("nome") or station_id)
                break
    resolved_name = resolved_name or station_id

    commento = bulletin_item.get("commento") or {}
    intervallo = bulletin_item.get("intervallo_validita") or {}
    letture = (bulletin_item.get("letture") or {}).get(str(station_id)) or {}

    level_rank = {"assente": 0, "bassa": 1, "media": 2, "alta": 3}
    parsed_taxa: dict[str, dict[str, Any]] = {}
    dominant_family: str | None = None
    dominant_level: str = "assente"
    best_score = (-1, -1.0)

    for taxon, info in letture.items():
        if not isinstance(info, dict):
            continue
        dati = info.get("dati") or {}
        latest_val: float | None = None
        latest_class: str = "assente"
        if isinstance(dati, dict) and dati:
            # Keys are DD/MM/YYYY; pick the most recent date
            def _date_key(k: str) -> tuple[int, int, int]:
                try:
                    d, m, y = k.split("/")
                    return (int(y), int(m), int(d))
                except ValueError:
                    return (0, 0, 0)

            for dk in sorted(dati.keys(), key=_date_key, reverse=True):
                rec = dati[dk]
                if isinstance(rec, dict) and rec.get("value") is not None:
                    latest_val = _to_float(rec.get("value"))
                    latest_class = str(rec.get("classe") or "assente").lower()
                    break

        parsed_taxa[taxon] = {
            "value": latest_val,
            "classe": latest_class,
            "tendenza": info.get("tendenza"),
            "media": _to_float(info.get("media")),
            "max": _to_float(info.get("max")),
        }
        rank = level_rank.get(latest_class, 0)
        score = (rank, latest_val or 0.0)
        if rank > 0 and score > best_score:
            best_score = score
            dominant_family = taxon
            dominant_level = latest_class

    return PollenData(
        station_id=str(station_id),
        station_name=resolved_name,
        bulletin_number=_to_int(bulletin_item.get("numero_bollettino")),
        bulletin_date=str(bulletin_item.get("data_bollettino") or ""),
        valid_from=str(intervallo.get("min") or ""),
        valid_to=str(intervallo.get("max") or ""),
        summary=str(commento.get("evidenza") or commento.get("situazione_pollini") or ""),
        forecast=str(commento.get("previsione_pollini") or ""),
        dominant_family=dominant_family,
        dominant_level=dominant_level,
        taxa=parsed_taxa,
    )


def parse_uv_heatwave(
    uv_item: dict[str, Any] | None,
    heatwave_item: dict[str, Any] | None,
    province: str = "BO",
) -> UvHeatwaveData:
    """Parse `radiazioni_uv_previsioni` and `onde_calore`."""
    uv_date = ""
    uv_map_url: str | None = None
    if isinstance(uv_item, dict):
        uv_date = str(uv_item.get("_id") or "")
        mappe = uv_item.get("mappe") or []
        if mappe and isinstance(mappe[0], dict):
            file_info = (mappe[0].get("mappa") or {}).get("file") or {}
            rel_path = file_info.get("file")
            if isinstance(rel_path, str) and rel_path.startswith("/"):
                uv_map_url = f"{ARPAE_REST_BASE}{rel_path}"

    hw_date = ""
    hw_level: str | None = None
    hw_thom: dict[str, Any] = {}
    if isinstance(heatwave_item, dict):
        hw_date = str(heatwave_item.get("_id") or "")
        thom = heatwave_item.get("thom")
        if isinstance(thom, dict):
            prov_entry = thom.get(province.upper()) or thom.get(province.lower())
            if isinstance(prov_entry, dict):
                # Structure: {"pianura": {"dati": {"20260927": "18"}, "testo": "..."}}
                sub = next(iter(prov_entry.values()), None)
                if isinstance(sub, dict):
                    dati_map = sub.get("dati") or {}
                    if isinstance(dati_map, dict) and dati_map:
                        latest_k = sorted(dati_map.keys())[-1]
                        hw_level = str(dati_map[latest_k])
                    raw_txt = str(sub.get("testo") or "")
                    clean_txt = (
                        raw_txt.replace("<br>", " ")
                        .replace("<b>", "")
                        .replace("</b>", "")
                        .strip()
                    )
                    hw_thom = {"thom_index": hw_level, "summary": clean_txt}
                elif sub is not None:
                    hw_level = str(sub)
            elif isinstance(prov_entry, str):
                hw_level = prov_entry

    return UvHeatwaveData(
        uv_date=uv_date,
        uv_map_url=uv_map_url,
        heatwave_date=hw_date,
        heatwave_level=hw_level,
        heatwave_thom=hw_thom,
    )


def parse_coastal(
    buoy_item: dict[str, Any] | None,
    mareogrammi_item: dict[str, Any] | None,
    bathing_item: dict[str, Any] | None,
    lat: float,
    lon: float,
) -> CoastalData:
    """Parse marine buoy (`meteo_marefe`), tide (`meteo_mareogrammi`), and `balneazione`."""
    data = CoastalData()

    # 1. Marine buoy
    if isinstance(buoy_item, dict):
        data.buoy_id = str(buoy_item.get("_id") or "")
        anag = buoy_item.get("anagrafica") or {}
        data.buoy_name = str(anag.get("nome") or data.buoy_id)
        dati = buoy_item.get("dati") or {}
        if isinstance(dati, dict):
            for day_key in sorted(dati.keys(), reverse=True):
                day_d = dati.get(day_key) or {}
                if not isinstance(day_d, dict):
                    continue
                for hour_key in sorted(day_d.keys(), reverse=True):
                    vals = day_d.get(hour_key) or {}
                    if isinstance(vals, dict) and any(v is not None for v in vals.values()):
                        try:
                            data.buoy_timestamp = datetime.strptime(
                                f"{day_key}{hour_key}", "%Y%m%d%H%M"
                            ).replace(tzinfo=UTC)
                        except ValueError:
                            pass
                        data.wave_height_m = _to_float(
                            vals.get("altezza_significativa_onde_30min")
                        )
                        data.wave_direction_deg = _to_float(
                            vals.get("direzione_onde_30min")
                        )
                        data.wave_period_s = _to_float(
                            vals.get("periodo_onde_medio_30min")
                        )
                        data.sea_temp_c = _to_float(
                            vals.get("temperatura_acqua_mare_media_30min")
                        )
                        break
                if data.buoy_timestamp is not None:
                    break

    # 2. Nearest tide station from meteo_mareogrammi
    if isinstance(mareogrammi_item, dict):
        stazioni = mareogrammi_item.get("stazioni") or {}
        best_dist = float("inf")
        best_st: dict[str, Any] | None = None
        for st in stazioni.values():
            if not isinstance(st, dict):
                continue
            slat, slon = _extract_coords(st.get("geometry"))
            if slat is None or slon is None:
                continue
            dist = haversine_km(lat, lon, slat, slon)
            if dist < best_dist:
                best_dist = dist
                best_st = st
        if best_st:
            data.tide_station = str(best_st.get("nome") or "")
            prev = best_st.get("previsioni") or {}
            if isinstance(prev, dict) and prev:
                latest_run = sorted(prev.keys())[-1]
                series = prev.get(latest_run) or []
                if series and isinstance(series[0], (list, tuple)) and len(series[0]) >= 2:
                    # Pick entry closest to now (or first entry)
                    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                    chosen = series[0]
                    for pt in series:
                        if isinstance(pt, (list, tuple)) and len(pt) >= 2 and str(pt[0]) <= now_iso:
                            chosen = pt
                    data.tide_timestamp = str(chosen[0])
                    data.tide_level_m = _to_float(chosen[1])

    # 3. Bathing water quality
    if isinstance(bathing_item, dict):
        anag = bathing_item.get("anagrafica") or {}
        data.bathing_station = str(anag.get("nome_stazione") or bathing_item.get("_id") or "")
        qa = anag.get("qualita_acque") or {}
        data.bathing_quality_it = qa.get("ita")
        data.bathing_quality_en = qa.get("eng")
        ordinanze = bathing_item.get("ordinanze") or []
        data.bathing_ban = any(
            isinstance(o, dict) and str(o.get("stato", "")).lower() in {"attiva", "divieto"}
            for o in ordinanze
        )

    return data


def parse_snow_reading(
    items: list[dict[str, Any]],
    station_id: str,
    station_name: str = "",
    altitude_m: float | None = None,
) -> SnowData:
    """Parse latest mountain snow depth reading (meters -> cm, clamped >= 0)."""
    target = str(station_id)
    snow_cm: float | None = None
    ts: datetime | None = None

    for rec in items:
        if not isinstance(rec, dict) or str(rec.get("station_id")) != target:
            continue
        val_m = _to_float(rec.get("value"))
        if val_m is None:
            continue
        snow_cm = max(0.0, round(val_m * 100.0, 1))
        reftime = rec.get("reftime")
        if isinstance(reftime, str):
            try:
                ts = datetime.strptime(reftime, "%a, %d %b %Y %H:%M:%S %Z").replace(
                    tzinfo=UTC
                )
            except ValueError:
                ts = None
        break

    return SnowData(
        station_id=target,
        station_name=station_name or target,
        altitude_m=altitude_m,
        timestamp=ts,
        snow_depth_cm=snow_cm,
    )


def parse_radar(item: dict[str, Any]) -> RadarData:
    """Parse `meteo_radar_stima_pioggia` latest PNG frame."""
    mappa = item.get("mappa") or {}
    b64 = mappa.get("image_data")
    img_bytes = base64.b64decode(b64) if isinstance(b64, str) and b64 else None
    return RadarData(
        valid_at=str(item.get("data_validita") or item.get("_id") or ""),
        image_bytes=img_bytes,
        content_type=str(mappa.get("mime_type") or "image/png"),
    )


# ---------------------------------------------------------------------------
# Async HTTP Client
# ---------------------------------------------------------------------------


_URL_QUERY_RE = re.compile(r"(https?://[^\s?'\"()]+)\?[^\s'\"()]*")


def _sanitize_url(url: str) -> str:
    """Strip query string from a URL so coordinates or parameters never leak into logs/diagnostics."""
    return url.split("?", 1)[0]


def _sanitize_error(err: Exception) -> str:
    """Return an error summary with any URL query strings stripped."""
    msg = _URL_QUERY_RE.sub(r"\1", str(err))
    return f"{type(err).__name__}: {msg}" if msg else type(err).__name__


class ArpaeApiClient:
    """Async client for ARPAe Emilia-Romagna, Allerta Meteo ER, and optional ICON-2I."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get_json(self, url: str) -> Any:
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        safe_url = _sanitize_url(url)
        try:
            async with self._session.get(
                url, headers=headers, timeout=DEFAULT_TIMEOUT
            ) as resp:
                if resp.status >= 400:
                    raise ArpaeApiError(f"HTTP {resp.status} for {safe_url}")
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise ArpaeApiError(
                f"Request failed for {safe_url}: {_sanitize_error(err)}"
            ) from err

    async def _get_bytes(self, url: str) -> bytes:
        headers = {"User-Agent": USER_AGENT}
        safe_url = _sanitize_url(url)
        try:
            async with self._session.get(
                url, headers=headers, timeout=DEFAULT_TIMEOUT
            ) as resp:
                if resp.status >= 400:
                    raise ArpaeApiError(f"HTTP {resp.status} for {safe_url}")
                return await resp.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ArpaeApiError(
                f"Binary request failed for {safe_url}: {_sanitize_error(err)}"
            ) from err

    # --- Station Discovery (sorted by distance) ---

    async def async_fetch_weather_stations(
        self, lat: float, lon: float
    ) -> list[StationInfo]:
        proj = quote(
            json.dumps(
                {
                    "anagrafica.nome": 1,
                    "anagrafica.geometry": 1,
                    "anagrafica.comune": 1,
                    "anagrafica.provincia": 1,
                    "anagrafica.altitudine": 1,
                    "anagrafica.variabili": 1,
                }
            )
        )
        data = await self._get_json(
            f"{ENDPOINT_METEO_OSSERVATI}?projection={proj}&max_results=1000"
        )
        stations: list[StationInfo] = []
        for item in data.get("_items") or []:
            anag = item.get("anagrafica") or {}
            variabili = [str(v) for v in (anag.get("variabili") or [])]
            # Keep only true weather stations (exclude pure rain gauges / hydrometers)
            if "temperatura_istantanea_2m" not in variabili:
                continue
            slat, slon = _extract_coords(anag.get("geometry"))
            dist = haversine_km(lat, lon, slat, slon) if slat and slon else None
            stations.append(
                StationInfo(
                    station_id=str(item.get("_id")),
                    name=str(anag.get("nome") or item.get("_id")),
                    comune=str(anag.get("comune") or ""),
                    province=str(anag.get("provincia") or ""),
                    latitude=slat,
                    longitude=slon,
                    altitude=_to_float(anag.get("altitudine")),
                    distance_km=dist,
                    variables=variabili,
                )
            )
        stations.sort(key=lambda s: s.distance_km if s.distance_km is not None else 9999.0)
        return stations

    async def async_fetch_snow_stations(
        self, lat: float, lon: float
    ) -> list[StationInfo]:
        """Return active mountain snow-depth (nivometro) stations sorted by distance."""
        snow_data = await self._get_json(
            f"{ENDPOINT_NEVE}?max_results=200&sort=-reftime"
        )
        active_ids: set[str] = {
            str(it.get("station_id"))
            for it in (snow_data.get("_items") or [])
            if isinstance(it, dict) and it.get("station_id") is not None
        }
        if not active_ids:
            return []

        proj = quote(
            json.dumps(
                {
                    "anagrafica.nome": 1,
                    "anagrafica.geometry": 1,
                    "anagrafica.comune": 1,
                    "anagrafica.provincia": 1,
                    "anagrafica.altitudine": 1,
                }
            )
        )
        meta_data = await self._get_json(
            f"{ENDPOINT_STAZIONI_ANAGRAFICA}?projection={proj}&max_results=1000"
        )
        meta_by_id: dict[str, dict[str, Any]] = {
            str(it.get("_id")): (it.get("anagrafica") or {})
            for it in (meta_data.get("_items") or [])
            if isinstance(it, dict)
        }

        stations: list[StationInfo] = []
        for sid in active_ids:
            anag = meta_by_id.get(sid) or {}
            slat, slon = _extract_coords(anag.get("geometry"))
            dist = haversine_km(lat, lon, slat, slon) if slat and slon else None
            stations.append(
                StationInfo(
                    station_id=sid,
                    name=str(anag.get("nome") or sid),
                    comune=str(anag.get("comune") or ""),
                    province=str(anag.get("provincia") or ""),
                    latitude=slat,
                    longitude=slon,
                    altitude=_to_float(anag.get("altitudine")),
                    distance_km=dist,
                )
            )
        stations.sort(key=lambda s: s.distance_km if s.distance_km is not None else 9999.0)
        return stations

    async def async_fetch_hydro_stations(
        self, lat: float, lon: float
    ) -> list[StationInfo]:
        arr = await self._get_json(ENDPOINT_ALLERTA_IDRO_SOGLIE)
        stations: list[StationInfo] = []
        for entry in arr if isinstance(arr, list) else []:
            if not isinstance(entry, dict) or "idstazione" not in entry:
                continue
            raw_lat = _to_float(entry.get("lat"))
            raw_lon = _to_float(entry.get("lon"))
            slat = raw_lat / 100000.0 if raw_lat else None
            slon = raw_lon / 100000.0 if raw_lon else None
            dist = haversine_km(lat, lon, slat, slon) if slat and slon else None
            stations.append(
                StationInfo(
                    station_id=str(entry["idstazione"]),
                    name=str(entry.get("nomestaz") or entry["idstazione"]),
                    latitude=slat,
                    longitude=slon,
                    distance_km=dist,
                    extra={
                        "soglia1": entry.get("soglia1"),
                        "soglia2": entry.get("soglia2"),
                        "soglia3": entry.get("soglia3"),
                    },
                )
            )
        stations.sort(key=lambda s: s.distance_km if s.distance_km is not None else 9999.0)
        return stations

    async def async_fetch_aq_stations(self, lat: float, lon: float) -> list[StationInfo]:
        proj = quote(
            json.dumps(
                {
                    "nome": 1,
                    "comune": 1,
                    "sigla_provincia": 1,
                    "loc": 1,
                    "tipo_stazione": 1,
                    "parametri_misurati": 1,
                }
            )
        )
        data = await self._get_json(
            f"{ENDPOINT_QA_STAZIONI}?projection={proj}&max_results=200"
        )
        stations: list[StationInfo] = []
        for item in data.get("_items") or []:
            slat, slon = _extract_coords(item.get("loc"))
            dist = haversine_km(lat, lon, slat, slon) if slat and slon else None
            raw_params = str(item.get("parametri_misurati") or "")
            parsed_vars: list[str] = []
            for token, label in (
                ("PM10", "PM10"),
                ("PM2.5", "PM2.5"),
                ("PM25", "PM2.5"),
                ("NO2", "NO2"),
                ("O3", "O3"),
                ("SO2", "SO2"),
                ("CO (", "CO"),
                ("BENZENE", "Benzene"),
            ):
                if token in raw_params.upper() and label not in parsed_vars:
                    parsed_vars.append(label)
            stations.append(
                StationInfo(
                    station_id=str(item.get("_id")),
                    name=str(item.get("nome") or item.get("_id")),
                    comune=str(item.get("comune") or ""),
                    province=str(item.get("sigla_provincia") or ""),
                    latitude=slat,
                    longitude=slon,
                    distance_km=dist,
                    variables=parsed_vars,
                    extra={"tipo_stazione": str(item.get("tipo_stazione") or "")},
                )
            )
        stations.sort(key=lambda s: s.distance_km if s.distance_km is not None else 9999.0)
        return stations

    async def async_fetch_pollen_stations(
        self, lat: float, lon: float
    ) -> list[StationInfo]:
        proj = quote(
            json.dumps({"nome": 1, "comune": 1, "sigla_provincia": 1, "loc": 1})
        )
        data = await self._get_json(
            f"{ENDPOINT_POLLINI_STAZIONI}?projection={proj}&max_results=50"
        )
        # Enrich with tracked allergenic families from the latest pollen bulletin
        letture_by_id: dict[str, dict[str, Any]] = {}
        try:
            bol_proj = quote(json.dumps({"letture": 1}))
            bol_data = await self._get_json(
                f"{ENDPOINT_POLLINI_BOLLETTINI}?projection={bol_proj}&max_results=1&sort=-_id"
            )
            bol_items = bol_data.get("_items") or []
            if bol_items and isinstance(bol_items[0], dict):
                letture_by_id = bol_items[0].get("letture") or {}
        except ArpaeApiError as err:
            _LOGGER.debug("Pollen bulletin metadata lookup failed: %s", err)

        stations: list[StationInfo] = []
        for item in data.get("_items") or []:
            sid = str(item.get("_id"))
            slat, slon = _extract_coords(item.get("loc"))
            dist = haversine_km(lat, lon, slat, slon) if slat and slon else None
            taxa_keys = list((letture_by_id.get(sid) or {}).keys())
            taxa_upper = " ".join(k.upper() for k in taxa_keys)
            parsed_vars: list[str] = []
            for kw, label in (
                ("GRAMINACEE", "Gram"),
                ("ALTERNARIA", "Alt"),
                ("AMBROSIA", "Amb"),
                ("BETULACEE", "Bet"),
                ("CUPRESSACEE", "Cup"),
                ("URTICACEE", "Urt"),
                ("OLEACEE", "Ole"),
            ):
                if kw in taxa_upper:
                    parsed_vars.append(label)
            stations.append(
                StationInfo(
                    station_id=sid,
                    name=str(item.get("nome") or sid),
                    comune=str(item.get("comune") or ""),
                    province=str(item.get("sigla_provincia") or ""),
                    latitude=slat,
                    longitude=slon,
                    distance_km=dist,
                    variables=parsed_vars,
                    extra={"taxa_count": len(taxa_keys)},
                )
            )
        stations.sort(key=lambda s: s.distance_km if s.distance_km is not None else 9999.0)
        return stations

    async def async_fetch_marine_buoys(self, lat: float, lon: float) -> list[StationInfo]:
        proj = quote(json.dumps({"anagrafica": 1}))
        data = await self._get_json(
            f"{ENDPOINT_MAREFE}?projection={proj}&max_results=50"
        )
        stations: list[StationInfo] = []
        for item in data.get("_items") or []:
            anag = item.get("anagrafica") or {}
            slat, slon = _extract_coords(anag.get("geometry"))
            dist = haversine_km(lat, lon, slat, slon) if slat and slon else None
            stations.append(
                StationInfo(
                    station_id=str(item.get("_id")),
                    name=str(anag.get("nome") or item.get("_id")),
                    comune=str(anag.get("comune") or ""),
                    province=str(anag.get("provincia") or ""),
                    latitude=slat,
                    longitude=slon,
                    distance_km=dist,
                )
            )
        stations.sort(key=lambda s: s.distance_km if s.distance_km is not None else 9999.0)
        return stations

    async def async_fetch_bathing_stations(
        self, lat: float, lon: float
    ) -> list[StationInfo]:
        proj = quote(json.dumps({"anagrafica": 1}))
        data = await self._get_json(
            f"{ENDPOINT_BALNEAZIONE}?projection={proj}&max_results=200"
        )
        stations: list[StationInfo] = []
        for item in data.get("_items") or []:
            anag = item.get("anagrafica") or {}
            slat, slon = _extract_coords(anag.get("geometry") or anag.get("loc"))
            dist = haversine_km(lat, lon, slat, slon) if slat and slon else None
            stations.append(
                StationInfo(
                    station_id=str(item.get("_id")),
                    name=str(anag.get("nome_stazione") or item.get("_id")),
                    comune=str((anag.get("comune") or {}).get("nome") or ""),
                    province=str((anag.get("comune") or {}).get("provincia") or ""),
                    latitude=slat,
                    longitude=slon,
                    distance_km=dist,
                )
            )
        stations.sort(key=lambda s: s.distance_km if s.distance_km is not None else 9999.0)
        return stations

    # --- Live Data Fetchers ---

    async def async_get_weather_observation(self, station_id: str) -> WeatherObservation:
        item = await self._get_json(f"{ENDPOINT_METEO_OSSERVATI}/{quote(station_id)}")
        return parse_weather_observation(item)

    async def async_get_weather_bulletin(
        self, province: str, terrain_zone: str
    ) -> WeatherBulletin:
        data = await self._get_json(f"{ENDPOINT_BOLLETTINI}?max_results=1&sort=-_id")
        items = data.get("_items") or []
        if not items:
            raise ArpaeApiError("No weather bulletin returned by ARPAe")
        return parse_weather_bulletin(items[0], province=province, terrain_zone=terrain_zone)

    async def async_get_icon2i_hourly(
        self, lat: float, lon: float
    ) -> list[HourlyForecastItem]:
        url = (
            f"{OPEN_METEO_BASE}?latitude={lat:.4f}&longitude={lon:.4f}"
            "&models=italia_meteo_arpae_icon_2i"
            "&hourly=temperature_2m,relative_humidity_2m,surface_pressure,"
            "wind_speed_10m,wind_direction_10m,precipitation,"
            "precipitation_probability,weather_code,is_day"
            "&forecast_days=3&timezone=Europe/Rome"
        )
        payload = await self._get_json(url)
        return parse_icon2i_hourly(payload)

    async def async_get_alerts(self, zone_id: str) -> AlertData:
        payload = await self._get_json(ENDPOINT_ALLERTA_STATO)
        return parse_alerts(payload, zone_id=zone_id)

    async def async_get_air_quality(
        self, province: str, station_id: str, station_name: str = ""
    ) -> AirQualityData:
        qa_data = await self._get_json(f"{ENDPOINT_QA_BOLLETTINI}?max_results=1&sort=-_id")
        qa_item = (qa_data.get("_items") or [None])[0]

        where_valid = quote(json.dumps({"validato": True}))
        traffic_item = None
        try:
            tr_data = await self._get_json(
                f"{ENDPOINT_QA_TRAFFICO}?where={where_valid}&max_results=1&sort=-_id"
            )
            traffic_item = (tr_data.get("_items") or [None])[0]
        except ArpaeApiError as err:
            _LOGGER.debug("Traffic restriction bulletin unavailable: %s", err)

        dust_item = None
        try:
            du_data = await self._get_json(f"{ENDPOINT_QA_DUST}?max_results=1&sort=-_id")
            dust_item = (du_data.get("_items") or [None])[0]
        except ArpaeApiError as err:
            _LOGGER.debug("Dust episodes endpoint unavailable: %s", err)

        return parse_air_quality(
            qa_item, traffic_item, dust_item, province, station_id, station_name
        )

    async def async_get_hydro(
        self, station_id: str, station_name: str = ""
    ) -> HydroData:
        readings: list[dict[str, Any]] = []
        item = await self._get_json(f"{ENDPOINT_METEO_OSSERVATI}/{quote(str(station_id))}")
        dati = item.get("dati") or {}
        if isinstance(dati, dict):
            for day_key in sorted(dati.keys(), reverse=True):
                day_d = dati.get(day_key) or {}
                if not isinstance(day_d, dict):
                    continue
                for hour_key in sorted(day_d.keys(), reverse=True):
                    vals = day_d.get(hour_key) or {}
                    if not isinstance(vals, dict):
                        continue
                    val = None
                    for h_key in (
                        "livello_idro",
                        "livello_idrometrico",
                        "livello_idrometrico_istantaneo",
                    ):
                        if vals.get(h_key) is not None:
                            val = vals.get(h_key)
                            break
                    if val is not None:
                        try:
                            dt = datetime.strptime(
                                f"{day_key}{hour_key}", "%Y%m%d%H%M"
                            ).replace(tzinfo=UTC)
                            reftime = dt.strftime("%a, %d %b %Y %H:%M:%S GMT")
                        except ValueError:
                            reftime = ""
                        readings.append(
                            {
                                "station_id": str(station_id),
                                "reftime": reftime,
                                "value": val,
                            }
                        )
                        if len(readings) >= 2:
                            break
                if len(readings) >= 2:
                    break

        raw_t = await self._get_json(ENDPOINT_ALLERTA_IDRO_SOGLIE)
        thresholds: list[dict[str, Any]] | None = raw_t if isinstance(raw_t, list) else None

        return parse_hydro_reading(readings, thresholds, station_id, station_name)

    async def async_get_pollen(
        self, station_id: str, station_name: str = ""
    ) -> PollenData:
        data = await self._get_json(
            f"{ENDPOINT_POLLINI_BOLLETTINI}?max_results=1&sort=-_id"
        )
        items = data.get("_items") or []
        if not items:
            raise ArpaeApiError("No pollen bulletin returned by ARPAe")
        return parse_pollen(items[0], station_id=station_id, station_name=station_name)

    async def async_get_uv_heatwave(self, province: str) -> UvHeatwaveData:
        uv_item = None
        try:
            uv_data = await self._get_json(
                f"{ENDPOINT_UV_PREVISIONI}?max_results=1&sort=-_id"
            )
            uv_item = (uv_data.get("_items") or [None])[0]
        except ArpaeApiError as err:
            _LOGGER.debug("UV forecast unavailable: %s", err)

        hw_item = None
        try:
            proj = quote(json.dumps({"_id": 1, "thom": 1, "date": 1}))
            hw_data = await self._get_json(
                f"{ENDPOINT_ONDE_CALORE}?projection={proj}&max_results=1&sort=-_id"
            )
            hw_item = (hw_data.get("_items") or [None])[0]
        except ArpaeApiError as err:
            _LOGGER.debug("Heatwave bulletin unavailable: %s", err)

        result = parse_uv_heatwave(uv_item, hw_item, province=province)
        if result.uv_map_url:
            try:
                result.uv_image_bytes = await self._get_bytes(result.uv_map_url)
            except ArpaeApiError as err:
                _LOGGER.debug("UV map image download failed: %s", err)
        return result

    async def async_get_coastal(
        self,
        lat: float,
        lon: float,
        buoy_id: str | None = None,
        bathing_id: str | None = None,
    ) -> CoastalData:
        buoy_item = None
        if buoy_id:
            try:
                buoy_item = await self._get_json(f"{ENDPOINT_MAREFE}/{quote(buoy_id)}")
            except ArpaeApiError as err:
                _LOGGER.debug("Marine buoy %s unavailable: %s", buoy_id, err)

        mareo_item = None
        try:
            m_data = await self._get_json(
                f"{ENDPOINT_MAREOGRAMMI}?max_results=1&sort=-_id"
            )
            mareo_item = (m_data.get("_items") or [None])[0]
        except ArpaeApiError as err:
            _LOGGER.debug("Mareogrammi unavailable: %s", err)

        bath_item = None
        if bathing_id:
            try:
                bath_item = await self._get_json(
                    f"{ENDPOINT_BALNEAZIONE}/{quote(bathing_id)}"
                )
            except ArpaeApiError as err:
                _LOGGER.debug("Bathing station %s unavailable: %s", bathing_id, err)

        return parse_coastal(buoy_item, mareo_item, bath_item, lat=lat, lon=lon)

    async def async_get_snow(
        self, station_id: str, station_name: str = ""
    ) -> SnowData:
        """Fetch live snow depth for a mountain nivometro station."""
        data = await self._get_json(f"{ENDPOINT_NEVE}?max_results=200&sort=-reftime")
        items = data.get("_items") or []

        resolved_name = station_name
        altitude_m: float | None = None
        try:
            meta = await self._get_json(
                f"{ENDPOINT_STAZIONI_ANAGRAFICA}/{quote(str(station_id))}"
            )
            anag = meta.get("anagrafica") or {}
            resolved_name = resolved_name or str(anag.get("nome") or station_id)
            altitude_m = _to_float(anag.get("altitudine"))
        except ArpaeApiError as err:
            _LOGGER.debug("Snow station %s metadata lookup failed: %s", station_id, err)

        return parse_snow_reading(
            items, station_id=station_id, station_name=resolved_name, altitude_m=altitude_m
        )

    async def async_get_radar(self) -> RadarData:
        data = await self._get_json(
            f"{ENDPOINT_RADAR_PIOGGIA}?max_results=1&sort=-_id"
        )
        items = data.get("_items") or []
        if not items:
            raise ArpaeApiError("No radar frame returned by ARPAe")
        return parse_radar(items[0])
