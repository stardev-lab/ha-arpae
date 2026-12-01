"""Config flow and options flow for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import ArpaeApiClient, ArpaeApiError, detect_nearest_province
from .const import (
    ALERT_ZONES,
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
    CONF_ENABLE_UV_HEATWAVE,
    CONF_HYDRO_STATION_ID,
    CONF_LATITUDE,
    CONF_LOCATION_NAME,
    CONF_LONGITUDE,
    CONF_MARINE_BUOY_ID,
    CONF_POLLEN_STATION_ID,
    CONF_PROVINCE,
    CONF_SCAN_INTERVAL,
    CONF_TERRAIN_ZONE,
    CONF_WEATHER_STATION_ID,
    DEFAULT_SCAN_INTERVAL_MIN,
    DOMAIN,
    PROVINCE_DEFAULT_ALERT_ZONE,
    PROVINCES,
    TERRAIN_ZONES,
)
from .models import StationInfo

_LOGGER = logging.getLogger(__name__)


def _station_options(stations: list[StationInfo], limit: int = 30) -> list[SelectOptionDict]:
    opts: list[SelectOptionDict] = []
    for st in stations[:limit]:
        dist_str = f" ({st.distance_km:.1f} km)" if st.distance_km is not None else ""
        prov_str = f" [{st.province}]" if st.province else ""
        opts.append(
            SelectOptionDict(
                value=st.station_id,
                label=f"{st.name}{prov_str}{dist_str}",
            )
        )
    return opts


class ArpaeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ARPAe Emilia-Romagna Meteo."""

    VERSION = 1

    def __init__(self) -> None:
        self._user_data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 1: location, province, terrain zone, alert zone, and modules."""
        if user_input is not None:
            self._user_data = dict(user_input)
            return await self.async_step_stations()

        lat = round(float(self.hass.config.latitude), 5)
        lon = round(float(self.hass.config.longitude), 5)
        default_prov = detect_nearest_province(lat, lon)
        default_alert = PROVINCE_DEFAULT_ALERT_ZONE.get(default_prov, "D1")
        default_name = self.hass.config.location_name or PROVINCES[default_prov]

        schema = vol.Schema(
            {
                vol.Required(CONF_LOCATION_NAME, default=default_name): str,
                vol.Required(CONF_LATITUDE, default=lat): vol.Coerce(float),
                vol.Required(CONF_LONGITUDE, default=lon): vol.Coerce(float),
                vol.Required(CONF_PROVINCE, default=default_prov): vol.In(PROVINCES),
                vol.Required(CONF_TERRAIN_ZONE, default="P"): vol.In(TERRAIN_ZONES),
                vol.Required(CONF_ALERT_ZONE, default=default_alert): vol.In(ALERT_ZONES),
                vol.Optional(CONF_ENABLE_ALERTS, default=True): bool,
                vol.Optional(CONF_ENABLE_RADAR, default=True): bool,
                vol.Optional(CONF_ENABLE_AIR_QUALITY, default=True): bool,
                vol.Optional(CONF_ENABLE_HYDRO, default=True): bool,
                vol.Optional(CONF_ENABLE_POLLEN, default=True): bool,
                vol.Optional(CONF_ENABLE_UV_HEATWAVE, default=True): bool,
                vol.Optional(CONF_ENABLE_COASTAL, default=False): bool,
                vol.Optional(CONF_ENABLE_ICON2I_HOURLY, default=False): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: select nearest ARPAe monitoring stations (auto pre-selected)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**self._user_data, **user_input}
            title = data.get(CONF_LOCATION_NAME) or PROVINCES.get(
                data.get(CONF_PROVINCE, "BO"), "Emilia-Romagna"
            )
            return self.async_create_entry(title=title, data=data)

        lat = float(self._user_data[CONF_LATITUDE])
        lon = float(self._user_data[CONF_LONGITUDE])
        client = ArpaeApiClient(async_get_clientsession(self.hass))

        fields: dict[Any, Any] = {}

        # Weather stations
        try:
            w_stations = await client.async_fetch_weather_stations(lat, lon)
            if w_stations:
                fields[
                    vol.Required(
                        CONF_WEATHER_STATION_ID, default=w_stations[0].station_id
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=_station_options(w_stations, 40),
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
        except ArpaeApiError as err:
            _LOGGER.warning("Could not fetch ARPAe weather stations: %s", err)
            errors["base"] = "cannot_connect"

        # Hydro stations
        if self._user_data.get(CONF_ENABLE_HYDRO, True):
            try:
                h_stations = await client.async_fetch_hydro_stations(lat, lon)
                if h_stations:
                    fields[
                        vol.Optional(
                            CONF_HYDRO_STATION_ID, default=h_stations[0].station_id
                        )
                    ] = SelectSelector(
                        SelectSelectorConfig(
                            options=_station_options(h_stations, 40),
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
            except ArpaeApiError as err:
                _LOGGER.debug("Hydro stations fetch failed: %s", err)

        # Air quality stations
        if self._user_data.get(CONF_ENABLE_AIR_QUALITY, True):
            try:
                aq_stations = await client.async_fetch_aq_stations(lat, lon)
                if aq_stations:
                    fields[
                        vol.Optional(
                            CONF_AQ_STATION_ID, default=aq_stations[0].station_id
                        )
                    ] = SelectSelector(
                        SelectSelectorConfig(
                            options=_station_options(aq_stations, 40),
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
            except ArpaeApiError as err:
                _LOGGER.debug("AQ stations fetch failed: %s", err)

        # Pollen stations
        if self._user_data.get(CONF_ENABLE_POLLEN, True):
            try:
                p_stations = await client.async_fetch_pollen_stations(lat, lon)
                if p_stations:
                    fields[
                        vol.Optional(
                            CONF_POLLEN_STATION_ID, default=p_stations[0].station_id
                        )
                    ] = SelectSelector(
                        SelectSelectorConfig(
                            options=_station_options(p_stations, 20),
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
            except ArpaeApiError as err:
                _LOGGER.debug("Pollen stations fetch failed: %s", err)

        # Coastal / marine stations
        if self._user_data.get(CONF_ENABLE_COASTAL, False):
            try:
                buoys = await client.async_fetch_marine_buoys(lat, lon)
                if buoys:
                    fields[
                        vol.Optional(CONF_MARINE_BUOY_ID, default=buoys[0].station_id)
                    ] = SelectSelector(
                        SelectSelectorConfig(
                            options=_station_options(buoys, 15),
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
            except ArpaeApiError as err:
                _LOGGER.debug("Marine buoys fetch failed: %s", err)

            try:
                bathing = await client.async_fetch_bathing_stations(lat, lon)
                if bathing:
                    fields[
                        vol.Optional(
                            CONF_BATHING_STATION_ID, default=bathing[0].station_id
                        )
                    ] = SelectSelector(
                        SelectSelectorConfig(
                            options=_station_options(bathing, 40),
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
            except ArpaeApiError as err:
                _LOGGER.debug("Bathing stations fetch failed: %s", err)

        return self.async_show_form(
            step_id="stations",
            data_schema=vol.Schema(fields),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return ArpaeOptionsFlow(config_entry)


class ArpaeOptionsFlow(OptionsFlow):
    """Handle options flow for ARPAe Emilia-Romagna Meteo."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        def _val(key: str, default: Any) -> Any:
            return self._entry.options.get(key, self._entry.data.get(key, default))

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_TERRAIN_ZONE, default=_val(CONF_TERRAIN_ZONE, "P")
                ): vol.In(TERRAIN_ZONES),
                vol.Required(
                    CONF_ALERT_ZONE, default=_val(CONF_ALERT_ZONE, "D1")
                ): vol.In(ALERT_ZONES),
                vol.Optional(
                    CONF_ENABLE_ALERTS, default=_val(CONF_ENABLE_ALERTS, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_RADAR, default=_val(CONF_ENABLE_RADAR, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_AIR_QUALITY,
                    default=_val(CONF_ENABLE_AIR_QUALITY, True),
                ): bool,
                vol.Optional(
                    CONF_ENABLE_HYDRO, default=_val(CONF_ENABLE_HYDRO, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_POLLEN, default=_val(CONF_ENABLE_POLLEN, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_UV_HEATWAVE,
                    default=_val(CONF_ENABLE_UV_HEATWAVE, True),
                ): bool,
                vol.Optional(
                    CONF_ENABLE_COASTAL, default=_val(CONF_ENABLE_COASTAL, False)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_ICON2I_HOURLY,
                    default=_val(CONF_ENABLE_ICON2I_HOURLY, False),
                ): bool,
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=_val(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN),
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=120)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
