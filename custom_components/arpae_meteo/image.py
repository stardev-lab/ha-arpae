"""Image platform for ARPAe Emilia-Romagna Meteo (live radar and UV forecast map)."""

from __future__ import annotations

from datetime import UTC, datetime
import io
import logging
import math
from pathlib import Path

from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_ENABLE_RADAR,
    CONF_ENABLE_UV_HEATWAVE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    DOMAIN,
)
from .coordinator import ArpaeDataUpdateCoordinator
from .entity import ArpaeEntity

_LOGGER = logging.getLogger(__name__)
_BASEMAP_PATH = Path(__file__).parent / "assets" / "radar_basemap.png"
_UV_OVERLAY_PATH = Path(__file__).parent / "assets" / "uv_overlay.png"

# Exact Web Mercator bounds matching ARPAe `meteo_radar_stima_pioggia` & `radar_basemap.png`
_RADAR_LON_MIN = 8.5
_RADAR_LON_MAX = 13.2058
_RADAR_LAT_MIN = 43.4
_RADAR_LAT_MAX = 46.001

# Exact Web Mercator bounds matching ARPAe `radiazioni_uv_previsioni` & `uv_overlay.png`
_UV_LON_MIN = 9.197911727336374
_UV_LON_MAX = 12.75564059224943
_UV_LAT_MIN = 43.731891711063575
_UV_LAT_MAX = 45.13913153551511


def _merc_y(lat_deg: float) -> float:
    return math.log(math.tan(math.pi / 4.0 + math.radians(lat_deg) / 2.0))


_RADAR_MERC_Y_MIN = _merc_y(_RADAR_LAT_MIN)
_RADAR_MERC_Y_MAX = _merc_y(_RADAR_LAT_MAX)
_RADAR_MERC_Y_SPAN = _RADAR_MERC_Y_MAX - _RADAR_MERC_Y_MIN

_UV_MERC_Y_MIN = _merc_y(_UV_LAT_MIN)
_UV_MERC_Y_MAX = _merc_y(_UV_LAT_MAX)
_UV_MERC_Y_SPAN = _UV_MERC_Y_MAX - _UV_MERC_Y_MIN


def _draw_home_pin(
    img: object,
    home_lat: float | None,
    home_lon: float | None,
    lon_min: float,
    lon_max: float,
    lat_min: float,
    lat_max: float,
    merc_y_max: float,
    merc_y_span: float,
    outer_r: int = 5,
    inner_r: int = 3,
) -> None:
    """Draw a high-contrast red/white pin at the configured HA coordinates."""
    if home_lat is None or home_lon is None:
        return
    if not (lon_min <= home_lon <= lon_max and lat_min <= home_lat <= lat_max):
        return
    from PIL import ImageDraw

    w, h = img.size  # type: ignore[attr-defined]
    px = int(round((home_lon - lon_min) / (lon_max - lon_min) * (w - 1)))
    py = int(round((merc_y_max - _merc_y(home_lat)) / merc_y_span * (h - 1)))
    draw = ImageDraw.Draw(img)  # type: ignore[arg-type]
    draw.ellipse(
        (px - outer_r, py - outer_r, px + outer_r, py + outer_r),
        fill=(255, 255, 255, 240),
    )
    draw.ellipse(
        (px - inner_r, py - inner_r, px + inner_r, py + inner_r),
        fill=(239, 68, 68, 255),
    )


def _composite_radar_image(
    overlay_bytes: bytes,
    home_lat: float | None = None,
    home_lon: float | None = None,
) -> bytes:
    """Composite transparent ARPAe radar PNG onto the Emilia-Romagna basemap."""
    if not _BASEMAP_PATH.exists():
        return overlay_bytes
    try:
        from PIL import Image
    except ImportError:
        return overlay_bytes

    try:
        base = Image.open(_BASEMAP_PATH).convert("RGBA")
        overlay = Image.open(io.BytesIO(overlay_bytes)).convert("RGBA")
        if overlay.size != base.size:
            overlay = overlay.resize(base.size, Image.Resampling.NEAREST)
        composed = Image.alpha_composite(base, overlay)
        _draw_home_pin(
            composed,
            home_lat,
            home_lon,
            _RADAR_LON_MIN,
            _RADAR_LON_MAX,
            _RADAR_LAT_MIN,
            _RADAR_LAT_MAX,
            _RADAR_MERC_Y_MAX,
            _RADAR_MERC_Y_SPAN,
            outer_r=5,
            inner_r=3,
        )
        out = io.BytesIO()
        composed.save(out, format="PNG", optimize=True)
        return out.getvalue()
    except Exception as err:
        _LOGGER.debug("Radar basemap compositing failed, returning raw overlay: %s", err)
        return overlay_bytes


