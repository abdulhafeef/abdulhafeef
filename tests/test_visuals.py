"""Regression checks on rendered calendar and chart marks."""

import itertools
import re
import sys
import unittest
from colorsys import rgb_to_hsv
from datetime import date
from math import dist
from pathlib import Path
from random import Random
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from calendar_art import (
    DARK,
    LEVELS,
    LIGHT,
    ONE,
    calendar_data,
    motion_path,
    snake_svg,
    stats_svg,
)
from snk import HOME, first_hits, route
from spectrum import heading_svg, ink, landscape_svg, radar, weekly_svg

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

    def test_pigments_belong_to_the_grid_not_the_snake(self):
        for light in (False, True):
            blank = {k: 0 for k in self.days}
            for i in range(9):
                blank[self.end - i * ONE] = 1
            cells = calendar_data(blank, self.end, light)
            active = [c for c in cells if c[3]]
            self.assertEqual(len({c[4] for c in cells}), 1 if light else 53)
            self.assertEqual(len({c[5] for c in active}), 9)
            self.assertTrue(all(c[4] == c[5] for c in cells if c[3] == 0))
            # In the static file there is no snake to contribute any colours.
            static = ET.fromstring(
                snake_svg(blank, self.end, light=light, animate=False)
            )
            dots = [
                r.get("fill")
                for r in static.iter(SVG + "rect")
                if r.get("class", "").startswith("day ")
            ]
            self.assertEqual(dots, [c[5] for c in active])

    def test_light_text_contrast(self):
        def luminance(color):
            channels = [v / 255 for v in bytes.fromhex(color[1:])]
            return sum(
                weight * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
                for v, weight in zip(channels, (0.2126, 0.7152, 0.0722), strict=True)
            )

        colors = set(LIGHT) | set(ink(True))
        assets = Path(__file__).resolve().parents[1] / "assets"
        for path in assets.rglob("*-light.svg"):
            for label in ET.parse(path).iter(SVG + "text"):
                fill = label.get("fill", "").upper()
                if fill == "#FFFFFF":
                    self.assertEqual(label.text, "NORMAL")
                elif fill.startswith("#"):
                    colors.add(fill)
        # The card surface gives lower contrast than the white page.
        for color in colors:
            ratio = (luminance("#F8FAFC") + 0.05) / (luminance(color) + 0.05)
            self.assertGreaterEqual(ratio, 4.5, color)

    def test_light_calendar_blends_pigments_with_white(self):
        days = dict.fromkeys(self.days, 1)
        empty = calendar_data(dict.fromkeys(days, 0), self.end, light=True)
        self.assertEqual({c[4] for c in empty}, {"#E9EEF3"})
        full = calendar_data(
            days, self.end, light=True, levels=dict.fromkeys(days, LEVELS[-1])
        )
        for level, fraction in zip(LEVELS[1:], (0.4, 0.6, 0.8, 1.0), strict=True):
            cells = calendar_data(
                days, self.end, light=True, levels=dict.fromkeys(days, level)
            )
            for cell, solid in zip(cells, full, strict=True):
                rgb = bytes.fromhex(solid[5][1:])
                expected = bytes(
                    round(255 * (1 - fraction) + channel * fraction) for channel in rgb
                )
                self.assertEqual(bytes.fromhex(cell[5][1:]), expected)

    def test_clustered_days_follow_the_spectrum(self):
        # Hue in degrees, unwrapped through red. The trail never contributes.
        for n in (1, 2, 3, 9):
            daily = {self.end - i * ONE: int(i < n) for i in range(365)}
            for light in (True, False):
                for animate in (False, True):
                    root = ET.fromstring(
                        snake_svg(daily, self.end, light=light, animate=animate)
                    )
                    tiles = root.findall(SVG + "rect")
                    base = [r for r in tiles if not r.get("class")]
                    self.assertEqual(
                        [r.findtext(SVG + "title") for r in base],
                        [f"{d} · {daily[d]}" for d in sorted(daily)],
                    )
                    self.assertEqual(
                        len({r.get("fill") for r in base}), 1 if light else 53
                    )
                    active = [r for r in tiles if r.get("class", "").startswith("day ")]
                    hues = []
                    for r in active:
                        hue = 360 * rgb_to_hsv(*bytes.fromhex(r.get("fill")[1:]))[0]
                        hues.append(hue - 360 if hue > 310 else hue)
                    self.assertEqual(len(hues), n)
                    if n > 1:
                        self.assertTrue(240 < hues[0] < 285 and -40 < hues[-1] < 0)
                        self.assertTrue(all(a > b for a, b in itertools.pairwise(hues)))
                    if n == 9:
                        for hue, expected in zip(
                            hues,
                            [250, 222, 200, 185, 156, 88, 48, 21, -20],
                            strict=True,
                        ):
                            self.assertAlmostEqual(hue, expected, delta=8)

    def test_one_dot_per_day_and_bar_matches_marks(self):
        for light in (True, False):
            doc = ET.fromstring(snake_svg(self.days, self.end, light=light))
            marks = [
                r
                for r in doc.iter(SVG + "rect")
                if r.get("class", "").startswith("day ")
            ]
            bar = [
                r
                for r in doc.iter(SVG + "rect")
                if r.get("class", "").startswith("bar ")
            ]
            self.assertEqual(len(marks), sum(v > 0 for v in self.days.values()))
            self.assertEqual(len({(r.get("x"), r.get("y")) for r in marks}), len(marks))
            self.assertEqual(len(marks), len(bar))
            self.assertEqual(
                sorted(r.get("fill") for r in bar), sorted(r.get("fill") for r in marks)
            )
            self.assertAlmostEqual(
                sum(float(r.get("width")) - 0.2 for r in bar), 950, delta=0.05
            )

    def test_valid_routes(self):
        rng = Random(34)
        for weekday in range(7):
            d = self.end - weekday * ONE
            for threshold in (0, 0.01, 0.1, 0.5, 0.97, 1):
                daily = {d - i * ONE: int(rng.random() < threshold) for i in range(365)}
                cells = calendar_data(daily, d)
                moves = route(cells)
                self.assertEqual(moves[0], HOME[0])
                if any(daily.values()):
                    self.assertEqual(moves[-4:][::-1], HOME)
                for cell, k in first_hits(moves).items():
                    self.assertEqual(moves.index(cell), k)
                self.assertTrue(
                    all(
                        abs(x - X) + abs(y - Y) == 1
                        for (x, y), (X, Y) in itertools.pairwise(moves)
                    )
                )
                self.assertTrue({(x, y) for x, y, _, n, *_ in cells if n} <= set(moves))
                self.assertEqual(len({(x, y) for x, y, *_ in cells}), 365)

    def test_first_contact_removes_overlay_until_home_reset(self):
        for light in (True, False):
            cells = calendar_data(self.days, self.end, light)
            moves = route(cells)
            _, _, _, contacts = motion_path(moves)
            root = ET.fromstring(snake_svg(self.days, self.end, light=light))
            css = root.findtext(SVG + "style")
            self.assertIn("animation-timing-function:steps(1,end)", css)
            self.assertNotIn("opacity:.", css)
            bases = {
                (r.get("x"), r.get("y")): r.get("fill")
                for r in root.findall(SVG + "rect")
                if r.get("class") is None
            }
            for x, y, _, n, base, _ in cells:
                self.assertEqual(bases[str(25 + 18 * x), str(8 + 18 * y)], base)
                if n:
                    step = moves.index((x, y))
                    at = f"{100 * contacts[step]:.7f}%"
                    self.assertIn(
                        f"@keyframes eat{step}{{0%{{opacity:1}}{at},100%{{opacity:0}}}}",
                        css,
                    )
                    self.assertIn(
                        f"@keyframes add{step}{{0%{{opacity:0}}{at},100%{{opacity:1}}}}",
                        css,
                    )
            self.assertEqual(css.count("@keyframes crawl"), 1)
            self.assertEqual(css.count("animation:crawl "), len(HOME))
            self.assertEqual(css.count("s linear -"), len(HOME))
            frames = re.findall(
                r"([\d.]+)%\{transform:translate\(([-\d.]+)px,([-\d.]+)px\)", css
            )
            points = [tuple(map(float, frame)) for frame in frames]
            self.assertEqual(points[0][0], 0)
            self.assertEqual(points[-1][0], 100)
            self.assertEqual(points[0][1:], points[-1][1:])
            duration = float(re.search(r"animation:crawl ([\d.]+)s", css)[1])
            for a, b in itertools.pairwise(points):
                self.assertGreater(b[0], a[0])
                self.assertAlmostEqual(
                    dist(a[1:], b[1:]),
                    (b[0] - a[0]) * duration * 145 / 100,
                    delta=0.001,
                )

    def test_github_levels_control_intensity_independently_of_count(self):
        days = dict.fromkeys(self.days, 1)
        for light in (False, True):
            previous = calendar_data(dict.fromkeys(days, 0), self.end, light)
            for level in LEVELS[1:]:
                cells = calendar_data(
                    days, self.end, light, levels=dict.fromkeys(days, level)
                )
                for old, new in zip(previous, cells, strict=True):

                    def brightness(cell):
                        r, g, b = bytes.fromhex(cell[-1][1:])
                        return 0.2126 * r + 0.7152 * g + 0.0722 * b

                    difference = brightness(new) - brightness(old)
                    self.assertGreater(-difference if light else difference, 12)
                previous = cells
        for bad in ("NONE", "UNKNOWN", None):
            with self.assertRaises(ValueError):
                calendar_data(days, self.end, levels=dict.fromkeys(days, bad))

    def test_degenerate_cases(self):
        for n in (0, 1, 10**6):
            daily = {k: n for k in self.days}
            doc = snake_svg(daily, self.end)
            ET.fromstring(doc)
            self.assertEqual("crawl" in doc, bool(n))
            self.assertEqual(doc.count('class="day '), 365 if n else 0)
        del self.days[self.end]
        with self.assertRaises(ValueError):
            snake_svg(self.days, self.end)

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
                    snake_svg(self.days, self.end, light=light, animate=False),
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

    def test_output_is_deterministic(self):
        self.assertEqual(
            snake_svg(self.days, self.end),
            snake_svg(dict(reversed(list(self.days.items()))), self.end),
        )
        self.assertEqual(
            weekly_svg(self.days, self.end, **self.data),
            weekly_svg(self.days, self.end, **self.data),
        )


if __name__ == "__main__":
    unittest.main()
