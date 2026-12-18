"""DataUpdateCoordinator for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ArpaeApiClient, ArpaeApiError
from .const import (
    CONF_ALERT_ZONE,
    CONF_AQ_STATION_ID,
    CONF_BATHING_STATION_ID,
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
    CONF_MARINE_BUOY_ID,
    CONF_POLLEN_STATION_ID,
    CONF_PROVINCE,
    CONF_SCAN_INTERVAL,
    CONF_SNOW_STATION_ID,
    CONF_TERRAIN_ZONE,
    CONF_WEATHER_STATION_ID,
    DEFAULT_SCAN_INTERVAL_MIN,
    DOMAIN,
    REFRESH_AIR_QUALITY,
    REFRESH_ALERTS,
    REFRESH_BULLETIN,
    REFRESH_COASTAL,
    REFRESH_HYDRO,
    REFRESH_ICON2I,
    REFRESH_POLLEN,
    REFRESH_RADAR,
    REFRESH_SNOW,
    REFRESH_UV_HEATWAVE,
    REFRESH_WEATHER_OBS,
)
from .models import ArpaeCoordinatorData

_LOGGER = logging.getLogger(__name__)
MAX_CONSECUTIVE_FAILURES = 2


class ArpaeDataUpdateCoordinator(DataUpdateCoordinator[ArpaeCoordinatorData]):
    """Coordinate polling of ARPAe, Allerta Meteo ER, and optional ICON-2I feeds."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: ArpaeApiClient | None = None,
    ) -> None:
        self.entry = entry
        self.client = client or ArpaeApiClient(async_get_clientsession(hass))
        self._last_fetch: dict[str, float] = {}
        self._consecutive_failures: dict[str, int] = {}
        self._cached = ArpaeCoordinatorData()

        scan_min = int(
            entry.options.get(
                CONF_SCAN_INTERVAL,
                entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN),
            )
        )
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(minutes=max(5, scan_min)),
        )

    def _cfg(self, key: str, default: Any = None) -> Any:
        """Read config option with fallback to entry.data."""
        if key in self.entry.options:
            return self.entry.options[key]
        return self.entry.data.get(key, default)

    def _is_due(self, module: str, min_interval_sec: int, now: float) -> bool:
        if self._consecutive_failures.get(module, 0) > 0:
            return True
        last = self._last_fetch.get(module)
        return last is None or (now - last) >= min_interval_sec

    def is_module_available(self, module: str | None) -> bool:
        """Return False when a module has no data or keeps failing consecutively."""
        if not module:
            return True
        if module == "weather":
            return self.is_module_available("observation") or self.is_module_available(
                "bulletin"
            )
        failures = self._consecutive_failures.get(module, 0)
        if failures >= MAX_CONSECUTIVE_FAILURES:
            return False
        if failures > 0 and getattr(self._cached, module, None) is None:
            return False
        return True

    async def _async_update_data(self) -> ArpaeCoordinatorData:
        now = time.monotonic()
        errors: dict[str, str] = {}

        province: str = self._cfg(CONF_PROVINCE, "BO")
        terrain_zone: str = self._cfg(CONF_TERRAIN_ZONE, "P")
        alert_zone: str = self._cfg(CONF_ALERT_ZONE, "D1")
        lat: float = float(self._cfg(CONF_LATITUDE, self.hass.config.latitude))
        lon: float = float(self._cfg(CONF_LONGITUDE, self.hass.config.longitude))

        weather_st = self._cfg(CONF_WEATHER_STATION_ID)
        hydro_st = self._cfg(CONF_HYDRO_STATION_ID)
        aq_st = self._cfg(CONF_AQ_STATION_ID)
        pollen_st = self._cfg(CONF_POLLEN_STATION_ID)
        snow_st = self._cfg(CONF_SNOW_STATION_ID)
        buoy_id = self._cfg(CONF_MARINE_BUOY_ID)
        bathing_id = self._cfg(CONF_BATHING_STATION_ID)

        tasks: dict[str, asyncio.Task[Any]] = {}

        if weather_st and self._is_due("observation", REFRESH_WEATHER_OBS, now):
            tasks["observation"] = asyncio.create_task(
                self.client.async_get_weather_observation(weather_st)
            )
        if self._is_due("bulletin", REFRESH_BULLETIN, now):
            tasks["bulletin"] = asyncio.create_task(
                self.client.async_get_weather_bulletin(province, terrain_zone)
            )
        if self._cfg(CONF_ENABLE_ICON2I_HOURLY, False) and self._is_due(
            "hourly_forecast", REFRESH_ICON2I, now
        ):
            tasks["hourly_forecast"] = asyncio.create_task(
                self.client.async_get_icon2i_hourly(lat, lon)
            )
        if self._cfg(CONF_ENABLE_ALERTS, True) and self._is_due(
            "alerts", REFRESH_ALERTS, now
        ):
            tasks["alerts"] = asyncio.create_task(
                self.client.async_get_alerts(alert_zone)
            )
        if self._cfg(CONF_ENABLE_AIR_QUALITY, True) and aq_st and self._is_due(
            "air_quality", REFRESH_AIR_QUALITY, now
        ):
            tasks["air_quality"] = asyncio.create_task(
                self.client.async_get_air_quality(province, aq_st)
            )
        if self._cfg(CONF_ENABLE_HYDRO, True) and hydro_st and self._is_due(
            "hydro", REFRESH_HYDRO, now
        ):
            tasks["hydro"] = asyncio.create_task(self.client.async_get_hydro(hydro_st))
        if self._cfg(CONF_ENABLE_POLLEN, True) and pollen_st and self._is_due(
            "pollen", REFRESH_POLLEN, now
        ):
            tasks["pollen"] = asyncio.create_task(
                self.client.async_get_pollen(pollen_st)
            )
        if self._cfg(CONF_ENABLE_UV_HEATWAVE, True) and self._is_due(
            "uv_heatwave", REFRESH_UV_HEATWAVE, now
        ):
            tasks["uv_heatwave"] = asyncio.create_task(
                self.client.async_get_uv_heatwave(province)
            )
        if self._cfg(CONF_ENABLE_SNOW, False) and snow_st and self._is_due(
            "snow", REFRESH_SNOW, now
        ):
            tasks["snow"] = asyncio.create_task(self.client.async_get_snow(snow_st))
        if self._cfg(CONF_ENABLE_COASTAL, False) and self._is_due(
            "coastal", REFRESH_COASTAL, now
        ):
            tasks["coastal"] = asyncio.create_task(
                self.client.async_get_coastal(
                    lat, lon, buoy_id=buoy_id, bathing_id=bathing_id
                )
            )
        if self._cfg(CONF_ENABLE_RADAR, True) and self._is_due(
            "radar", REFRESH_RADAR, now
        ):
            tasks["radar"] = asyncio.create_task(self.client.async_get_radar())

        if tasks:
            results = await asyncio.gather(*tasks.values(), return_exceptions=True)
            for mod, res in zip(tasks.keys(), results, strict=True):
                if isinstance(res, Exception):
                    errors[mod] = str(res)
                    self._consecutive_failures[mod] = (
                        self._consecutive_failures.get(mod, 0) + 1
                    )
                    if self._consecutive_failures[mod] >= MAX_CONSECUTIVE_FAILURES:
                        setattr(
                            self._cached,
                            mod,
                            [] if mod == "hourly_forecast" else None,
                        )
                    _LOGGER.warning(
                        "ARPAe module '%s' update failed (%d consecutive): %s",
                        mod,
                        self._consecutive_failures[mod],
                        res,
                    )
                else:
                    setattr(self._cached, mod, res)
                    self._last_fetch[mod] = now
                    self._consecutive_failures[mod] = 0

        self._cached.last_errors = errors

        if self._cached.observation is None and self._cached.bulletin is None:
            raise UpdateFailed(
                f"Unable to fetch ARPAe weather data: {errors or 'no data'}"
            )

        return self._cached