def _composite_uv_image(
    uv_bytes: bytes,
    home_lat: float | None = None,
    home_lon: float | None = None,
) -> bytes:
    """Composite Emilia-Romagna province borders, city labels, and HA pin onto the UV map."""
    if not _UV_OVERLAY_PATH.exists():
        return uv_bytes
    try:
        from PIL import Image
    except ImportError:
        return uv_bytes

    try:
        overlay = Image.open(_UV_OVERLAY_PATH).convert("RGBA")
        uv_img = Image.open(io.BytesIO(uv_bytes)).convert("RGBA")
        if uv_img.size != overlay.size:
            uv_img = uv_img.resize(overlay.size, Image.Resampling.BILINEAR)
        composed = Image.alpha_composite(uv_img, overlay)
        _draw_home_pin(
            composed,
            home_lat,
            home_lon,
            _UV_LON_MIN,
            _UV_LON_MAX,
            _UV_LAT_MIN,
            _UV_LAT_MAX,
            _UV_MERC_Y_MAX,
            _UV_MERC_Y_SPAN,
            outer_r=8,
            inner_r=5,
        )
        out = io.BytesIO()
        composed.save(out, format="PNG", optimize=True)
        return out.getvalue()
    except Exception as err:
        _LOGGER.debug("UV overlay compositing failed, returning raw UV map: %s", err)
        return uv_bytes


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ARPAe image entities."""
    coordinator: ArpaeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ImageEntity] = []
    if coordinator._cfg(CONF_ENABLE_RADAR, True):
        entities.append(ArpaeRadarImageEntity(hass, coordinator))
    if coordinator._cfg(CONF_ENABLE_UV_HEATWAVE, True):
        entities.append(ArpaeUvMapImageEntity(hass, coordinator))
    async_add_entities(entities)


class ArpaeRadarImageEntity(ArpaeEntity, ImageEntity):
    """Live ARPAe Emilia-Romagna precipitation radar PNG composited on basemap."""

    _attr_translation_key = "weather_radar"
    _attr_content_type = "image/png"

    def __init__(
        self, hass: HomeAssistant, coordinator: ArpaeDataUpdateCoordinator
    ) -> None:
        ArpaeEntity.__init__(
            self,
            coordinator,
            "weather_radar",
            device_category="meteo",
            module_key="radar",
        )
        ImageEntity.__init__(self, hass)
        self._last_valid_at: str | None = None
        self._cached_png: bytes | None = None

    @property
    def image_last_updated(self) -> datetime | None:
        radar = self.coordinator.data.radar
        if radar and radar.valid_at:
            try:
                return datetime.fromisoformat(radar.valid_at.replace("Z", "+00:00"))
            except ValueError:
                return datetime.now(UTC)
        return None

    async def async_image(self) -> bytes | None:
        radar = self.coordinator.data.radar
        if not radar or not radar.image_bytes:
            return None
        if self._cached_png is not None and self._last_valid_at == radar.valid_at:
            return self._cached_png

        lat = self.coordinator._cfg(CONF_LATITUDE)
        lon = self.coordinator._cfg(CONF_LONGITUDE)
        if hasattr(self.hass, "async_add_executor_job"):
            composed = await self.hass.async_add_executor_job(
                _composite_radar_image, radar.image_bytes, lat, lon
            )
        else:
            composed = _composite_radar_image(radar.image_bytes, lat, lon)

        self._cached_png = composed
        self._last_valid_at = radar.valid_at
        return composed


class ArpaeUvMapImageEntity(ArpaeEntity, ImageEntity):
    """Daily ARPAe UV radiation forecast PNG map with province borders and HA pin."""

    _attr_translation_key = "uv_forecast_map"
    _attr_content_type = "image/png"

    def __init__(
        self, hass: HomeAssistant, coordinator: ArpaeDataUpdateCoordinator
    ) -> None:
        ArpaeEntity.__init__(
            self, coordinator, "uv_forecast_map", device_category="uv_heatwave"
        )
        ImageEntity.__init__(self, hass)
        self._last_uv_date: str | None = None
        self._cached_png: bytes | None = None

    @property
    def image_last_updated(self) -> datetime | None:
        uv = self.coordinator.data.uv_heatwave
        if uv and uv.uv_date:
            try:
                return datetime.strptime(uv.uv_date, "%Y%m%d").replace(tzinfo=UTC)
            except ValueError:
                return datetime.now(UTC)
        return None

    async def async_image(self) -> bytes | None:
        uv = self.coordinator.data.uv_heatwave
        if not uv or not uv.uv_image_bytes:
            return None
        if self._cached_png is not None and self._last_uv_date == uv.uv_date:
            return self._cached_png

        lat = self.coordinator._cfg(CONF_LATITUDE)
        lon = self.coordinator._cfg(CONF_LONGITUDE)
        if hasattr(self.hass, "async_add_executor_job"):
            composed = await self.hass.async_add_executor_job(
                _composite_uv_image, uv.uv_image_bytes, lat, lon
            )
        else:
            composed = _composite_uv_image(uv.uv_image_bytes, lat, lon)

        self._cached_png = composed
        self._last_uv_date = uv.uv_date
        return composed
