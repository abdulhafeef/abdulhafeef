"""Offline geometry, presentation and data consistency regressions."""

import re
import sys
import unittest
from datetime import date, timedelta
from itertools import pairwise
from math import hypot, log1p, pi, sqrt
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import refresh
import render
import spectrum
import typing_svg
from calendar_art import stats_svg
from test_profile import ROOT, fixture

START = date(2023, 12, 29)


def calendar(n=365):
    return {START + timedelta(days=i): i % 13 for i in range(n)}


class ProjectionTests(unittest.TestCase):
    def cells(self, days):
        blocks, _css = spectrum.terrain(days, max(days))
        root = ET.fromstring("<svg>" + blocks + "</svg>")
        for week, g in enumerate(root.findall("g")):
            x, y = map(float, g.get("transform")[10:-1].split())
            self.assertAlmostEqual(x, 101 + 16.4 * week)
            self.assertAlmostEqual(y, 104 + 4.56 * week)
            for tile in g.findall("use"):
                day, count = tile.findtext("title").split(" · ")
                row = (date.fromisoformat(day).weekday() + 1) % 7
                height = int(tile.get("href")[2:])
                self.assertEqual(tile.get("x"), f"{-11.8 * row:.1f}")
                self.assertEqual(int(tile.get("y")), 10 * row - height)
                yield week, row, x - 11.8 * row, y + 10 * row, height, int(count)

    def test_chronology_depth_and_totals(self):
        days = calendar()
        cells = list(self.cells(days))
        self.assertEqual([c[-1] for c in cells], list(days.values()))
        self.assertEqual(len({(x, y) for _, _, x, y, _, _ in cells}), 365)
        self.assertEqual(
            [(w, r) for w, r, *_ in cells], [divmod(5 + i, 7) for i in range(365)]
        )
        self.assertEqual(sum(c[-1] for c in cells), sum(days.values()))

    def test_intensity(self):
        days = calendar()
        heights = [h for _, _, _, _, h, _ in self.cells(days)]
        self.assertEqual(
            heights[:13], [10 + round(78 * sqrt(n / 12)) for n in range(13)]
        )
        self.assertEqual({c[4] for c in self.cells(dict.fromkeys(days, 0))}, {10})

    def test_extreme_peaks_and_clearance(self):
        for i in (0, 7, 255, 260, 282, 305, 364):
            days = dict.fromkeys(calendar(), 0)
            days[list(days)[i]] = 10**12
            for _, _, x, y, h, n in self.cells(days):
                self.assertEqual(h, 88 if n else 10)
                self.assertTrue(0 < x - 10.4 < x + 14.7 < 1000)
                self.assertTrue(0 < y - h < y + 12.9 < 430)
                if x + 14.7 >= 720:
                    self.assertGreater(y - h, 172)
                if x - 10.4 <= 360:
                    self.assertLess(y + 12.9, 300)

    def test_fill_only(self):
        _, css = spectrum.terrain(calendar(), max(calendar()))
        self.assertEqual(css.count(" 12s "), 53)
        self.assertEqual(css.count("infinite"), 53)
        self.assertEqual(
            set(re.findall(r"([a-z-]+):", css)),
            {"animation", "fill", "prefers-reduced-motion"},
        )
        self.assertIn("prefers-reduced-motion:no-preference", css)


