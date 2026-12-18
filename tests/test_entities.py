"""Unit tests for coordinator fault isolation and HA entity platforms."""

from __future__ import annotations

import asyncio
import unittest

from tests.ha_stubs import install_ha_stubs

install_ha_stubs()

from homeassistant.config_entries import ConfigEntry  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402

from custom_components.arpae_meteo.api import ArpaeApiError  # noqa: E402
from custom_components.arpae_meteo.binary_sensor import (  # noqa: E402
    BINARY_SENSORS,
    ArpaeBinarySensorEntity,
)
from custom_components.arpae_meteo.const import (  # noqa: E402
    CONF_AQ_STATION_ID,
    CONF_ENABLE_AIR_QUALITY,
    CONF_ENABLE_ALERTS,
    CONF_ENABLE_COASTAL,
    CONF_ENABLE_HYDRO,
    CONF_ENABLE_ICON2I_HOURLY,
    CONF_ENABLE_POLLEN,
    CONF_ENABLE_RADAR,
    CONF_ENABLE_SNOW,
    CONF_ENABLE_UV_HEATWAVE,
    CONF_HYDRO_STATION_ID,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_POLLEN_STATION_ID,
    CONF_PROVINCE,
    CONF_SNOW_STATION_ID,
    CONF_WEATHER_STATION_ID,
)
from custom_components.arpae_meteo.coordinator import (  # noqa: E402
    ArpaeDataUpdateCoordinator,
)
from custom_components.arpae_meteo.image import ArpaeRadarImageEntity  # noqa: E402
from custom_components.arpae_meteo.models import (  # noqa: E402
    AirQualityData,
    AlertData,
    CoastalData,
    DailyForecastItem,
    HourlyForecastItem,
    HydroData,
    PollenData,
    RadarData,
    SnowData,
    UvHeatwaveData,
    WeatherBulletin,
    WeatherObservation,
)
from custom_components.arpae_meteo.sensor import SENSORS, ArpaeSensorEntity  # noqa: E402
from custom_components.arpae_meteo.weather import ArpaeWeatherEntity  # noqa: E402


class FakeClient:
    """Fake ARPAe API client where pollen intentionally fails to test fault isolation."""

    async def async_get_weather_observation(self, station_id: str) -> WeatherObservation:
        return WeatherObservation(
            station_id=station_id,
            station_name="Bologna Urbana",
            temperature=8.2,
            humidity=76.0,
            pressure=1015.0,
            wind_speed_kmh=12.0,
            precipitation_1h=0.5,
            dew_point=4.2,
            apparent_temperature=6.3,
        )

    async def async_get_weather_bulletin(self, province: str, terrain_zone: str) -> WeatherBulletin:
        return WeatherBulletin(
            bulletin_date="2026-12-01",
            emission="1 dic 2026",
            summary_sky="Cielo nuvoloso",
            current_condition="cloudy",
            daily=[
                DailyForecastItem(
                    date="2026-12-01",
                    condition="rainy",
                    description_it="Pioggia debole",
                    temp_max=10.0,
                    temp_min=3.0,
                )
            ],
        )

    async def async_get_icon2i_hourly(self, lat: float, lon: float) -> list[HourlyForecastItem]:
        return [HourlyForecastItem(datetime_iso="2026-12-01T12:00", condition="rainy", temperature=8.5)]

    async def async_get_alerts(self, zone_id: str) -> AlertData:
        return AlertData(zone_id=zone_id, overall_level="yellow", hazards={"temporali": "yellow"})

    async def async_get_air_quality(self, province: str, station_id: str) -> AirQualityData:
        return AirQualityData(
            station_id=station_id,
            station_name="Porta San Felice",
            province=province,
            pm10=54.0,
            o3_max_1h=90.0,
            traffic_status="giallo",
        )

    async def async_get_hydro(self, station_id: str) -> HydroData:
        return HydroData(station_id=station_id, station_name="Reno", level_m=1.8, alert_level="yellow")

    async def async_get_pollen(self, station_id: str) -> PollenData:
        raise ArpaeApiError("Simulated pollen outage")

    async def async_get_uv_heatwave(self, province: str) -> UvHeatwaveData:
        return UvHeatwaveData(uv_date="20261201", heatwave_level="nessun disagio")

    async def async_get_snow(self, station_id: str) -> SnowData:
        return SnowData(
            station_id=station_id,
            station_name="Lago Scaffaiolo",
            altitude_m=1794.0,
            snow_depth_cm=13.0,
        )

    async def async_get_coastal(self, lat: float, lon: float, buoy_id=None, bathing_id=None) -> CoastalData:
        return CoastalData(wave_height_m=0.9, sea_temp_c=14.0, bathing_ban=True)

    async def async_get_radar(self) -> RadarData:
        return RadarData(valid_at="2026-12-01T11:25:00Z", image_bytes=b"PNGDATA")


