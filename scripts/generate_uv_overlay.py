"""Generate the transparent Emilia-Romagna UV map overlay PNG from ARPAe province_geojson.

Matches the exact Web Mercator bounds of `radiazioni_uv_previsioni` (2048x1134 -> 1024x567):
  lon: 9.197911727336374 .. 12.75564059224943
  lat: 43.731891711063575 .. 45.13913153551511
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import struct
import urllib.request
import zlib

LON_MIN = 9.197911727336374
LON_MAX = 12.75564059224943
LAT_MIN = 43.731891711063575
LAT_MAX = 45.13913153551511


def _merc_y(lat_deg: float) -> float:
    return math.log(math.tan(math.pi / 4.0 + math.radians(lat_deg) / 2.0))


MERC_Y_MIN = _merc_y(LAT_MIN)
MERC_Y_MAX = _merc_y(LAT_MAX)
MERC_Y_SPAN = MERC_Y_MAX - MERC_Y_MIN

WIDTH = 1024
HEIGHT = 567  # Exact half-resolution of 2048x1134 UV PNG

BORDER_COLOR = (30, 41, 59, 215)       # Crisp dark slate borders (readable on bright UV colors)
CITY_HALO = (255, 255, 255, 235)       # White halo around dots/labels
CITY_DOT = (15, 23, 42, 255)           # Dark navy dot
LABEL_COLOR = (15, 23, 42, 255)        # High-contrast dark label

CITIES: dict[str, tuple[float, float]] = {
    "PC": (45.0526, 9.6930),
    "PR": (44.8015, 10.3279),
    "RE": (44.6989, 10.6297),
    "MO": (44.6471, 10.9252),
    "BO": (44.4949, 11.3426),
    "FE": (44.8381, 11.6198),
    "RA": (44.4184, 12.2035),
    "FC": (44.2227, 12.0407),
    "RN": (44.0678, 12.5695),
}

# Crisp 5x7-scaled (2x of 3x5) bitmap font for 1024px wide UV map
FONT_3X5: dict[str, list[str]] = {
    "A": ["010", "101", "111", "101", "101"],
    "B": ["110", "101", "110", "101", "110"],
    "C": ["011", "100", "100", "100", "011"],
    "E": ["111", "100", "110", "100", "111"],
    "F": ["111", "100", "110", "100", "100"],
    "M": ["101", "111", "111", "101", "101"],
    "N": ["110", "101", "101", "101", "101"],
    "O": ["010", "101", "101", "101", "010"],
    "P": ["110", "101", "110", "100", "100"],
    "R": ["110", "101", "110", "101", "101"],
}


def project(lon: float, lat: float) -> tuple[float, float]:
    x = (lon - LON_MIN) / (LON_MAX - LON_MIN) * (WIDTH - 1)
    y = (MERC_Y_MAX - _merc_y(lat)) / MERC_Y_SPAN * (HEIGHT - 1)
    return x, y


def encode_png(width: int, height: int, rgba: bytearray) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(rgba[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def set_px(buf: bytearray, x: int, y: int, color: tuple[int, int, int, int]) -> None:
    if 0 <= x < WIDTH and 0 <= y < HEIGHT:
        idx = (y * WIDTH + x) * 4
        buf[idx : idx + 4] = bytes(color)


def draw_line(
    buf: bytearray,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: tuple[int, int, int, int],
    thick: bool = True,
) -> None:
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        set_px(buf, x0, y0, color)
        if thick:
            set_px(buf, x0 + 1, y0, color)
            set_px(buf, x0, y0 + 1, color)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def draw_label_2x(buf: bytearray, x: int, y: int, text: str) -> None:
    """Draw 2x-scaled crisp text with a white halo for readability on any UV color."""
    # Pass 1: white halo
    cx = x
    for ch in text:
        glyph = FONT_3X5.get(ch.upper())
        if glyph:
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        px0, py0 = cx + gx * 2, y + gy * 2
                        for dy in range(-1, 3):
                            for dx in range(-1, 3):
                                set_px(buf, px0 + dx, py0 + dy, CITY_HALO)
        cx += 8
    # Pass 2: dark foreground
    cx = x
    for ch in text:
        glyph = FONT_3X5.get(ch.upper())
        if glyph:
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        px0, py0 = cx + gx * 2, y + gy * 2
                        for dy in (0, 1):
                            for dx in (0, 1):
                                set_px(buf, px0 + dx, py0 + dy, LABEL_COLOR)
        cx += 8


def extract_rings(geom: dict) -> list[list[tuple[float, float]]]:
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    rings: list[list[tuple[float, float]]] = []
    if gtype == "Polygon":
        for ring in coords:
            rings.append([project(pt[0], pt[1]) for pt in ring])
    elif gtype == "MultiPolygon":
        for poly in coords:
            for ring in poly:
                rings.append([project(pt[0], pt[1]) for pt in ring])
    return rings


def main() -> None:
    url = "https://apps.arpae.it/REST/province_geojson?max_results=20"
    req = urllib.request.Request(url, headers={"User-Agent": "ha-arpae-uv-overlay/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    # Fully transparent canvas
    buf = bytearray((0, 0, 0, 0) * (WIDTH * HEIGHT))

    all_rings: list[list[tuple[float, float]]] = []
    for item in data.get("_items") or []:
        geom = item.get("geometry") or item.get("geom") or {}
        if not geom and "features" in item:
            for feat in item["features"]:
                all_rings.extend(extract_rings(feat.get("geometry") or {}))
        else:
            all_rings.extend(extract_rings(geom))

    for ring in all_rings:
        for i in range(len(ring) - 1):
            x0, y0 = int(round(ring[i][0])), int(round(ring[i][1]))
            x1, y1 = int(round(ring[i + 1][0])), int(round(ring[i + 1][1]))
            draw_line(buf, x0, y0, x1, y1, BORDER_COLOR, thick=True)

    for code, (lat, lon) in CITIES.items():
        cx, cy = int(round(project(lon, lat)[0])), int(round(project(lon, lat)[1]))
        # Halo dot
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if dx * dx + dy * dy <= 16:
                    set_px(buf, cx + dx, cy + dy, CITY_HALO)
        # Inner dark dot
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dx * dx + dy * dy <= 5:
                    set_px(buf, cx + dx, cy + dy, CITY_DOT)
        draw_label_2x(buf, cx + 8, cy - 5, code)

    out_path = (
        Path(__file__).resolve().parent.parent
        / "custom_components"
        / "arpae_meteo"
        / "assets"
        / "uv_overlay.png"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(encode_png(WIDTH, HEIGHT, buf))
    print(f"Generated {out_path} ({WIDTH}x{HEIGHT}, {out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