class GraphTests(unittest.TestCase):
    def test_radar(self):
        for counts in ([0] * 5, [101, 4, 2, 0, 8]):
            root = ET.fromstring(spectrum.radar(counts, 0, 0, True))
            for circle, n in zip(root.findall("circle"), counts, strict=True):
                radius = hypot(float(circle.get("cx")), float(circle.get("cy")))
                self.assertAlmostEqual(
                    radius, 62 * log1p(n) / log1p(max(1, *counts)), delta=0.01
                )
                self.assertTrue(circle.findtext("title").endswith(f" · {n}"))

    def test_angles(self):
        svg = spectrum.donut({"A": 100000, "B": 2500, "C": 1}, 0, 0, False)
        root = ET.fromstring("<svg>" + svg + "</svg>")
        arcs = root.findall("circle[@stroke-dasharray]")
        self.assertIn("Other", arcs[-1].findtext("title"))
        angle = 0
        for arc in arcs:
            self.assertAlmostEqual(
                float(arc.get("transform")[7:].split()[0]), angle - 90, places=5
            )
            sweep = float(arc.get("stroke-dasharray").split()[0])
            self.assertGreater(sweep, 0)
            angle += sweep * 360 / (2 * pi * 47)
        self.assertAlmostEqual(angle, 360, places=5)

    def test_week_aggregation(self):
        days = calendar()
        recent = spectrum.weekly_counts(days, max(days))
        self.assertEqual(len(recent), 13)
        self.assertEqual(
            sum(n for _, n in recent),
            sum(n for d, n in days.items() if d >= recent[0][0]),
        )
        for start, n in recent:
            self.assertEqual(start.weekday(), 6)
            self.assertEqual(
                n, sum(days.get(start + timedelta(days=k), 0) for k in range(7))
            )

    def test_baseline(self):
        for peak in (0, 1, 75, 10**9):
            days = dict.fromkeys(calendar(), 0)
            days[max(days)] = peak
            svg = ET.fromstring(
                spectrum.weekly_svg(
                    days, max(days), name="A", login="a", public_repos=1, owned_forks=0
                )
            )
            ticks = [int(t.text) for t in svg.findall("{*}text") if t.text.isdigit()]
            self.assertEqual(len(set(ticks)), 5)
            self.assertEqual(ticks[0], 0)
            self.assertGreaterEqual(ticks[-1], peak)
            for c in svg.findall("{*}circle"):
                y = float(c.get("cy"))
                self.assertTrue(72 <= y <= 176)
                self.assertEqual(y == 176, not peak or float(c.get("cx")) < 976)

    def test_no_overshoot(self):
        values = [0, 1, 6, 7, 0, 0, 99, 30, 2, 0, 1, 2, 3]
        path, ys = spectrum.line_path(values, 0, 99, 360, 99, 99)
        for (a, b), segment in zip(pairwise(ys), path.split("C")[1:], strict=True):
            _, c, _, d, _, y = map(float, segment.split())
            self.assertEqual(y, b)
            self.assertTrue(min(a, b) <= c <= max(a, b))
            self.assertTrue(min(a, b) <= d <= max(a, b))

    def test_shared_snapshot(self):
        s = fixture()
        s["days"] = calendar()
        files = render.render(s)
        for mode in ("light", "dark"):
            for layout in ("", "-mobile"):
                suffix = layout + "-" + mode + ".svg"
                stats = ET.fromstring(files["overview" + suffix])
                numbers = [
                    t.text
                    for t in stats.findall("{*}text")
                    if t.get("font-weight") == "750"
                ]
                self.assertEqual(
                    numbers,
                    [f"{n:,}" for n in [sum(s["days"].values()), *s["categories"][:3]]],
                )
                self.assertIn(
                    f"{sum(s['days'].values())} contributions",
                    files["landscape" + suffix],
                )
                self.assertIn("Last 13 weeks", files["weekly" + suffix])
                self.assertNotIn("Last 13 weeks", files["landscape" + suffix])
                for chart in ("weekly", "landscape"):
                    moving = files[chart + suffix]
                    still = files[chart + "-static" + suffix]
                    self.assertNotIn("animation:", still)
                    self.assertIn("animation:", moving)
                    self.assertEqual(
                        still.split("</style>")[1], moving.split("</style>")[1]
                    )

    def test_large_display(self):
        for n in [999999, 10**8, 10**11, 10**12]:
            s = fixture(n)
            for mobile in (True, False):
                svg = stats_svg(
                    sum(s["days"].values()),
                    *s["categories"][:3],
                    light=True,
                    mobile=mobile,
                )
                refresh.validate(svg)
                self.assertIn(f">{n:,}<", svg)
                self.assertIn(
                    render.compact(n), render.history(s, mobile, render.LIGHT)
                )
                self.assertEqual(svg.count(">Last 365 days<"), 1)

    def test_positions(self):
        for n in (0, 2, 5):
            s = fixture()
            s["languages"] = {str(i): 1 for i in range(n)}
            for mobile in (True, False):
                svg = ET.fromstring(render.history(s, mobile, render.DARK))
                height = int(svg.get("height"))
                for label in svg.findall("{*}text"):
                    self.assertTrue(15 <= int(label.get("y")) < height - 10)

    def test_deterministic_ids_and_privacy(self):
        s = fixture()
        files = render.render(s)
        s["private"] = "example-confidential-value"
        self.assertEqual(files, render.render(s))
        self.assertEqual(len(files), 28)
        for svg in files.values():
            refresh.validate(svg)
            self.assertNotIn("example-confidential-value", svg)
            self.assertNotIn("mailto:", svg)

    def test_project_row(self):
        row = (
            (ROOT / "README.md")
            .read_text()
            .split("Selected Projects</h2>")[1]
            .split("<details>")[0]
        )
        projects = re.findall(r"\]\(https://github.com/([^)]+)\)", row)
        self.assertEqual(
            projects,
            [
                "abdulhafeef/spendwise-ai",
                "abdulhafeef/built-it",
                "abdulhafeef/digital-seva-website",
                "mshareef-git/Osmium",
                "abdulhafeef/omarchy-tsukiyo-theme",
                "abdulhafeef/omarchy-milky-way-theme",
            ],
        )

    def test_cursor_geometry(self):
        for line in typing_svg.LINES:
            duration, idle, edges, visible = typing_svg.timeline(line)
            self.assertEqual(edges[0][1:], edges[-1][1:])
            self.assertTrue(all(a[0] < b[0] for a, b in pairwise(edges)))
            self.assertEqual(max(x for _, x in visible), len(line) * typing_svg.CELL)
            self.assertTrue(
                all(x + w + (520 - 12 * len(line)) / 2 <= 520 for _, x, w in edges)
            )
            self.assertGreater(duration - idle, typing_svg.HOLD)
            self.assertEqual(visible[-1][1], 0)