class TestCoordinatorAndEntities(unittest.TestCase):
    def test_end_to_end_coordinator_and_entities(self) -> None:
        hass = HomeAssistant()
        entry = ConfigEntry(
            data={
                CONF_LATITUDE: 44.49,
                CONF_LONGITUDE: 11.34,
                CONF_PROVINCE: "BO",
                CONF_WEATHER_STATION_ID: "2295",
                CONF_HYDRO_STATION_ID: "5570",
                CONF_AQ_STATION_ID: "7000001",
                CONF_POLLEN_STATION_ID: "4181",
                CONF_SNOW_STATION_ID: "5569",
                CONF_ENABLE_ALERTS: True,
                CONF_ENABLE_RADAR: True,
                CONF_ENABLE_AIR_QUALITY: True,
                CONF_ENABLE_HYDRO: True,
                CONF_ENABLE_POLLEN: True,
                CONF_ENABLE_UV_HEATWAVE: True,
                CONF_ENABLE_SNOW: True,
                CONF_ENABLE_COASTAL: True,
                CONF_ENABLE_ICON2I_HOURLY: True,
            }
        )
        coord = ArpaeDataUpdateCoordinator(hass, entry, client=FakeClient())
        asyncio.run(coord.async_refresh())

        # Fault isolation: pollen failed, but all other modules succeeded!
        self.assertIn("pollen", coord.data.last_errors)
        self.assertIsNotNone(coord.data.observation)
        self.assertIsNotNone(coord.data.alerts)

        # Weather entity: live precipitation 0.5mm overrides cloudy -> rainy
        weather = ArpaeWeatherEntity(coord)
        self.assertEqual(weather.condition, "rainy")
        self.assertEqual(weather.native_temperature, 8.2)
        daily = asyncio.run(weather.async_forecast_daily())
        hourly = asyncio.run(weather.async_forecast_hourly())
        self.assertEqual(len(daily), 1)
        self.assertEqual(len(hourly), 1)

        # Sensors & per-category device grouping
        sensors_by_key = {d.key: ArpaeSensorEntity(coord, d) for d in SENSORS}
        self.assertEqual(sensors_by_key["pm10"].native_value, 54.0)
        self.assertEqual(sensors_by_key["traffic_restrictions"].native_value, "giallo")
        self.assertEqual(sensors_by_key["river_level"].native_value, 1.8)
        self.assertEqual(sensors_by_key["wave_height"].native_value, 0.9)
        self.assertNotEqual(
            sensors_by_key["temperature"]._attr_device_info["identifiers"],
            sensors_by_key["pm10"]._attr_device_info["identifiers"],
        )
        self.assertNotEqual(
            sensors_by_key["pm10"]._attr_device_info["identifiers"],
            sensors_by_key["river_level"]._attr_device_info["identifiers"],
        )
        self.assertNotEqual(
            sensors_by_key["river_level"]._attr_device_info["identifiers"],
            sensors_by_key["pollen_level"]._attr_device_info["identifiers"],
        )
        # Verify reference station appears in each device's subtitle (model)
        self.assertEqual(
            sensors_by_key["temperature"]._attr_device_info["model"],
            "Stazione: Bologna Urbana",
        )
        self.assertEqual(
            sensors_by_key["pm10"]._attr_device_info["model"],
            "Centralina: Porta San Felice",
        )
        self.assertEqual(
            sensors_by_key["river_level"]._attr_device_info["model"],
            "Stazione: Reno",
        )
        # Verify contextual configuration_url per category
        self.assertEqual(
            sensors_by_key["river_level"]._attr_device_info["configuration_url"],
            "https://allertameteo.regione.emilia-romagna.it/livello-idrometrico",
        )
        self.assertEqual(
            sensors_by_key["pm10"]._attr_device_info["configuration_url"],
            "https://www.arpae.it/it/temi-ambientali/aria/dati-qualita-aria",
        )
        self.assertEqual(
            sensors_by_key["alert_level"]._attr_device_info["configuration_url"],
            "https://allertameteo.regione.emilia-romagna.it/allerte-e-bollettini",
        )
        # Verify dynamic river station placeholders on the 3 hydrology entities
        self.assertEqual(
            sensors_by_key["river_level"]._attr_translation_placeholders,
            {"station": "Reno"},
        )
        self.assertEqual(
            sensors_by_key["river_alert_level"]._attr_translation_placeholders,
            {"station": "Reno"},
        )
        # Verify dedicated Snow module device and dynamic station name
        self.assertEqual(sensors_by_key["snow_depth"].native_value, 13.0)
        self.assertEqual(
            sensors_by_key["snow_depth"]._attr_device_info["model"],
            "Stazione: Lago Scaffaiolo (1794 m)",
        )
        self.assertEqual(
            sensors_by_key["snow_depth"]._attr_translation_placeholders,
            {"station": "Lago Scaffaiolo"},
        )

        # Binary sensors
        bins_by_key = {d.key: ArpaeBinarySensorEntity(coord, d) for d in BINARY_SENSORS}
        self.assertTrue(bins_by_key["weather_alert_active"].is_on)
        self.assertTrue(bins_by_key["river_alert_active"].is_on)
        self.assertTrue(bins_by_key["pm10_exceedance"].is_on)
        self.assertFalse(bins_by_key["o3_exceedance"].is_on)
        self.assertTrue(bins_by_key["traffic_emergency_active"].is_on)
        self.assertTrue(bins_by_key["bathing_ban_active"].is_on)

        # Radar image entity
        radar_ent = ArpaeRadarImageEntity(hass, coord)
        self.assertEqual(asyncio.run(radar_ent.async_image()), b"PNGDATA")

        # Failed pollen module must be unavailable (not stuck available with None/stale data)
        self.assertFalse(sensors_by_key["pollen_level"].available)
        self.assertTrue(sensors_by_key["river_level"].available)

        # Diagnostics must redact latitude, longitude, location_name, and title
        from custom_components.arpae_meteo.const import CONF_LOCATION_NAME, DOMAIN
        from custom_components.arpae_meteo.diagnostics import (
            async_get_config_entry_diagnostics,
        )

        entry.data[CONF_LOCATION_NAME] = "Casinalbo"
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coord
        diag = asyncio.run(async_get_config_entry_diagnostics(hass, entry))
        self.assertEqual(diag["entry"]["title"], "**REDACTED**")
        self.assertEqual(diag["entry"]["data"][CONF_LATITUDE], "**REDACTED**")
        self.assertEqual(diag["entry"]["data"][CONF_LONGITUDE], "**REDACTED**")
        self.assertEqual(diag["entry"]["data"][CONF_LOCATION_NAME], "**REDACTED**")


if __name__ == "__main__":
    unittest.main()
