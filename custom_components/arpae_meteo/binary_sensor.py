"""Binary sensor platform for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_ENABLE_AIR_QUALITY,
    CONF_ENABLE_ALERTS,
    CONF_ENABLE_COASTAL,
    CONF_ENABLE_HYDRO,
    DOMAIN,
    EU_O3_INFO_LIMIT,
    EU_PM10_DAILY_LIMIT,
)
from .coordinator import ArpaeDataUpdateCoordinator
from .entity import MODULE_FLAG_TO_CATEGORY, ArpaeEntity
from .models import ArpaeCoordinatorData


@dataclass(frozen=True, kw_only=True)
class ArpaeBinarySensorDescription(BinarySensorEntityDescription):
    """Describes an ARPAe binary sensor entity."""

    is_on_fn: Callable[[ArpaeCoordinatorData], bool | None]
    module_flag: str


BINARY_SENSORS: tuple[ArpaeBinarySensorDescription, ...] = (
    ArpaeBinarySensorDescription(
        key="weather_alert_active",
        translation_key="weather_alert_active",
        device_class=BinarySensorDeviceClass.SAFETY,
        module_flag=CONF_ENABLE_ALERTS,
        is_on_fn=lambda d: (
            d.alerts.overall_level != "green"
            if d.alerts and d.alerts.overall_level is not None
            else None
        ),
    ),
    ArpaeBinarySensorDescription(
        key="river_alert_active",
        translation_key="river_alert_active",
        device_class=BinarySensorDeviceClass.SAFETY,
        module_flag=CONF_ENABLE_HYDRO,
        is_on_fn=lambda d: (
            d.hydro.alert_level != "green"
            if d.hydro and d.hydro.alert_level is not None
            else None
        ),
    ),
    ArpaeBinarySensorDescription(
        key="pm10_exceedance",
        translation_key="pm10_exceedance",
        device_class=BinarySensorDeviceClass.PROBLEM,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        is_on_fn=lambda d: (
            d.air_quality.pm10 > EU_PM10_DAILY_LIMIT
            if d.air_quality and d.air_quality.pm10 is not None
            else None
        ),
    ),
    ArpaeBinarySensorDescription(
        key="o3_exceedance",
        translation_key="o3_exceedance",
        device_class=BinarySensorDeviceClass.PROBLEM,
        module_flag=CONF_ENABLE_AIR_QUALITY,
        is_on_fn=lambda d: (
            d.air_quality.o3_max_1h > EU_O3_INFO_LIMIT
            if d.air_quality and d.air_quality.o3_max_1h is not None
            else None
        ),
    ),
    ArpaeBinarySensorDescription(
        key="traffic_emergency_active",
        translation_key="traffic_emergency_active",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:car-off",
        module_flag=CONF_ENABLE_AIR_QUALITY,
        is_on_fn=lambda d: (
            d.air_quality.traffic_status in {"giallo", "rosso"}
            if d.air_quality and d.air_quality.traffic_status
            else None
        ),
    ),
    ArpaeBinarySensorDescription(
        key="bathing_ban_active",
        translation_key="bathing_ban_active",
        device_class=BinarySensorDeviceClass.SAFETY,
        icon="mdi:swim-off",
        module_flag=CONF_ENABLE_COASTAL,
        is_on_fn=lambda d: (
            d.coastal.bathing_ban if d.coastal else None
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ARPAe binary sensors."""
    coordinator: ArpaeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        ArpaeBinarySensorEntity(coordinator, desc)
        for desc in BINARY_SENSORS
        if coordinator._cfg(desc.module_flag, False)
    ]
    async_add_entities(entities)


class ArpaeBinarySensorEntity(ArpaeEntity, BinarySensorEntity):
    """Representation of an ARPAe binary sensor."""

    entity_description: ArpaeBinarySensorDescription

    def __init__(
        self,
        coordinator: ArpaeDataUpdateCoordinator,
        description: ArpaeBinarySensorDescription,
    ) -> None:
        category = MODULE_FLAG_TO_CATEGORY.get(description.module_flag, "meteo")
        super().__init__(coordinator, description.key, device_category=category)
        self.entity_description = description
        if category == "hydro":
            station_name = (
                coordinator.data.hydro.station_name
                if coordinator.data and coordinator.data.hydro and coordinator.data.hydro.station_name
                else "ARPAe"
            )
            self._attr_translation_placeholders = {"station": station_name}

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.is_on_fn(self.coordinator.data)
