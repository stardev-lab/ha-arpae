"""Config flow and options flow for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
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
    CONF_ENABLE_SNOW,
    CONF_ENABLE_UV_HEATWAVE,
    CONF_HYDRO_STATION_ID,
    CONF_LATITUDE,
    CONF_LOCATION_NAME,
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
    PROVINCE_DEFAULT_ALERT_ZONE,
    PROVINCES,
    TERRAIN_ZONES,
)
from .models import StationInfo

_LOGGER = logging.getLogger(__name__)


_WEATHER_VAR_LABELS: tuple[tuple[str, str], ...] = (
    ("temperatura_istantanea_2m", "Temp"),
    ("umidita_istantanea_2m", "Umid"),
    ("precipitazione_cumulata_1h", "Piog"),
    ("velocita_vento_istantanea_10m", "Vento"),
    ("pressione_atmosferica", "Press"),
    ("radiazione_media_oraria_alto", "Sol"),
)


def _format_weather_vars(variables: list[str]) -> str:
    if not variables:
        return ""
    var_set = set(variables)
    tags = [lbl for key, lbl in _WEATHER_VAR_LABELS if key in var_set]
    if tags:
        return f" — {', '.join(tags)}"
    # Pre-formatted badges (e.g. AQ pollutants or pollen families)
    return f" — {', '.join(variables)}"


def _station_options(
    stations: list[StationInfo],
    limit: int = 40,
    include_id: str | None = None,
    show_vars: bool = False,
    show_altitude: bool = False,
) -> list[SelectOptionDict]:
    chosen = list(stations[:limit])
    if include_id and all(s.station_id != include_id for s in chosen):
        for st in stations[limit:]:
            if st.station_id == include_id:
                chosen.append(st)
                break
    opts: list[SelectOptionDict] = []
    for st in chosen:
        dist_str = f" ({st.distance_km:.1f} km)" if st.distance_km is not None else ""
        prov_str = f" [{st.province}]" if st.province else ""
        alt_str = (
            f" {int(round(st.altitude))}m"
            if show_altitude and st.altitude is not None
            else ""
        )
        vars_str = _format_weather_vars(st.variables) if show_vars else ""
        opts.append(
            SelectOptionDict(
                value=st.station_id,
                label=f"{st.name}{prov_str}{alt_str}{dist_str}{vars_str}",
            )
        )
    return opts


def _resolve_default(
    stations: list[StationInfo], current_id: str | None
) -> str:
    if current_id and any(s.station_id == current_id for s in stations):
        return current_id
    return stations[0].station_id


async def _async_build_stations_schema(
    hass: HomeAssistant,
    lat: float,
    lon: float,
    module_cfg: dict[str, Any],
    current_stations: dict[str, Any] | None = None,
) -> tuple[vol.Schema, dict[str, str]]:
    """Fetch distance-sorted ARPAe stations and build the selector schema."""
    current = current_stations or {}
    errors: dict[str, str] = {}
    fields: dict[Any, Any] = {}
    client = ArpaeApiClient(async_get_clientsession(hass))

    # Weather stations
    try:
        w_stations = await client.async_fetch_weather_stations(lat, lon)
        if w_stations:
            cur_w = current.get(CONF_WEATHER_STATION_ID)
            fields[
                vol.Required(
                    CONF_WEATHER_STATION_ID, default=_resolve_default(w_stations, cur_w)
                )
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=_station_options(
                        w_stations, 40, include_id=cur_w, show_vars=True
                    ),
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
    except ArpaeApiError as err:
        _LOGGER.warning("Could not fetch ARPAe weather stations: %s", err)
        errors["base"] = "cannot_connect"

    # Hydro stations
    if module_cfg.get(CONF_ENABLE_HYDRO, True):
        try:
            h_stations = await client.async_fetch_hydro_stations(lat, lon)
            if h_stations:
                cur_h = current.get(CONF_HYDRO_STATION_ID)
                fields[
                    vol.Optional(
                        CONF_HYDRO_STATION_ID,
                        default=_resolve_default(h_stations, cur_h),
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=_station_options(h_stations, 40, include_id=cur_h),
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
        except ArpaeApiError as err:
            _LOGGER.debug("Hydro stations fetch failed: %s", err)

    # Air quality stations
    if module_cfg.get(CONF_ENABLE_AIR_QUALITY, True):
        try:
            aq_stations = await client.async_fetch_aq_stations(lat, lon)
            if aq_stations:
                cur_aq = current.get(CONF_AQ_STATION_ID)
                fields[
                    vol.Optional(
                        CONF_AQ_STATION_ID,
                        default=_resolve_default(aq_stations, cur_aq),
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=_station_options(
                            aq_stations, 40, include_id=cur_aq, show_vars=True
                        ),
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
        except ArpaeApiError as err:
            _LOGGER.debug("AQ stations fetch failed: %s", err)

    # Pollen stations
    if module_cfg.get(CONF_ENABLE_POLLEN, True):
        try:
            p_stations = await client.async_fetch_pollen_stations(lat, lon)
            if p_stations:
                cur_p = current.get(CONF_POLLEN_STATION_ID)
                fields[
                    vol.Optional(
                        CONF_POLLEN_STATION_ID,
                        default=_resolve_default(p_stations, cur_p),
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=_station_options(
                            p_stations, 20, include_id=cur_p, show_vars=True
                        ),
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
        except ArpaeApiError as err:
            _LOGGER.debug("Pollen stations fetch failed: %s", err)

    # Mountain snow-depth stations (nivometri Appennino)
    if module_cfg.get(CONF_ENABLE_SNOW, False):
        try:
            snow_stations = await client.async_fetch_snow_stations(lat, lon)
            if snow_stations:
                cur_s = current.get(CONF_SNOW_STATION_ID)
                fields[
                    vol.Optional(
                        CONF_SNOW_STATION_ID,
                        default=_resolve_default(snow_stations, cur_s),
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=_station_options(
                            snow_stations, 30, include_id=cur_s, show_altitude=True
                        ),
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
        except ArpaeApiError as err:
            _LOGGER.debug("Snow stations fetch failed: %s", err)

    # Coastal / marine stations
    if module_cfg.get(CONF_ENABLE_COASTAL, False):
        try:
            buoys = await client.async_fetch_marine_buoys(lat, lon)
            if buoys:
                cur_b = current.get(CONF_MARINE_BUOY_ID)
                fields[
                    vol.Optional(
                        CONF_MARINE_BUOY_ID, default=_resolve_default(buoys, cur_b)
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=_station_options(buoys, 15, include_id=cur_b),
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
        except ArpaeApiError as err:
            _LOGGER.debug("Marine buoys fetch failed: %s", err)

        try:
            bathing = await client.async_fetch_bathing_stations(lat, lon)
            if bathing:
                cur_bt = current.get(CONF_BATHING_STATION_ID)
                fields[
                    vol.Optional(
                        CONF_BATHING_STATION_ID,
                        default=_resolve_default(bathing, cur_bt),
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=_station_options(bathing, 40, include_id=cur_bt),
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
        except ArpaeApiError as err:
            _LOGGER.debug("Bathing stations fetch failed: %s", err)

    return vol.Schema(fields), errors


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
                vol.Optional(CONF_ENABLE_SNOW, default=False): bool,
                vol.Optional(CONF_ENABLE_COASTAL, default=False): bool,
                vol.Optional(CONF_ENABLE_ICON2I_HOURLY, default=False): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: select nearest ARPAe monitoring stations (auto pre-selected)."""
        if user_input is not None:
            data = {**self._user_data, **user_input}
            title = data.get(CONF_LOCATION_NAME) or PROVINCES.get(
                data.get(CONF_PROVINCE, "BO"), "Emilia-Romagna"
            )
            return self.async_create_entry(title=title, data=data)

        lat = float(self._user_data[CONF_LATITUDE])
        lon = float(self._user_data[CONF_LONGITUDE])
        schema, errors = await _async_build_stations_schema(
            self.hass, lat, lon, self._user_data
        )
        return self.async_show_form(
            step_id="stations",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return ArpaeOptionsFlow(config_entry)


class ArpaeOptionsFlow(OptionsFlow):
    """Handle 2-step options flow (modules/zones + station reconfiguration)."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._entry = config_entry
        self._options: dict[str, Any] = {}

    def _val(self, key: str, default: Any = None) -> Any:
        return self._entry.options.get(key, self._entry.data.get(key, default))

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 1: edit terrain zone, alert zone, enabled modules, and scan interval."""
        if user_input is not None:
            self._options = dict(user_input)
            return await self.async_step_stations()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_TERRAIN_ZONE, default=self._val(CONF_TERRAIN_ZONE, "P")
                ): vol.In(TERRAIN_ZONES),
                vol.Required(
                    CONF_ALERT_ZONE, default=self._val(CONF_ALERT_ZONE, "D1")
                ): vol.In(ALERT_ZONES),
                vol.Optional(
                    CONF_ENABLE_ALERTS, default=self._val(CONF_ENABLE_ALERTS, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_RADAR, default=self._val(CONF_ENABLE_RADAR, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_AIR_QUALITY,
                    default=self._val(CONF_ENABLE_AIR_QUALITY, True),
                ): bool,
                vol.Optional(
                    CONF_ENABLE_HYDRO, default=self._val(CONF_ENABLE_HYDRO, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_POLLEN, default=self._val(CONF_ENABLE_POLLEN, True)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_UV_HEATWAVE,
                    default=self._val(CONF_ENABLE_UV_HEATWAVE, True),
                ): bool,
                vol.Optional(
                    CONF_ENABLE_SNOW, default=self._val(CONF_ENABLE_SNOW, False)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_COASTAL, default=self._val(CONF_ENABLE_COASTAL, False)
                ): bool,
                vol.Optional(
                    CONF_ENABLE_ICON2I_HOURLY,
                    default=self._val(CONF_ENABLE_ICON2I_HOURLY, False),
                ): bool,
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=self._val(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=5,
                        max=120,
                        step=5,
                        unit_of_measurement="min",
                        mode=NumberSelectorMode.SLIDER,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    async def async_step_stations(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: view or change the selected ARPAe monitoring stations."""
        if user_input is not None:
            merged = {**self._options, **user_input}
            return self.async_create_entry(title="", data=merged)

        lat = float(self._val(CONF_LATITUDE, self.hass.config.latitude))
        lon = float(self._val(CONF_LONGITUDE, self.hass.config.longitude))
        current_stations = {
            CONF_WEATHER_STATION_ID: self._val(CONF_WEATHER_STATION_ID),
            CONF_HYDRO_STATION_ID: self._val(CONF_HYDRO_STATION_ID),
            CONF_AQ_STATION_ID: self._val(CONF_AQ_STATION_ID),
            CONF_POLLEN_STATION_ID: self._val(CONF_POLLEN_STATION_ID),
            CONF_SNOW_STATION_ID: self._val(CONF_SNOW_STATION_ID),
            CONF_MARINE_BUOY_ID: self._val(CONF_MARINE_BUOY_ID),
            CONF_BATHING_STATION_ID: self._val(CONF_BATHING_STATION_ID),
        }
        schema, errors = await _async_build_stations_schema(
            self.hass, lat, lon, self._options, current_stations=current_stations
        )
        return self.async_show_form(
            step_id="stations",
            data_schema=schema,
            errors=errors,
        )
