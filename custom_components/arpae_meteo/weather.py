"""Weather entity for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

from typing import Any

from homeassistant.components.weather import (
    Forecast,
    WeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .conditions import COND_POURING, COND_RAINY
from .const import CONF_ENABLE_ICON2I_HOURLY, DOMAIN
from .coordinator import ArpaeDataUpdateCoordinator
from .entity import ArpaeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the ARPAe weather entity."""
    coordinator: ArpaeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([ArpaeWeatherEntity(coordinator)])


class ArpaeWeatherEntity(ArpaeEntity, WeatherEntity):
    """Representation of ARPAe Emilia-Romagna weather and forecasts."""

    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS

    def __init__(self, coordinator: ArpaeDataUpdateCoordinator) -> None:
        super().__init__(coordinator, "weather", module_key="weather")
        features = WeatherEntityFeature.FORECAST_DAILY
        if coordinator._cfg(CONF_ENABLE_ICON2I_HOURLY, False):
            features |= WeatherEntityFeature.FORECAST_HOURLY
        self._attr_supported_features = features

    @property
    def condition(self) -> str | None:
        data = self.coordinator.data
        obs = data.observation
        # Override with live rain if station reports active precipitation
        if obs and obs.precipitation_1h is not None:
            if obs.precipitation_1h >= 6.0:
                return COND_POURING
            if obs.precipitation_1h >= 0.3:
                return COND_RAINY
        if data.bulletin and data.bulletin.current_condition:
            return data.bulletin.current_condition
        if data.hourly_forecast:
            return data.hourly_forecast[0].condition
        return None

    @property
    def native_temperature(self) -> float | None:
        obs = self.coordinator.data.observation
        return obs.temperature if obs else None

    @property
    def native_apparent_temperature(self) -> float | None:
        obs = self.coordinator.data.observation
        return obs.apparent_temperature if obs else None

    @property
    def native_dew_point(self) -> float | None:
        obs = self.coordinator.data.observation
        return obs.dew_point if obs else None

    @property
    def humidity(self) -> float | None:
        obs = self.coordinator.data.observation
        return obs.humidity if obs else None

    @property
    def native_pressure(self) -> float | None:
        obs = self.coordinator.data.observation
        return obs.pressure if obs else None

    @property
    def native_wind_speed(self) -> float | None:
        obs = self.coordinator.data.observation
        return obs.wind_speed_kmh if obs else None

    @property
    def wind_bearing(self) -> float | None:
        obs = self.coordinator.data.observation
        return obs.wind_bearing if obs else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        attrs: dict[str, Any] = {}
        if data.observation:
            attrs["weather_station"] = data.observation.station_name
            attrs["weather_station_id"] = data.observation.station_id
            if data.observation.timestamp:
                attrs["observation_time"] = data.observation.timestamp.isoformat()
        if data.bulletin:
            attrs["bulletin_date"] = data.bulletin.bulletin_date
            attrs["bulletin_emission"] = data.bulletin.emission
            attrs["summary_sky"] = data.bulletin.summary_sky
            attrs["summary_temp"] = data.bulletin.summary_temp
            attrs["summary_wind"] = data.bulletin.summary_wind
            attrs["trend_text"] = data.bulletin.trend_text
        if data.alerts:
            attrs["alert_level"] = data.alerts.overall_level
            attrs["alert_zone"] = data.alerts.zone_id
        return attrs

    async def async_forecast_daily(self) -> list[Forecast] | None:
        bulletin = self.coordinator.data.bulletin
        if not bulletin or not bulletin.daily:
            return None
        lang = (getattr(self.hass.config, "language", "it") or "it").lower()
        forecasts: list[Forecast] = []
        for item in bulletin.daily:
            fc: Forecast = {
                "datetime": item.date,
                "condition": item.condition,
            }
            if item.temp_max is not None:
                fc["native_temperature"] = item.temp_max
            if item.temp_min is not None:
                fc["native_templow"] = item.temp_min
            if item.precipitation_mm is not None:
                fc["native_precipitation"] = item.precipitation_mm
            if item.wind_speed_kmh is not None:
                fc["native_wind_speed"] = item.wind_speed_kmh
            desc = item.description_en if lang.startswith("en") else item.description_it
            if desc:
                fc["arpae_description"] = desc
            if item.is_trend:
                fc["is_trend"] = True
            forecasts.append(fc)
        return forecasts

    async def async_forecast_hourly(self) -> list[Forecast] | None:
        hourly = self.coordinator.data.hourly_forecast
        if not hourly:
            return None
        forecasts: list[Forecast] = []
        for item in hourly:
            fc: Forecast = {
                "datetime": item.datetime_iso,
                "condition": item.condition,
            }
            if item.temperature is not None:
                fc["native_temperature"] = item.temperature
            if item.humidity is not None:
                fc["humidity"] = item.humidity
            if item.pressure is not None:
                fc["native_pressure"] = item.pressure
            if item.wind_speed_kmh is not None:
                fc["native_wind_speed"] = item.wind_speed_kmh
            if item.wind_bearing is not None:
                fc["wind_bearing"] = item.wind_bearing
            if item.precipitation_mm is not None:
                fc["native_precipitation"] = item.precipitation_mm
            if item.precipitation_probability is not None:
                fc["precipitation_probability"] = item.precipitation_probability
            forecasts.append(fc)
        return forecasts
