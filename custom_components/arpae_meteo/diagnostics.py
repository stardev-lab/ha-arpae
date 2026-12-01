"""Diagnostics support for ARPAe Emilia-Romagna Meteo."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import ArpaeDataUpdateCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry (stripping binary image payloads)."""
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
    return {
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "data": data_dict,
    }
