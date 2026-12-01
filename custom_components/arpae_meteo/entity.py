"""Base entity for ARPAe Emilia-Romagna Meteo with per-category Home Assistant devices."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    CONF_ENABLE_AIR_QUALITY,
    CONF_ENABLE_ALERTS,
    CONF_ENABLE_COASTAL,
    CONF_ENABLE_HYDRO,
    CONF_ENABLE_POLLEN,
    CONF_ENABLE_UV_HEATWAVE,
    CONF_LOCATION_NAME,
    DOMAIN,
    INTEGRATION_NAME,
)
from .coordinator import ArpaeDataUpdateCoordinator

DEVICE_CATEGORY_META: dict[str, tuple[str, str]] = {
    "meteo": ("Meteo", "Servizio Idro-Meteo-Clima"),
    "alerts": ("Allerte ER", "Allerta Meteo Protezione Civile ER"),
    "air_quality": ("Qualità dell'Aria", "Rete Qualità dell'Aria & Liberiamo l'Aria"),
    "hydro": ("Idrometria", "Rete Idrometrica Regionale"),
    "pollen": ("Pollini", "Rete Monitoraggio Aerobiologico"),
    "uv_heatwave": ("UV e Calore", "Radiazioni UV e Onde di Calore"),
    "coastal": ("Mare e Balneazione", "Monitoraggio Marino e Balneazione"),
}

MODULE_FLAG_TO_CATEGORY: dict[str | None, str] = {
    None: "meteo",
    CONF_ENABLE_ALERTS: "alerts",
    CONF_ENABLE_AIR_QUALITY: "air_quality",
    CONF_ENABLE_HYDRO: "hydro",
    CONF_ENABLE_POLLEN: "pollen",
    CONF_ENABLE_UV_HEATWAVE: "uv_heatwave",
    CONF_ENABLE_COASTAL: "coastal",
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
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.entry
        location = entry.data.get(CONF_LOCATION_NAME) or entry.title or INTEGRATION_NAME
        self._attr_unique_id = f"{entry.entry_id}_{unique_suffix}"

        label, model = DEVICE_CATEGORY_META.get(
            device_category, DEVICE_CATEGORY_META["meteo"]
        )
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
            "configuration_url": "https://www.arpae.it/it",
        }
        if via_device is not None:
            info_kwargs["via_device"] = via_device

        self._attr_device_info = DeviceInfo(**info_kwargs)
