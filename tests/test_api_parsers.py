"""Unit tests for all ARPAe Emilia-Romagna API parsers."""

from __future__ import annotations

import base64
import unittest

from tests.ha_stubs import install_ha_stubs

install_ha_stubs()

from custom_components.arpae_meteo.api import (
    _sanitize_error,
    _sanitize_url,
    compute_apparent_temperature,
    compute_dew_point,
    detect_nearest_province,
    haversine_km,
    parse_air_quality,
    parse_alerts,
    parse_coastal,
    parse_hydro_reading,
    parse_icon2i_hourly,
    parse_pollen,
    parse_radar,
    parse_snow_reading,
    parse_uv_heatwave,
    parse_weather_bulletin,
    parse_weather_observation,
)


class TestArpaeParsers(unittest.TestCase):
    def test_geo_and_comfort_helpers(self) -> None:
        self.assertEqual(detect_nearest_province(44.4949, 11.3426), "BO")
        self.assertEqual(detect_nearest_province(44.0678, 12.5695), "RN")
        self.assertAlmostEqual(haversine_km(44.5, 11.3, 44.5, 11.3), 0.0)
        self.assertIsNotNone(compute_dew_point(10.0, 80.0))
        self.assertLess(compute_apparent_temperature(2.0, 80.0, 25.0), 2.0)
        self.assertGreater(compute_apparent_temperature(32.0, 70.0, 5.0), 32.0)

        # Ensure query strings (coordinates) are stripped from URLs and exception messages
        raw_url = "https://api.open-meteo.com/v1/forecast?latitude=44.5960&longitude=10.8580&models=italia_meteo_arpae_icon_2i"
        self.assertEqual(_sanitize_url(raw_url), "https://api.open-meteo.com/v1/forecast")
        err_txt = _sanitize_error(RuntimeError(f"Connection failed for {raw_url}"))
        self.assertNotIn("44.5960", err_txt)
        self.assertNotIn("10.8580", err_txt)
        self.assertIn("https://api.open-meteo.com/v1/forecast", err_txt)

    def test_parse_weather_observation(self) -> None:
        sample = {
            "_id": "2295",
            "anagrafica": {"nome": "Bologna Urbana"},
            "dati": {
                "20261201": {
                    "1100": {"temperatura_istantanea_2m": 5.0, "umidita_istantanea_2m": 75.0},
                    "1130": {
                        "temperatura_istantanea_2m": 6.5,
                        "umidita_istantanea_2m": 70.0,
                        "pressione_atmosferica": 1018.2,
                        "velocita_vento_istantanea_10m": 2.5,
                        "direzione_vento_istantanea_10m": 180.0,
                        "precipitazione_cumulata_1h": 0.4,
                        "radiazione_media_oraria_alto": 312.5,
                    },
                }
            },
        }
        obs = parse_weather_observation(sample)
        self.assertEqual(obs.station_id, "2295")
        self.assertEqual(obs.station_name, "Bologna Urbana")
        self.assertEqual(obs.temperature, 6.5)
        self.assertEqual(obs.humidity, 70.0)
        self.assertEqual(obs.pressure, 1018.2)
        self.assertEqual(obs.solar_radiation, 312.5)
        self.assertEqual(obs.wind_speed_kmh, 9.0)
        self.assertEqual(obs.precipitation_1h, 0.4)
        self.assertIsNotNone(obs.dew_point)

    def test_parse_snow_reading(self) -> None:
        items = [
            {"station_id": "5569", "reftime": "Fri, 18 Dec 2026 13:30:00 GMT", "value": 0.13},
            {"station_id": "5509", "reftime": "Fri, 18 Dec 2026 13:30:00 GMT", "value": -0.02},
        ]
        s1 = parse_snow_reading(items, "5569", "Lago Scaffaiolo", 1794.0)
        self.assertEqual(s1.snow_depth_cm, 13.0)
        self.assertEqual(s1.station_name, "Lago Scaffaiolo")
        self.assertEqual(s1.altitude_m, 1794.0)
        # Tiny negative bare-ground sensor noise clamps cleanly to 0.0 cm
        s2 = parse_snow_reading(items, "5509", "Febbio")
        self.assertEqual(s2.snow_depth_cm, 0.0)

    def test_parse_weather_bulletin(self) -> None:
        sample = {
            "_id": "20261201",
            "oggi": {
                "bollettino": {
                    "emissione": "martedì 1 dicembre 2026",
                    "regionale": {"testo": {"cielo": "Sereno", "temperatura": "Stabile", "vento": "Debole"}},
                    "dati": {
                        "temperatura_minima": {"t10": {"descrizione": "BO pianura", "dato": "1"}},
                        "temperatura_massima": {"t10": {"descrizione": "BO pianura", "dato": "9"}},
                    },
                    "provinciale": {
                        "BO": {
                            "pomeriggio": {
                                "P": {"icona": "a002", "it": "cielo velato", "en": "partly cloudy"}
                            }
                        }
                    },
                }
            },
            "domani": {
                "bollettino": {
                    "dati": {
                        "temperatura_minima": {"t10": {"descrizione": "BO pianura", "dato": "2"}},
                        "temperatura_massima": {"t10": {"descrizione": "BO pianura", "dato": "10"}},
                    },
                    "provinciale": {
                        "BO": {
                            "pomeriggio": {
                                "P": {"icona": "a009", "it": "pioggia debole", "en": "light rain"}
                            }
                        }
                    },
                }
            },
            "tendenza": {
                "bollettino": {
                    "testo": "Tempo stabile",
                    "giorno1": {
                        "tm": "a001",
                        "tt": "in aumento",
                        "tm_it": "sereno",
                        "tm_en": "sunny",
                        "tt_it": "temperatura in aumento",
                    },
                }
            },
        }
        bol = parse_weather_bulletin(sample, province="BO", terrain_zone="P", current_hour=15)
        self.assertEqual(bol.bulletin_date, "2026-12-01")
        self.assertEqual(bol.current_condition, "partlycloudy")
        self.assertEqual(len(bol.daily), 3)
        self.assertEqual(bol.daily[0].temp_min, 1.0)
        self.assertEqual(bol.daily[0].temp_max, 9.0)
        self.assertEqual(bol.daily[1].condition, "rainy")
        self.assertTrue(bol.daily[2].is_trend)
        self.assertEqual(bol.daily[2].temp_max, 11.5)
        self.assertEqual(bol.daily[2].temp_min, 3.5)

    def test_parse_icon2i_hourly(self) -> None:
        payload = {
            "hourly": {
                "time": ["2026-12-01T12:00", "2026-12-01T13:00"],
                "temperature_2m": [8.5, 9.1],
                "relative_humidity_2m": [72, 68],
                "surface_pressure": [1019.0, 1018.5],
                "wind_speed_10m": [11.2, 10.0],
                "wind_direction_10m": [90, 95],
                "precipitation": [0.0, 1.2],
                "precipitation_probability": [10, 60],
                "weather_code": [0, 61],
                "is_day": [1, 1],
            }
        }
        items = parse_icon2i_hourly(payload)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].condition, "sunny")
        self.assertEqual(items[1].condition, "rainy")
        self.assertEqual(items[1].precipitation_probability, 60)

    def test_parse_alerts(self) -> None:
        payload = {
            "dataEmissione": "Dec 1, 2026",
            "titolo": "Allerta gialla per temporali",
            "link": "/documents/allerta.pdf",
            "D1": {"idraulica": "green", "temporali": "yellow", "vento": "green"},
        }
        alert = parse_alerts(payload, "D1")
        self.assertEqual(alert.overall_level, "yellow")
        self.assertEqual(alert.hazards["temporali"], "yellow")
        self.assertTrue(alert.pdf_url.startswith("https://allertameteo.regione.emilia-romagna.it/"))

        # Missing zone must return None (unknown), never "green"
        missing = parse_alerts(payload, "Z9")
        self.assertIsNone(missing.overall_level)
        self.assertEqual(missing.hazards, {})

    def test_parse_air_quality(self) -> None:
        qa_bol = {
            "_id": "20261130",
            "bo": [
                {
                    "data": [
                        {
                            "idstazione": "7000001",
                            "stazione": "BOLOGNA - PORTA SAN FELICE",
                            "pm10": " 55",
                            "pm25": " 28",
                            "no2": " 42",
                            "o3mediaorariamax": " 65",
                            "o3media8oremax": " 58",
                            "pm10supgiorni": "18",
                        }
                    ]
                }
            ],
        }
        traffic = {"_id": "20261130", "BO": "rosso", "prossima_emissione": "2026-12-02"}
        dust = {"dati": [{"id_stazione": "7000001", "numero_di_episodi": 3}]}
        aq = parse_air_quality(qa_bol, traffic, dust, "BO", "7000001")
        self.assertEqual(aq.pm10, 55.0)
        self.assertEqual(aq.pm25, 28.0)
        self.assertEqual(aq.traffic_status, "rosso")
        self.assertEqual(aq.dust_episodes_year, 3)

        # Cross-province station lookup: configured province is MO, but selected station is in BO
        aq_cross = parse_air_quality(qa_bol, traffic, dust, "MO", "7000001")
        self.assertEqual(aq_cross.station_id, "7000001")
        self.assertEqual(aq_cross.pm10, 55.0)

    def test_parse_hydro_reading(self) -> None:
        readings = [
            {"station_id": "5570", "reftime": "Tue, 01 Dec 2026 11:00:00 GMT", "value": 2.4},
            {"station_id": "5570", "reftime": "Tue, 01 Dec 2026 10:00:00 GMT", "value": 2.1},
        ]
        thresholds = [
            {"idstazione": "5570", "nomestaz": "Reno Casalecchio", "soglia1": 1.5, "soglia2": 2.3, "soglia3": 3.0}
        ]
        hydro = parse_hydro_reading(readings, thresholds, "5570")
        self.assertEqual(hydro.level_m, 2.4)
        self.assertEqual(hydro.trend, "rising")
        self.assertEqual(hydro.alert_level, "orange")

        # Missing reading or missing thresholds must return alert_level=None (unknown)
        no_reading = parse_hydro_reading([], thresholds, "5570")
        self.assertIsNone(no_reading.alert_level)
        no_thresh = parse_hydro_reading(readings, [], "5570")
        self.assertIsNone(no_thresh.alert_level)

    def test_parse_pollen(self) -> None:
        bol = {
            "numero_bollettino": 47,
            "data_bollettino": "2026-11-25",
            "commento": {"evidenza": "Alternaria presente"},
            "stazioni": [{"_id": "4181", "nome": "Bologna"}],
            "letture": {
                "4181": {
                    "GRAMINACEE": {"dati": {"22/11/2026": {"value": 0.0, "classe": "assente"}}},
                    "ALTERNARIA": {"dati": {"22/11/2026": {"value": 35.2, "classe": "media"}}, "tendenza": "S"},
                }
            },
        }
        p = parse_pollen(bol, "4181")
        self.assertEqual(p.station_name, "Bologna")
        self.assertEqual(p.dominant_family, "ALTERNARIA")
        self.assertEqual(p.dominant_level, "media")

    def test_parse_uv_coastal_and_radar(self) -> None:
        uv = parse_uv_heatwave(
            {"_id": "20261201", "mappe": [{"mappa": {"file": {"file": "/media/test.png"}}}]},
            {"_id": "20260715", "thom": {"BO": "disagio moderato"}},
            "BO",
        )
        self.assertEqual(uv.uv_map_url, "https://apps.arpae.it/REST/media/test.png")
        self.assertEqual(uv.heatwave_level, "disagio moderato")

        coastal = parse_coastal(
            {
                "_id": "53450",
                "anagrafica": {"nome": "Calipso"},
                "dati": {
                    "20261201": {
                        "1100": {
                            "altezza_significativa_onde_30min": 0.85,
                            "periodo_onde_medio_30min": 4.2,
                            "temperatura_acqua_mare_media_30min": 14.1,
                        }
                    }
                },
            },
            {
                "stazioni": {
                    "Porto Corsini": {
                        "nome": "Porto Corsini",
                        "geometry": {"coordinates": [12.28, 44.49]},
                        "previsioni": {"2026-12-01T00:00:00Z": [["2026-12-01T06:00:00Z", 0.25]]},
                    }
                }
            },
            {
                "_id": "RN_39",
                "anagrafica": {
                    "nome_stazione": "Cattolica",
                    "qualita_acque": {"ita": "eccellente", "eng": "excellent"},
                },
                "ordinanze": [],
            },
            lat=44.41,
            lon=12.20,
        )
        self.assertEqual(coastal.wave_height_m, 0.85)
        self.assertEqual(coastal.sea_temp_c, 14.1)
        self.assertEqual(coastal.tide_level_m, 0.25)
        self.assertEqual(coastal.bathing_quality_it, "eccellente")
        self.assertFalse(coastal.bathing_ban)

        raw_png = b"\x89PNG\r\n\x1a\nfake"
        radar = parse_radar(
            {"data_validita": "2026-12-01T11:25:00Z", "mappa": {"image_data": base64.b64encode(raw_png).decode()}}
        )
        self.assertEqual(radar.image_bytes, raw_png)


if __name__ == "__main__":
    unittest.main()
