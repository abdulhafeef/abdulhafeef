"""Regression checks on rendered calendar and chart marks."""

import sys
import unittest
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from calendar_art import DARK, LIGHT, stats_svg
from spectrum import DAY as ONE
from spectrum import heading_svg, landscape_svg, radar, weekly_svg

SVG = "{http://www.w3.org/2000/svg}"


class ProfileArt(unittest.TestCase):
    def setUp(self):
        self.end = date(2026, 12, 26)
        self.days = {self.end - i * ONE: i % 12 if i < 35 else 0 for i in range(365)}
        self.data = {
            "name": "Test & Co",
            "login": "example",
            "public_repos": 9,
            "owned_forks": 2,
        }

    def test_no_sample_data_or_card_in_stats(self):
        for light in (False, True):
            for mobile in (False, True):
                result = stats_svg(43210, 12345, 54, 11, light=light, mobile=mobile)
                self.assertIn("43,210", result)
                self.assertIn("12,345", result)
                self.assertNotIn("<rect", result)
                self.assertNotIn("<path", result)
                self.assertIn("Visible commits", result)
                for col in LIGHT if light else DARK:
                    self.assertIn(col, result)
                ET.fromstring(result)
        for title in ("Contributions & Stats", "GitHub Activity"):
            ET.fromstring(heading_svg(title))

    def test_no_motion_fallback_and_weekly_wave(self):
        for mobile in (True, False):
            for light in (True, False):
                params = dict(light=light, mobile=mobile, **self.data)
                line = weekly_svg(self.days, self.end, **params)
                still = weekly_svg(self.days, self.end, animate=False, **params)
                self.assertIn("stop-color:", line)
                self.assertIn("12s", line)
                self.assertEqual(line.split("</style>")[1], still.split("</style>")[1])
                self.assertIn('mask="url(#under)"', line)
                for static in (
                    still,
                    landscape_svg(
                        self.days,
                        self.end,
                        counts=(0, 0, 0, 0, 0),
                        languages={},
                        light=light,
                        mobile=mobile,
                        animate=False,
                    ),
                ):
                    ET.fromstring(static)
                    self.assertNotIn("@keyframes", static)
                    self.assertNotIn("<script", static)
                    self.assertNotIn("<animate", static)

    def test_radar_zero(self):
        for light in (True, False):
            group = ET.fromstring(
                "<svg>" + radar((10, 3, 4, 0, 5), 100, 100, light) + "</svg>"
            )
            dots = list(group.iter("circle"))
            self.assertEqual(len({n.get("fill") for n in dots}), 5)
            self.assertEqual(
                (float(dots[3].get("cx")), float(dots[3].get("cy"))), (100, 100)
            )
