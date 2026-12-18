"""Data models for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class StationInfo:
    """Metadata for a monitoring station (weather, hydro, air quality, pollen, marine)."""

    station_id: str
    name: str
    province: str = ""
    comune: str = ""
    latitude: float | None = None
    longitude: float | None = None
    altitude: float | None = None
    distance_km: float | None = None
    variables: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class WeatherObservation:
    """Latest real-time observation from an ARPAe weather station."""

    station_id: str
    station_name: str
    timestamp: datetime | None = None
    temperature: float | None = None
    humidity: float | None = None
    pressure: float | None = None
    wind_speed_kmh: float | None = None
    wind_bearing: float | None = None
    precipitation_1h: float | None = None
    precipitation_15m: float | None = None
    solar_radiation: float | None = None
    snow_depth_cm: float | None = None
    dew_point: float | None = None
    apparent_temperature: float | None = None


@dataclass(slots=True)
class DailyForecastItem:
    """Single day forecast from ARPAe bulletin."""

    date: str  # ISO date YYYY-MM-DD
    condition: str  # Standard HA weather condition
    icon_code: str = ""
    description_it: str = ""
    description_en: str = ""
    temp_max: float | None = None
    temp_min: float | None = None
    precipitation_mm: float | None = None
    wind_speed_kmh: float | None = None
    is_trend: bool = False


@dataclass(slots=True)
class HourlyForecastItem:
    """Hourly forecast item from optional Open-Meteo ARPAe ICON-2I feed."""

    datetime_iso: str
    condition: str
    temperature: float | None = None
    humidity: float | None = None
    pressure: float | None = None
    wind_speed_kmh: float | None = None
    wind_bearing: float | None = None
    precipitation_mm: float | None = None
    precipitation_probability: int | None = None


@dataclass(slots=True)
class WeatherBulletin:
    """Parsed ARPAe regional/provincial weather bulletin."""

    bulletin_date: str
    emission: str = ""
    summary_sky: str = ""
    summary_temp: str = ""
    summary_wind: str = ""
    summary_sea: str = ""
    trend_text: str = ""
    current_condition: str | None = None
    daily: list[DailyForecastItem] = field(default_factory=list)


@dataclass(slots=True)
class AlertData:
    """Official Protezione Civile Emilia-Romagna alert status for a sub-zone."""

    zone_id: str
    emission: str = ""
    title: str = ""
    pdf_url: str = ""
    overall_level: str | None = None  # green | yellow | orange | red | None (unknown)
    hazards: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class AirQualityData:
    """Air quality measurements, traffic restrictions, and dust episodes."""

    station_id: str
    station_name: str
    province: str = ""
    date: str = ""
    pm10: float | None = None
    pm25: float | None = None
    no2: float | None = None
    o3_max_1h: float | None = None
    o3_max_8h: float | None = None
    so2: float | None = None
    co: float | None = None
    benzene: float | None = None
    pm10_exceedances_year: int | None = None
    o3_exceedances_year: int | None = None
    traffic_status: str | None = None  # verde | giallo | rosso
    traffic_next_update: str | None = None
    dust_episodes_year: int | None = None


@dataclass(slots=True)
class HydroData:
    """Real-time river hydrometric station reading and alert thresholds."""

    station_id: str
    station_name: str
    timestamp: datetime | None = None
    level_m: float | None = None
    previous_level_m: float | None = None
    trend: str | None = None  # rising | falling | steady
    threshold_1: float | None = None
    threshold_2: float | None = None
    threshold_3: float | None = None
    alert_level: str | None = None  # green | yellow | orange | red | None (unknown)


@dataclass(slots=True)
class PollenData:
    """Provincial allergenic pollen & spore bulletin."""

    station_id: str
    station_name: str
    bulletin_number: int | None = None
    bulletin_date: str = ""
    valid_from: str = ""
    valid_to: str = ""
    summary: str = ""
    forecast: str = ""
    dominant_family: str | None = None
    dominant_level: str | None = None
    taxa: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(slots=True)
class UvHeatwaveData:
    """UV radiation forecast map and summer heatwave (Thom) index."""

    uv_date: str = ""
    uv_map_url: str | None = None
    uv_image_bytes: bytes | None = None
    heatwave_date: str = ""
    heatwave_level: str | None = None
    heatwave_thom: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class CoastalData:
    """Coastal & marine monitoring (buoy waves/sea temp, tide, bathing water)."""

    buoy_id: str | None = None
    buoy_name: str | None = None
    buoy_timestamp: datetime | None = None
    wave_height_m: float | None = None
    wave_direction_deg: float | None = None
    wave_period_s: float | None = None
    sea_temp_c: float | None = None
    tide_station: str | None = None
    tide_level_m: float | None = None
    tide_timestamp: str | None = None
    bathing_station: str | None = None
    bathing_quality_it: str | None = None
    bathing_quality_en: str | None = None
    bathing_ban: bool | None = None


@dataclass(slots=True)
class SnowData:
    """Real-time mountain snow depth (nivometro) reading."""

    station_id: str
    station_name: str
    altitude_m: float | None = None
    timestamp: datetime | None = None
    snow_depth_cm: float | None = None


@dataclass(slots=True)
class RadarData:
    """Live ARPAe precipitation radar PNG image."""

    valid_at: str = ""
    image_bytes: bytes | None = None
    content_type: str = "image/png"


@dataclass(slots=True)
class ArpaeCoordinatorData:
    """Aggregated data payload exposed by ArpaeDataUpdateCoordinator."""

    observation: WeatherObservation | None = None
    bulletin: WeatherBulletin | None = None
    hourly_forecast: list[HourlyForecastItem] = field(default_factory=list)
    alerts: AlertData | None = None
    air_quality: AirQualityData | None = None
    hydro: HydroData | None = None
    pollen: PollenData | None = None
    uv_heatwave: UvHeatwaveData | None = None
    snow: SnowData | None = None
    coastal: CoastalData | None = None
    radar: RadarData | None = None
    last_errors: dict[str, str] = field(default_factory=dict)
