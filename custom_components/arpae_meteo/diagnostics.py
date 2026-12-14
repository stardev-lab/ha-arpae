"""Diagnostics support for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_LATITUDE,
    CONF_LOCATION_NAME,
    CONF_LONGITUDE,
    DOMAIN,
)
from .coordinator import ArpaeDataUpdateCoordinator

TO_REDACT = {CONF_LATITUDE, CONF_LONGITUDE, CONF_LOCATION_NAME, "title"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry (redacting home location and stripping binaries)."""
    coordinator: ArpaeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    data_dict = asdict(coordinator.data)
    if data_dict.get("radar"):
        data_dict["radar"]["image_bytes"] = (
            f"<{len(coordinator.data.radar.image_bytes)} bytes>"
            if coordinator.data.radar and coordinator.data.radar.image_bytes
            else None
        )
    if data_dict.get("uv_heatwave"):
        data_dict["uv_heatwave"]["uv_image_bytes"] = (
            f"<{len(coordinator.data.uv_heatwave.uv_image_bytes)} bytes>"
            if coordinator.data.uv_heatwave
            and coordinator.data.uv_heatwave.uv_image_bytes
            else None
        )
    entry_info = async_redact_data(
        {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        TO_REDACT,
    )
    return {
        "entry": entry_info,
        "data": data_dict,
    }
