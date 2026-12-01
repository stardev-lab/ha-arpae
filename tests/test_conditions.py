"""Unit tests for ARPAe and WMO weather condition mapping."""

from __future__ import annotations

import unittest

from tests.ha_stubs import install_ha_stubs

install_ha_stubs()

from custom_components.arpae_meteo.conditions import (
    COND_CLEAR_NIGHT,
    COND_CLOUDY,
    COND_FOG,
    COND_HAIL,
    COND_LIGHTNING_RAINY,
    COND_PARTLYCLOUDY,
    COND_POURING,
    COND_RAINY,
    COND_SNOWY,
    COND_SNOWY_RAINY,
    COND_SUNNY,
    map_arpae_condition,
    map_wmo_condition,
)


class TestConditions(unittest.TestCase):
    def test_icon_codes(self) -> None:
        self.assertEqual(map_arpae_condition("a001"), COND_SUNNY)
        self.assertEqual(map_arpae_condition("a001", is_night=True), COND_CLEAR_NIGHT)
        self.assertEqual(map_arpae_condition("a002"), COND_PARTLYCLOUDY)
        self.assertEqual(map_arpae_condition("a005"), COND_CLOUDY)
        self.assertEqual(map_arpae_condition("a008"), COND_FOG)
        self.assertEqual(map_arpae_condition("a009"), COND_RAINY)
        self.assertEqual(map_arpae_condition("a011"), COND_POURING)
        self.assertEqual(map_arpae_condition("a013"), COND_LIGHTNING_RAINY)
        self.assertEqual(map_arpae_condition("a015"), COND_SNOWY)

    def test_text_priority(self) -> None:
        self.assertEqual(
            map_arpae_condition("a004", text_it="Temporali forti e rovesci"),
            COND_LIGHTNING_RAINY,
        )
        self.assertEqual(
            map_arpae_condition("a009", text_it="Pioggia mista a neve"),
            COND_SNOWY_RAINY,
        )
        self.assertEqual(
            map_arpae_condition("a001", text_it="Sereno con nebbia in pianura"),
            COND_FOG,
        )
        self.assertEqual(
            map_arpae_condition(None, text_en="Heavy hail storm"),
            COND_HAIL,
        )

    def test_wmo_codes(self) -> None:
        self.assertEqual(map_wmo_condition(0, is_night=False), COND_SUNNY)
        self.assertEqual(map_wmo_condition(0, is_night=True), COND_CLEAR_NIGHT)
        self.assertEqual(map_wmo_condition(65), COND_POURING)
        self.assertEqual(map_wmo_condition(95), COND_LIGHTNING_RAINY)
        self.assertEqual(map_wmo_condition(None), COND_PARTLYCLOUDY)


if __name__ == "__main__":
    unittest.main()
