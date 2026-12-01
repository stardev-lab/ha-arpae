"""Live integration smoke test against real ARPAe, Allerta Meteo ER, and Open-Meteo ICON-2I APIs.

Run manually with: python tests/test_live_api.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import aiohttp  # noqa: E402

from tests.ha_stubs import install_ha_stubs  # noqa: E402

install_ha_stubs()

from custom_components.arpae_meteo.api import ArpaeApiClient  # noqa: E402


async def run_live_smoke_test() -> None:
    # Bologna coordinates for inland + Rimini coordinates for coastal check
    bo_lat, bo_lon = 44.4949, 11.3426
    rn_lat, rn_lon = 44.0678, 12.5695

    async with aiohttp.ClientSession() as session:
        client = ArpaeApiClient(session)

        print("1. Station discovery (Bologna)...")
        w_st = await client.async_fetch_weather_stations(bo_lat, bo_lon)
        h_st = await client.async_fetch_hydro_stations(bo_lat, bo_lon)
        aq_st = await client.async_fetch_aq_stations(bo_lat, bo_lon)
        p_st = await client.async_fetch_pollen_stations(bo_lat, bo_lon)
        buoys = await client.async_fetch_marine_buoys(rn_lat, rn_lon)
        bathing = await client.async_fetch_bathing_stations(rn_lat, rn_lon)

        assert w_st and h_st and aq_st and p_st and buoys and bathing
        print(f"   Nearest weather: {w_st[0].name} ({w_st[0].station_id}, {w_st[0].distance_km} km)")
        print(f"   Nearest hydro:   {h_st[0].name} ({h_st[0].station_id}, {h_st[0].distance_km} km)")
        print(f"   Nearest AQ:      {aq_st[0].name} ({aq_st[0].station_id}, {aq_st[0].distance_km} km)")
        print(f"   Nearest pollen:  {p_st[0].name} ({p_st[0].station_id}, {p_st[0].distance_km} km)")
        print(f"   Nearest buoy:    {buoys[0].name} ({buoys[0].station_id}, {buoys[0].distance_km} km)")
        print(f"   Nearest bathing: {bathing[0].name} ({bathing[0].station_id}, {bathing[0].distance_km} km)")

        print("2. Weather bulletin (BO)...")
        bol = await client.async_get_weather_bulletin("BO", "P")
        assert bol.daily
        print(f"   Date={bol.bulletin_date}, current={bol.current_condition}, days={len(bol.daily)}")
        for d in bol.daily:
            tag = "TREND" if d.is_trend else "DETAIL"
            print(f"     - {d.date} [{tag}] {d.condition} ({d.temp_min}..{d.temp_max}°C)")

        print("3. Weather observation (nearest active station)...")
        obs = None
        for cand in w_st[:5]:
            try:
                obs = await client.async_get_weather_observation(cand.station_id)
                if obs.temperature is not None:
                    break
            except Exception:
                continue
        assert obs is not None
        print(f"   Station={obs.station_name}, T={obs.temperature}°C, H={obs.humidity}%, ts={obs.timestamp}")

        print("4. Optional ICON-2I hourly forecast (Open-Meteo)...")
        hourly = await client.async_get_icon2i_hourly(bo_lat, bo_lon)
        assert hourly
        print(f"   Hourly points={len(hourly)}, first={hourly[0].datetime_iso} {hourly[0].temperature}°C {hourly[0].condition}")

        print("5. Allerta Meteo ER (D1)...")
        alert = await client.async_get_alerts("D1")
        print(f"   Zone={alert.zone_id}, level={alert.overall_level}, title={alert.title[:80]}")

        print("6. Air Quality + Traffic Restrictions (BO)...")
        aq = await client.async_get_air_quality("BO", aq_st[0].station_id, aq_st[0].name)
        print(f"   Station={aq.station_name}, PM10={aq.pm10}, PM2.5={aq.pm25}, NO2={aq.no2}, traffic={aq.traffic_status}")

        print("7. Hydrology / River level...")
        hydro = await client.async_get_hydro(h_st[0].station_id, h_st[0].name)
        print(f"   Station={hydro.station_name}, level={hydro.level_m}m, trend={hydro.trend}, alert={hydro.alert_level}")

        print("8. Pollen...")
        pollen = await client.async_get_pollen(p_st[0].station_id, p_st[0].name)
        print(f"   Station={pollen.station_name}, level={pollen.dominant_level}, dominant={pollen.dominant_family}, taxa={len(pollen.taxa)}")

        print("9. UV & Heatwave...")
        uv = await client.async_get_uv_heatwave("BO")
        print(f"   UV date={uv.uv_date}, img_bytes={len(uv.uv_image_bytes) if uv.uv_image_bytes else 0}, heatwave={uv.heatwave_level}")

        print("10. Coastal & Marine (Rimini/Ravenna)...")
        coastal = await client.async_get_coastal(rn_lat, rn_lon, buoys[0].station_id, bathing[0].station_id)
        print(f"   Buoy={coastal.buoy_name}, wave={coastal.wave_height_m}m, seaT={coastal.sea_temp_c}°C, tide={coastal.tide_station} {coastal.tide_level_m}m, bathing={coastal.bathing_quality_it}")

        print("11. Live Radar PNG...")
        radar = await client.async_get_radar()
        assert radar.image_bytes and len(radar.image_bytes) > 100
        print(f"   Valid={radar.valid_at}, PNG bytes={len(radar.image_bytes)}")

        print("\nALL 11 LIVE CHECKS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_live_smoke_test())
