"""Generate the 549x427 Web Mercator Emilia-Romagna radar basemap PNG from ARPAe province_geojson.

Uses Web Mercator (EPSG:3857) projection matching Leaflet's L.imageOverlay on ARPAe's website
for the exact bounds of `meteo_radar_stima_pioggia`:
  lon: 8.5000 .. 13.2058
  lat: 43.4000 .. 46.0010
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import struct
import urllib.request
import zlib

LON_MIN, LON_MAX = 8.5, 13.2058
LAT_MIN, LAT_MAX = 43.4, 46.001


def _merc_y(lat_deg: float) -> float:
    return math.log(math.tan(math.pi / 4.0 + math.radians(lat_deg) / 2.0))


MERC_Y_MIN = _merc_y(LAT_MIN)
MERC_Y_MAX = _merc_y(LAT_MAX)
MERC_X_SPAN = math.radians(LON_MAX - LON_MIN)
MERC_Y_SPAN = MERC_Y_MAX - MERC_Y_MIN

WIDTH = 549
HEIGHT = int(round(WIDTH * (MERC_Y_SPAN / MERC_X_SPAN)))  # 427 px (true Web Mercator ratio)

# Colors (R, G, B, A)
BG_COLOR = (15, 23, 42, 255)         # Deep slate navy (#0f172a)
GRID_COLOR = (28, 39, 58, 255)       # Subtle grid
LAND_COLOR = (34, 48, 70, 255)       # Emilia-Romagna fill (#223046)
BORDER_COLOR = (120, 145, 175, 255)  # Province borders (#7891af)
CITY_DOT = (226, 232, 240, 255)      # Capital city dots (#e2e8f0)
LABEL_COLOR = (180, 198, 220, 255)   # Subtle crisp labels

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

# Minimal 3x5 bitmap font for 2-letter province codes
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


def draw_text(buf: bytearray, x: int, y: int, text: str, color: tuple[int, int, int, int]) -> None:
    cx = x
    for ch in text:
        glyph = FONT_3X5.get(ch.upper())
        if glyph:
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        set_px(buf, cx + gx, y + gy, color)
        cx += 4


def draw_line(
    buf: bytearray, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int, int]
) -> None:
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        set_px(buf, x0, y0, color)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def fill_polygon(
    buf: bytearray, pts: list[tuple[float, float]], color: tuple[int, int, int, int]
) -> None:
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y_min = max(0, int(min(ys)))
    y_max = min(HEIGHT - 1, int(max(ys)) + 1)
    n = len(pts)
    for y in range(y_min, y_max + 1):
        yf = y + 0.5
        xs: list[float] = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yf < y2) or (y2 <= yf < y1):
                xs.append(x1 + (yf - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            x_start = max(0, int(xs[i]))
            x_end = min(WIDTH - 1, int(xs[i + 1]))
            for x in range(x_start, x_end + 1):
                set_px(buf, x, y, color)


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
    req = urllib.request.Request(url, headers={"User-Agent": "ha-arpae-basemap/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    buf = bytearray(BG_COLOR * (WIDTH * HEIGHT))

    # Subtle 1-degree lat/lon grid
    for lon in (9, 10, 11, 12, 13):
        gx = int(round(project(lon, LAT_MIN)[0]))
        draw_line(buf, gx, 0, gx, HEIGHT - 1, GRID_COLOR)
    for lat in (44, 45):
        gy = int(round(project(LON_MIN, lat)[1]))
        draw_line(buf, 0, gy, WIDTH - 1, gy, GRID_COLOR)

    all_rings: list[list[tuple[float, float]]] = []
    for item in data.get("_items") or []:
        geom = item.get("geometry") or item.get("geom") or {}
        if not geom and "features" in item:
            for feat in item["features"]:
                all_rings.extend(extract_rings(feat.get("geometry") or {}))
        else:
            all_rings.extend(extract_rings(geom))

    for ring in all_rings:
        fill_polygon(buf, ring, LAND_COLOR)

    for ring in all_rings:
        for i in range(len(ring) - 1):
            x0, y0 = int(round(ring[i][0])), int(round(ring[i][1]))
            x1, y1 = int(round(ring[i + 1][0])), int(round(ring[i + 1][1]))
            draw_line(buf, x0, y0, x1, y1, BORDER_COLOR)

    for code, (lat, lon) in CITIES.items():
        cx, cy = int(round(project(lon, lat)[0])), int(round(project(lon, lat)[1]))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if abs(dx) + abs(dy) <= 1:
                    set_px(buf, cx + dx, cy + dy, CITY_DOT)
        draw_text(buf, cx + 4, cy - 2, code, LABEL_COLOR)

    out_path = (
        Path(__file__).resolve().parent.parent
        / "custom_components"
        / "arpae_meteo"
        / "assets"
        / "radar_basemap.png"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(encode_png(WIDTH, HEIGHT, buf))
    print(f"Generated {out_path} ({WIDTH}x{HEIGHT}, {out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
