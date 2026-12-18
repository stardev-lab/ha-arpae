"""Base entity for ARPAe Emilia-Romagna Meteo with per-category Home Assistant devices."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ALERT_ZONES,
    ATTRIBUTION,
    CONF_ALERT_ZONE,
    CONF_ENABLE_AIR_QUALITY,
    CONF_ENABLE_ALERTS,
    CONF_ENABLE_COASTAL,
    CONF_ENABLE_HYDRO,
    CONF_ENABLE_POLLEN,
    CONF_ENABLE_SNOW,
    CONF_ENABLE_UV_HEATWAVE,
    CONF_LOCATION_NAME,
    CONF_PROVINCE,
    DOMAIN,
    INTEGRATION_NAME,
    PROVINCES,
)
from .coordinator import ArpaeDataUpdateCoordinator

DEVICE_CATEGORY_META: dict[str, tuple[str, str]] = {
    "meteo": ("Meteo", "Servizio Idro-Meteo-Clima"),
    "alerts": ("Allerte ER", "Allerta Meteo Protezione Civile ER"),
    "air_quality": ("Qualità dell'Aria", "Rete Qualità dell'Aria & Liberiamo l'Aria"),
    "hydro": ("Idrometria", "Rete Idrometrica Regionale"),
    "pollen": ("Pollini", "Rete Monitoraggio Aerobiologico"),
    "uv_heatwave": ("UV e Calore", "Radiazioni UV e Onde di Calore"),
    "snow": ("Neve", "Rete Nivometrica Appennino"),
    "coastal": ("Mare e Balneazione", "Monitoraggio Marino e Balneazione"),
}

DEVICE_CATEGORY_URLS: dict[str, str] = {
    "meteo": "https://www.arpae.it/it/temi-ambientali/meteo/dati-e-osservazioni",
    "alerts": "https://allertameteo.regione.emilia-romagna.it/allerte-e-bollettini",
    "air_quality": "https://www.arpae.it/it/temi-ambientali/aria/dati-qualita-aria",
    "hydro": "https://allertameteo.regione.emilia-romagna.it/livello-idrometrico",
    "pollen": "https://www.arpae.it/it/temi-ambientali/pollini/dati-pollini",
    "uv_heatwave": "https://www.arpae.it/it/temi-ambientali/meteo",
    "snow": "https://www.arpae.it/it/temi-ambientali/meteo/dati-e-osservazioni",
    "coastal": "https://www.arpae.it/it/temi-ambientali/balneazione",
}

MODULE_FLAG_TO_CATEGORY: dict[str | None, str] = {
    None: "meteo",
    CONF_ENABLE_ALERTS: "alerts",
    CONF_ENABLE_AIR_QUALITY: "air_quality",
    CONF_ENABLE_HYDRO: "hydro",
    CONF_ENABLE_POLLEN: "pollen",
    CONF_ENABLE_UV_HEATWAVE: "uv_heatwave",
    CONF_ENABLE_SNOW: "snow",
    CONF_ENABLE_COASTAL: "coastal",
}


def _resolve_device_subtitle(
    coordinator: ArpaeDataUpdateCoordinator, device_category: str, fallback: str
) -> str:
    """Build a concise subtitle showing the reference station or zone for each service."""
    data = coordinator.data
    if device_category == "meteo":
        if data and data.observation and data.observation.station_name:
            return f"Stazione: {data.observation.station_name}"
    elif device_category == "alerts":
        zone = coordinator._cfg(CONF_ALERT_ZONE, "")
        if zone in ALERT_ZONES:
            return f"Sottozona {ALERT_ZONES[zone]}"
        if data and data.alerts and data.alerts.zone_id:
            return f"Sottozona {data.alerts.zone_id}"
    elif device_category == "air_quality":
        if data and data.air_quality and data.air_quality.station_name:
            return f"Centralina: {data.air_quality.station_name}"
    elif device_category == "hydro":
        if data and data.hydro and data.hydro.station_name:
            return f"Stazione: {data.hydro.station_name}"
    elif device_category == "pollen":
        if data and data.pollen and data.pollen.station_name:
            return f"Stazione: {data.pollen.station_name}"
    elif device_category == "uv_heatwave":
        prov = coordinator._cfg(CONF_PROVINCE, "")
        if prov in PROVINCES:
            return f"Provincia: {PROVINCES[prov]} ({prov})"
    elif device_category == "snow":
        if data and data.snow and data.snow.station_name:
            alt = f" ({int(round(data.snow.altitude_m))} m)" if data.snow.altitude_m else ""
            return f"Stazione: {data.snow.station_name}{alt}"
    elif device_category == "coastal" and data and data.coastal:
        parts: list[str] = []
        if data.coastal.buoy_name:
            parts.append(f"Boa: {data.coastal.buoy_name}")
        if data.coastal.bathing_station:
            parts.append(f"Balneazione: {data.coastal.bathing_station}")
        if parts:
            return " · ".join(parts)
    return fallback


CATEGORY_TO_MODULE: dict[str, str] = {
    "meteo": "observation",
    "alerts": "alerts",
    "air_quality": "air_quality",
    "hydro": "hydro",
    "pollen": "pollen",
    "uv_heatwave": "uv_heatwave",
    "snow": "snow",
    "coastal": "coastal",
}


class ArpaeEntity(CoordinatorEntity[ArpaeDataUpdateCoordinator]):
    """Shared base entity for all ARPAe platforms."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: ArpaeDataUpdateCoordinator,
        unique_suffix: str,
        device_category: str = "meteo",
        module_key: str | None = None,
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.entry
        location = entry.data.get(CONF_LOCATION_NAME) or entry.title or INTEGRATION_NAME
        self._attr_unique_id = f"{entry.entry_id}_{unique_suffix}"
        self._module_key = module_key or CATEGORY_TO_MODULE.get(device_category)

        label, default_model = DEVICE_CATEGORY_META.get(
            device_category, DEVICE_CATEGORY_META["meteo"]
        )
        model = _resolve_device_subtitle(coordinator, device_category, default_model)

        if device_category == "meteo":
            identifiers = {(DOMAIN, entry.entry_id)}
            via_device = None
        else:
            identifiers = {(DOMAIN, f"{entry.entry_id}_{device_category}")}
            via_device = (DOMAIN, entry.entry_id)

        info_kwargs = {
            "identifiers": identifiers,
            "name": f"ARPAe {location} — {label}",
            "manufacturer": "ARPAe Emilia-Romagna",
            "model": model,
            "entry_type": DeviceEntryType.SERVICE,
            "configuration_url": DEVICE_CATEGORY_URLS.get(
                device_category, "https://www.arpae.it/it"
            ),
        }
        if via_device is not None:
            info_kwargs["via_device"] = via_device

        self._attr_device_info = DeviceInfo(**info_kwargs)

    @property
    def available(self) -> bool:
        """Return True if coordinator and this entity's module are available."""
        return super().available and self.coordinator.is_module_available(
            self._module_key
        )
