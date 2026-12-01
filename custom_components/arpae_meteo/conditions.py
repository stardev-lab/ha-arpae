"""Weather condition mappers for ARPAe Emilia-Romagna icons, text, and WMO codes."""

from __future__ import annotations

# Standard Home Assistant weather condition strings
COND_SUNNY = "sunny"
COND_CLEAR_NIGHT = "clear-night"
COND_PARTLYCLOUDY = "partlycloudy"
COND_CLOUDY = "cloudy"
COND_FOG = "fog"
COND_RAINY = "rainy"
COND_POURING = "pouring"
COND_SNOWY = "snowy"
COND_SNOWY_RAINY = "snowy-rainy"
COND_LIGHTNING_RAINY = "lightning-rainy"
COND_HAIL = "hail"
COND_WINDY = "windy"

# ARPAe SIMC bulletin icon codes (a001 .. a0xx / n0xx)
# Verified against ARPAe meteo_bollettini_homepage iconography
ARPAE_ICON_MAP: dict[str, str] = {
    "a001": COND_SUNNY,
    "a002": COND_PARTLYCLOUDY,
    "a003": COND_PARTLYCLOUDY,
    "a004": COND_CLOUDY,
    "a005": COND_CLOUDY,
    "a006": COND_FOG,
    "a007": COND_FOG,
    "a008": COND_FOG,
    "a009": COND_RAINY,
    "a010": COND_RAINY,
    "a011": COND_POURING,
    "a012": COND_RAINY,
    "a013": COND_LIGHTNING_RAINY,
    "a014": COND_LIGHTNING_RAINY,
    "a015": COND_SNOWY,
    "a016": COND_SNOWY,
    "a017": COND_SNOWY_RAINY,
    "a018": COND_SNOWY_RAINY,
    "a019": COND_HAIL,
    "a020": COND_WINDY,
}

# WMO weather interpretation codes (used by Open-Meteo ARPAe ICON-2I)
WMO_CODE_MAP: dict[int, str] = {
    0: COND_SUNNY,
    1: COND_PARTLYCLOUDY,
    2: COND_PARTLYCLOUDY,
    3: COND_CLOUDY,
    45: COND_FOG,
    48: COND_FOG,
    51: COND_RAINY,
    53: COND_RAINY,
    55: COND_RAINY,
    56: COND_SNOWY_RAINY,
    57: COND_SNOWY_RAINY,
    61: COND_RAINY,
    63: COND_RAINY,
    65: COND_POURING,
    66: COND_SNOWY_RAINY,
    67: COND_SNOWY_RAINY,
    71: COND_SNOWY,
    73: COND_SNOWY,
    75: COND_SNOWY,
    77: COND_SNOWY,
    80: COND_RAINY,
    81: COND_RAINY,
    82: COND_POURING,
    85: COND_SNOWY,
    86: COND_SNOWY,
    95: COND_LIGHTNING_RAINY,
    96: COND_HAIL,
    99: COND_HAIL,
}


def map_arpae_condition(
    icon_code: str | None = None,
    text_it: str | None = None,
    text_en: str | None = None,
    is_night: bool = False,
) -> str:
    """Map an ARPAe icon code and/or Italian/English description to a HA condition."""
    combined = f"{text_it or ''} {text_en or ''}".lower()

    # Check high-priority severe weather keywords first (more specific than icon codes)
    if any(k in combined for k in ("grandin", "hail")):
        return COND_HAIL
    if any(k in combined for k in ("temporal", "thunderstorm", "fulmin")):
        return COND_LIGHTNING_RAINY
    if any(k in combined for k in ("mista a neve", "pioggia e neve", "sleet", "freezing rain", "gelicidio")):
        return COND_SNOWY_RAINY
    if any(k in combined for k in ("neve", "nevica", "snow")):
        return COND_SNOWY
    if any(k in combined for k in ("rovesci", "piogge intense", "forti piogge", "heavy rain", "downpour")):
        return COND_POURING
    if any(k in combined for k in ("piogg", "piovigg", "rain", "shower", "drizzle")):
        return COND_RAINY
    if any(k in combined for k in ("nebbi", "foschi", "fog", "mist", "haze")):
        return COND_FOG

    # Direct icon code lookup
    if icon_code:
        code = icon_code.strip().lower()
        # Handle night variants like n001 -> a001
        if code.startswith("n") and len(code) == 4:
            code = "a" + code[1:]
        if code in ARPAE_ICON_MAP:
            cond = ARPAE_ICON_MAP[code]
            if cond == COND_SUNNY and is_night:
                return COND_CLEAR_NIGHT
            return cond

    # Text fallback for clouds / sun
    if any(k in combined for k in ("molto nuvolos", "coperto", "overcast", "cloudy")):
        if any(k in combined for k in ("poco", "parzial", "velat", "variabil", "partly", "high clouds")):
            return COND_PARTLYCLOUDY
        return COND_CLOUDY
    if any(k in combined for k in ("poco nuvolos", "parzialmente", "velat", "variabil", "partly")):
        return COND_PARTLYCLOUDY
    if any(k in combined for k in ("seren", "clear", "sunny")):
        return COND_CLEAR_NIGHT if is_night else COND_SUNNY

    return COND_PARTLYCLOUDY


def map_wmo_condition(wmo_code: int | None, is_night: bool = False) -> str:
    """Map a WMO weather code (Open-Meteo ICON-2I) to a standard HA condition."""
    if wmo_code is None:
        return COND_PARTLYCLOUDY
    cond = WMO_CODE_MAP.get(int(wmo_code), COND_PARTLYCLOUDY)
    if cond == COND_SUNNY and is_night:
        return COND_CLEAR_NIGHT
    return cond
