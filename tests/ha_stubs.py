"""Minimal Home Assistant stubs for offline unit testing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntFlag, StrEnum
import sys
import types
from typing import Any, Generic, TypeVar

T = TypeVar("T")


def install_ha_stubs() -> None:
    """Register minimal `homeassistant.*` stub modules if HA is not installed."""
    if "homeassistant" in sys.modules:
        return

    def _mod(name: str) -> types.ModuleType:
        m = types.ModuleType(name)
        sys.modules[name] = m
        return m

    ha = _mod("homeassistant")
    core = _mod("homeassistant.core")
    const = _mod("homeassistant.const")
    cfg_entries = _mod("homeassistant.config_entries")
    helpers = _mod("homeassistant.helpers")
    aiohttp_mod = _mod("homeassistant.helpers.aiohttp_client")
    dev_reg = _mod("homeassistant.helpers.device_registry")
    ent_plat = _mod("homeassistant.helpers.entity_platform")
    coord_mod = _mod("homeassistant.helpers.update_coordinator")
    components = _mod("homeassistant.components")
    diag_mod = _mod("homeassistant.components.diagnostics")
    weather_mod = _mod("homeassistant.components.weather")
    sensor_mod = _mod("homeassistant.components.sensor")
    bin_mod = _mod("homeassistant.components.binary_sensor")
    img_mod = _mod("homeassistant.components.image")

    class HomeAssistant:
        def __init__(self) -> None:
            self.data: dict[str, Any] = {}
            self.config = types.SimpleNamespace(
                latitude=44.4949, longitude=11.3426, language="it", location_name="Bologna"
            )

    core.HomeAssistant = HomeAssistant
    core.Event = Any
    core.callback = lambda fn: fn

    class Platform(StrEnum):
        WEATHER = "weather"
        SENSOR = "sensor"
        BINARY_SENSOR = "binary_sensor"
        IMAGE = "image"

    const.Platform = Platform
    const.EVENT_HOMEASSISTANT_STARTED = "homeassistant_started"
    const.CONCENTRATION_MICROGRAMS_PER_CUBIC_METER = "µg/m³"
    const.CONCENTRATION_MILLIGRAMS_PER_CUBIC_METER = "mg/m³"
    const.DEGREE = "°"
    const.PERCENTAGE = "%"
    const.UnitOfIrradiance = types.SimpleNamespace(WATTS_PER_SQUARE_METER="W/m²")
    const.UnitOfLength = types.SimpleNamespace(METERS="m", CENTIMETERS="cm")
    const.UnitOfPrecipitationDepth = types.SimpleNamespace(MILLIMETERS="mm")
    const.UnitOfPressure = types.SimpleNamespace(HPA="hPa")
    const.UnitOfSpeed = types.SimpleNamespace(KILOMETERS_PER_HOUR="km/h")
    const.UnitOfTemperature = types.SimpleNamespace(CELSIUS="°C")
    const.UnitOfTime = types.SimpleNamespace(SECONDS="s")

    class ConfigEntry:
        def __init__(
            self,
            entry_id: str = "test_entry",
            title: str = "Bologna",
            data: dict[str, Any] | None = None,
            options: dict[str, Any] | None = None,
        ) -> None:
            self.entry_id = entry_id
            self.title = title
            self.data = data or {}
            self.options = options or {}

    cfg_entries.ConfigEntry = ConfigEntry
    aiohttp_mod.async_get_clientsession = lambda hass: None

    class DeviceEntryType(StrEnum):
        SERVICE = "service"

    class DeviceInfo(dict):
        pass

    dev_reg.DeviceEntryType = DeviceEntryType
    dev_reg.DeviceInfo = DeviceInfo
    ent_plat.AddEntitiesCallback = Any

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator(Generic[T]):
        def __init__(self, hass: Any, logger: Any, *, name: str, update_interval: Any = None) -> None:
            self.hass = hass
            self.logger = logger
            self.name = name
            self.update_interval = update_interval
            self.data: Any = None

        async def async_refresh(self) -> None:
            self.data = await self._async_update_data()

    class CoordinatorEntity(Generic[T]):
        def __init__(self, coordinator: T) -> None:
            self.coordinator = coordinator
            self.hass = getattr(coordinator, "hass", None)

        @property
        def available(self) -> bool:
            return True

    def async_redact_data(data: Any, to_redact: set[str]) -> Any:
        if isinstance(data, dict):
            return {
                k: "**REDACTED**" if k in to_redact else async_redact_data(v, to_redact)
                for k, v in data.items()
            }
        return data

    diag_mod.async_redact_data = async_redact_data

    coord_mod.DataUpdateCoordinator = DataUpdateCoordinator
    coord_mod.CoordinatorEntity = CoordinatorEntity
    coord_mod.UpdateFailed = UpdateFailed

    class WeatherEntityFeature(IntFlag):
        FORECAST_DAILY = 1
        FORECAST_HOURLY = 2
        FORECAST_TWICE_DAILY = 4

    class WeatherEntity:
        pass

    weather_mod.Forecast = dict
    weather_mod.WeatherEntity = WeatherEntity
    weather_mod.WeatherEntityFeature = WeatherEntityFeature

    class SensorDeviceClass(StrEnum):
        TEMPERATURE = "temperature"
        HUMIDITY = "humidity"
        ATMOSPHERIC_PRESSURE = "atmospheric_pressure"
        WIND_SPEED = "wind_speed"
        PRECIPITATION = "precipitation"
        IRRADIANCE = "irradiance"
        PM10 = "pm10"
        PM25 = "pm25"
        NITROGEN_DIOXIDE = "nitrogen_dioxide"
        OZONE = "ozone"
        SULPHUR_DIOXIDE = "sulphur_dioxide"
        DISTANCE = "distance"
        DURATION = "duration"

    class SensorStateClass(StrEnum):
        MEASUREMENT = "measurement"

    @dataclass(frozen=True, kw_only=True)
    class SensorEntityDescription:
        key: str
        translation_key: str | None = None
        device_class: Any = None
        state_class: Any = None
        native_unit_of_measurement: str | None = None
        icon: str | None = None

    class SensorEntity:
        pass

    sensor_mod.SensorDeviceClass = SensorDeviceClass
    sensor_mod.SensorStateClass = SensorStateClass
    sensor_mod.SensorEntityDescription = SensorEntityDescription
    sensor_mod.SensorEntity = SensorEntity

    class BinarySensorDeviceClass(StrEnum):
        SAFETY = "safety"
        PROBLEM = "problem"

    @dataclass(frozen=True, kw_only=True)
    class BinarySensorEntityDescription:
        key: str
        translation_key: str | None = None
        device_class: Any = None
        icon: str | None = None

    class BinarySensorEntity:
        pass

    bin_mod.BinarySensorDeviceClass = BinarySensorDeviceClass
    bin_mod.BinarySensorEntityDescription = BinarySensorEntityDescription
    bin_mod.BinarySensorEntity = BinarySensorEntity

    class ImageEntity:
        def __init__(self, hass: Any) -> None:
            self.hass = hass

    img_mod.ImageEntity = ImageEntity
    _ = (ha, helpers, components)
