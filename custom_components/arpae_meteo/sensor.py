"""Sensor platform for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
    CONCENTRATION_MILLIGRAMS_PER_CUBIC_METER,
    DEGREE,
    PERCENTAGE,
    UnitOfIrradiance,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_ENABLE_AIR_QUALITY,
    CONF_ENABLE_ALERTS,
    CONF_ENABLE_COASTAL,
    CONF_ENABLE_HYDRO,
    CONF_ENABLE_POLLEN,
    CONF_ENABLE_SNOW,
    CONF_ENABLE_UV_HEATWAVE,
    DOMAIN,
)
from .coordinator import ArpaeDataUpdateCoordinator
from .entity import MODULE_FLAG_TO_CATEGORY, ArpaeEntity
from .models import ArpaeCoordinatorData


@dataclass(frozen=True, kw_only=True)
class ArpaeSensorDescription(SensorEntityDescription):
    """Describes an ARPAe sensor entity."""

    value_fn: Callable[[ArpaeCoordinatorData], Any]
    attrs_fn: Callable[[ArpaeCoordinatorData], dict[str, Any]] | None = None
    module_flag: str | None = None


def _pollen_taxon_val(data: ArpaeCoordinatorData, keyword: str) -> float | None:
    if not data.pollen:
        return None
    kw = keyword.upper()
    for taxon, info in data.pollen.taxa.items():
        if kw in taxon.upper():
            return info.get("value")
    return None


def _pollen_taxon_attrs(data: ArpaeCoordinatorData, keyword: str) -> dict[str, Any]:
    if not data.pollen:
        return {}
    kw = keyword.upper()
    for taxon, info in data.pollen.taxa.items():
        if kw in taxon.upper():
            return {
                "taxon": taxon,
                "classe": info.get("classe"),
                "tendenza": info.get("tendenza"),
                "media": info.get("media"),
                "max": info.get("max"),
            }
    return {}


SENSORS: tuple[ArpaeSensorDescription, ...] = (
    # --- Real-time Weather Station ---
    ArpaeSensorDescription(
        key="temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: d.observation.temperature if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="apparent_temperature",
        translation_key="apparent_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: d.observation.apparent_temperature if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="dew_point",
        translation_key="dew_point",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda d: d.observation.dew_point if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="humidity",
        translation_key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda d: d.observation.humidity if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="pressure",
        translation_key="pressure",
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPressure.HPA,
        value_fn=lambda d: d.observation.pressure if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="wind_speed",
        translation_key="wind_speed",
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        value_fn=lambda d: d.observation.wind_speed_kmh if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="wind_bearing",
        translation_key="wind_bearing",
        icon="mdi:compass-outline",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=DEGREE,
        value_fn=lambda d: d.observation.wind_bearing if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="precipitation_1h",
        translation_key="precipitation_1h",
        device_class=SensorDeviceClass.PRECIPITATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        value_fn=lambda d: d.observation.precipitation_1h if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="solar_radiation",
        translation_key="solar_radiation",
        device_class=SensorDeviceClass.IRRADIANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfIrradiance.WATTS_PER_SQUARE_METER,
        value_fn=lambda d: d.observation.solar_radiation if d.observation else None,
    ),
    ArpaeSensorDescription(
        key="snow_depth",
        translation_key="snow_depth",
        icon="mdi:snowflake",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        module_flag=CONF_ENABLE_SNOW,
        value_fn=lambda d: d.snow.snow_depth_cm if d.snow else None,
        attrs_fn=lambda d: (
            {
                "station": d.snow.station_name,
                "station_id": d.snow.station_id,
                "altitude_m": d.snow.altitude_m,
                "timestamp": d.snow.timestamp.isoformat() if d.snow.timestamp else None,
            }
            if d.snow
            else {}
        ),
    ),
    ArpaeSensorDescription(
        key="weather_bulletin",
        translation_key="weather_bulletin",
        icon="mdi:text-box-outline",
        value_fn=lambda d: (
            (d.bulletin.summary_sky[:250] if d.bulletin and d.bulletin.summary_sky else None)
        ),
        attrs_fn=lambda d: (
            {
                "date": d.bulletin.bulletin_date,
                "emission": d.bulletin.emission,
                "cielo": d.bulletin.summary_sky,
                "temperatura": d.bulletin.summary_temp,
                "vento": d.bulletin.summary_wind,
                "mare": d.bulletin.summary_sea,
                "tendenza": d.bulletin.trend_text,
            }
            if d.bulletin
            else {}
        ),
    ),
    # --- Alerts (Allerta Meteo ER) ---
    ArpaeSensorDescription(
        key="alert_level",
        translation_key="alert_level",
        icon="mdi:alert-outline",
        module_flag=CONF_ENABLE_ALERTS,
        value_fn=lambda d: d.alerts.overall_level if d.alerts else None,
        attrs_fn=lambda d: (
            {
                "zone_id": d.alerts.zone_id,
                "emission": d.alerts.emission,
                "title": d.alerts.title,
                "pdf_url": d.alerts.pdf_url,
                **d.alerts.hazards,
            }
            if d.alerts
            else {}
        ),
    ),
    # --- Air Quality & Traffic Restrictions ---
    ArpaeSensorDescription(
        key="pm10",
        translation_key="pm10",
        device_class=SensorDeviceClass.PM10,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.pm10 if d.air_quality else None,
        attrs_fn=lambda d: (
            {
                "station": d.air_quality.station_name,
                "date": d.air_quality.date,
                "exceedances_year": d.air_quality.pm10_exceedances_year,
            }
            if d.air_quality
            else {}
        ),
    ),
    ArpaeSensorDescription(
        key="pm25",
        translation_key="pm25",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.pm25 if d.air_quality else None,
    ),
    ArpaeSensorDescription(
        key="no2",
        translation_key="no2",
        device_class=SensorDeviceClass.NITROGEN_DIOXIDE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.no2 if d.air_quality else None,
    ),
    ArpaeSensorDescription(
        key="o3",
        translation_key="o3",
        device_class=SensorDeviceClass.OZONE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.o3_max_1h if d.air_quality else None,
        attrs_fn=lambda d: (
            {
                "o3_max_8h": d.air_quality.o3_max_8h,
                "exceedances_year": d.air_quality.o3_exceedances_year,
            }
            if d.air_quality
            else {}
        ),
    ),
    ArpaeSensorDescription(
        key="so2",
        translation_key="so2",
        device_class=SensorDeviceClass.SULPHUR_DIOXIDE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.so2 if d.air_quality else None,
    ),
    ArpaeSensorDescription(
        key="co",
        translation_key="co",
        icon="mdi:molecule-co",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=CONCENTRATION_MILLIGRAMS_PER_CUBIC_METER,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.co if d.air_quality else None,
    ),
    ArpaeSensorDescription(
        key="benzene",
        translation_key="benzene",
        icon="mdi:chemical-weapon",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.benzene if d.air_quality else None,
    ),
    ArpaeSensorDescription(
        key="traffic_restrictions",
        translation_key="traffic_restrictions",
        icon="mdi:traffic-light",
        module_flag=CONF_ENABLE_AIR_QUALITY,
        value_fn=lambda d: d.air_quality.traffic_status if d.air_quality else None,
        attrs_fn=lambda d: (
            {
                "province": d.air_quality.province,
                "next_update": d.air_quality.traffic_next_update,
                "dust_episodes_year": d.air_quality.dust_episodes_year,
            }
            if d.air_quality
            else {}
        ),
    ),
    # --- Hydrology / Rivers ---
    ArpaeSensorDescription(
        key="river_level",
        translation_key="river_level",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.METERS,
        icon="mdi:waves",
        module_flag=CONF_ENABLE_HYDRO,
        value_fn=lambda d: d.hydro.level_m if d.hydro else None,
        attrs_fn=lambda d: (
            {
                "station": d.hydro.station_name,
                "station_id": d.hydro.station_id,
                "trend": d.hydro.trend,
                "previous_level_m": d.hydro.previous_level_m,
                "threshold_1_yellow_m": d.hydro.threshold_1,
                "threshold_2_orange_m": d.hydro.threshold_2,
                "threshold_3_red_m": d.hydro.threshold_3,
                "alert_level": d.hydro.alert_level,
                "timestamp": d.hydro.timestamp.isoformat() if d.hydro.timestamp else None,
            }
            if d.hydro
            else {}
        ),
    ),
    ArpaeSensorDescription(
        key="river_alert_level",
        translation_key="river_alert_level",
        icon="mdi:home-flood",
        module_flag=CONF_ENABLE_HYDRO,
        value_fn=lambda d: d.hydro.alert_level if d.hydro else None,
    ),
    # --- Pollen & Spores ---
    ArpaeSensorDescription(
        key="pollen_level",
        translation_key="pollen_level",
        icon="mdi:flower-pollen",
        module_flag=CONF_ENABLE_POLLEN,
        value_fn=lambda d: d.pollen.dominant_level if d.pollen else None,
        attrs_fn=lambda d: (
            {
                "station": d.pollen.station_name,
                "dominant_family": d.pollen.dominant_family,
                "bulletin_number": d.pollen.bulletin_number,
                "bulletin_date": d.pollen.bulletin_date,
                "summary": d.pollen.summary,
                "forecast": d.pollen.forecast,
                "taxa": {
                    k: v.get("classe")
                    for k, v in d.pollen.taxa.items()
                    if v.get("classe") and v.get("classe") != "assente"
                },
            }
            if d.pollen
            else {}
        ),
    ),
    ArpaeSensorDescription(
        key="pollen_graminacee",
        translation_key="pollen_graminacee",
        icon="mdi:grass",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="g/m³",
        module_flag=CONF_ENABLE_POLLEN,
        value_fn=lambda d: _pollen_taxon_val(d, "GRAMINACEE"),
        attrs_fn=lambda d: _pollen_taxon_attrs(d, "GRAMINACEE"),
    ),
    ArpaeSensorDescription(
        key="pollen_alternaria",
        translation_key="pollen_alternaria",
        icon="mdi:mushroom-outline",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="spore/m³",
        module_flag=CONF_ENABLE_POLLEN,
        value_fn=lambda d: _pollen_taxon_val(d, "ALTERNARIA"),
        attrs_fn=lambda d: _pollen_taxon_attrs(d, "ALTERNARIA"),
    ),
    ArpaeSensorDescription(
        key="pollen_ambrosia",
        translation_key="pollen_ambrosia",
        icon="mdi:flower-pollen-outline",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="g/m³",
        module_flag=CONF_ENABLE_POLLEN,
        value_fn=lambda d: _pollen_taxon_val(d, "AMBROSIA"),
        attrs_fn=lambda d: _pollen_taxon_attrs(d, "AMBROSIA"),
    ),
    # --- UV & Heatwaves ---
    ArpaeSensorDescription(
        key="heatwave_level",
        translation_key="heatwave_level",
        icon="mdi:sun-thermometer-outline",
        module_flag=CONF_ENABLE_UV_HEATWAVE,
        value_fn=lambda d: d.uv_heatwave.heatwave_level if d.uv_heatwave else None,
        attrs_fn=lambda d: (
            {
                "heatwave_date": d.uv_heatwave.heatwave_date,
                "uv_date": d.uv_heatwave.uv_date,
            }
            if d.uv_heatwave
            else {}
        ),
    ),
    # --- Coastal & Marine ---
    ArpaeSensorDescription(
        key="wave_height",
        translation_key="wave_height",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.METERS,
        icon="mdi:wave",
        module_flag=CONF_ENABLE_COASTAL,
        value_fn=lambda d: d.coastal.wave_height_m if d.coastal else None,
        attrs_fn=lambda d: (
            {
                "buoy": d.coastal.buoy_name,
                "wave_direction_deg": d.coastal.wave_direction_deg,
                "timestamp": (
                    d.coastal.buoy_timestamp.isoformat()
                    if d.coastal.buoy_timestamp
                    else None
                ),
            }
            if d.coastal
            else {}
        ),
    ),
    ArpaeSensorDescription(
        key="wave_period",
        translation_key="wave_period",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        icon="mdi:sine-wave",
        module_flag=CONF_ENABLE_COASTAL,
        value_fn=lambda d: d.coastal.wave_period_s if d.coastal else None,
    ),
    ArpaeSensorDescription(
        key="sea_temperature",
        translation_key="sea_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        icon="mdi:thermometer-water",
        module_flag=CONF_ENABLE_COASTAL,
        value_fn=lambda d: d.coastal.sea_temp_c if d.coastal else None,
    ),
    ArpaeSensorDescription(
        key="tide_level",
        translation_key="tide_level",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.METERS,
        icon="mdi:waves-arrow-up",
        module_flag=CONF_ENABLE_COASTAL,
        value_fn=lambda d: d.coastal.tide_level_m if d.coastal else None,
        attrs_fn=lambda d: (
            {
                "tide_station": d.coastal.tide_station,
                "timestamp": d.coastal.tide_timestamp,
            }
            if d.coastal
            else {}
        ),
    ),
    ArpaeSensorDescription(
        key="bathing_water_quality",
        translation_key="bathing_water_quality",
        icon="mdi:swim",
        module_flag=CONF_ENABLE_COASTAL,
        value_fn=lambda d: d.coastal.bathing_quality_it if d.coastal else None,
        attrs_fn=lambda d: (
            {
                "station": d.coastal.bathing_station,
                "quality_en": d.coastal.bathing_quality_en,
                "bathing_ban": d.coastal.bathing_ban,
            }
            if d.coastal
            else {}
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ARPAe sensor entities based on enabled modules."""
    coordinator: ArpaeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ArpaeSensorEntity] = []
    for desc in SENSORS:
        if desc.module_flag is None or coordinator._cfg(desc.module_flag, False):
            entities.append(ArpaeSensorEntity(coordinator, desc))
    async_add_entities(entities)


class ArpaeSensorEntity(ArpaeEntity, SensorEntity):
    """Representation of an ARPAe sensor."""

    entity_description: ArpaeSensorDescription

    def __init__(
        self,
        coordinator: ArpaeDataUpdateCoordinator,
        description: ArpaeSensorDescription,
    ) -> None:
        category = MODULE_FLAG_TO_CATEGORY.get(description.module_flag, "meteo")
        module_key = "bulletin" if description.key == "weather_bulletin" else None
        super().__init__(
            coordinator,
            description.key,
            device_category=category,
            module_key=module_key,
        )
        self.entity_description = description
        if category == "hydro":
            station_name = (
                coordinator.data.hydro.station_name
                if coordinator.data and coordinator.data.hydro and coordinator.data.hydro.station_name
                else "ARPAe"
            )
            self._attr_translation_placeholders = {"station": station_name}
        elif category == "snow":
            station_name = (
                coordinator.data.snow.station_name
                if coordinator.data and coordinator.data.snow and coordinator.data.snow.station_name
                else "Appennino"
            )
            self._attr_translation_placeholders = {"station": station_name}

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn:
            return self.entity_description.attrs_fn(self.coordinator.data)
        return None
