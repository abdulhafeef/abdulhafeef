"""Offline geometry, presentation and data consistency regressions."""

import re
import sys
import unittest
from datetime import date, timedelta
from itertools import pairwise
from math import log1p
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import refresh
import render
import terrain
import typing_svg
from test_profile import ROOT, fixture

P = terrain.Projection()
START = date(2023, 12, 29)


def calendar(n=365):
    return {START + timedelta(days=i): i % 13 for i in range(n)}


class ProjectionTests(unittest.TestCase):
    def test_vectors(self):
        x, y = P.project(4, 3)
        self.assertAlmostEqual(x, 4 * P.dx - 3 * P.across)
        self.assertAlmostEqual(y, 4 * P.dy + 3 * P.down)
        self.assertEqual(len(set(P.corners())), 4)

    def test_partial_weeks(self):
        days = calendar(11)
        cells = terrain.tiles(days, P)
        self.assertEqual(
            sorted((t.week, t.row) for t in cells),
            [(0, 5), (0, 6)] + [(1, i) for i in range(7)] + [(2, 0), (2, 1)],
        )

    def test_chronology_and_totals(self):
        days = calendar()
        cells = terrain.tiles(days, P)
        self.assertEqual(sum(t.count for t in cells), sum(days.values()))
        self.assertEqual(
            [t.count for t in sorted(cells, key=lambda t: (t.week, t.row))],
            list(days.values()),
        )
        self.assertEqual(len({(t.x, t.y) for t in cells}), 365)

    def test_depth(self):
        order = {(t.week, t.row): i for i, t in enumerate(terrain.tiles(calendar(), P))}
        for (w, r), i in order.items():
            self.assertLess(order.get((w - 1, r), -1), i)
            self.assertLess(order.get((w, r - 1), -1), i)

    def test_intensity(self):
        samples = [terrain.intensity(n, 1000, P.peak) for n in range(1001)]
        self.assertEqual(samples[0], (terrain.BASE, 0))
        self.assertEqual(samples[-1], (terrain.BASE + P.peak, 6))
        self.assertTrue(all(a < c and b <= d for (a, b), (c, d) in pairwise(samples)))

    def test_zero(self):
        empty = dict.fromkeys(calendar(), 0)
        svg = terrain.terrain(empty, True, (0, 0, 390, 185), P)
        self.assertEqual(svg.count('href="#base"'), 365)
        self.assertNotIn('class="rise"', svg)

    def test_bounds_extreme_days(self):
        for i in (0, 7, 255, 364):
            days = dict.fromkeys(calendar(), 0)
            days[list(days)[i]] = 10**12
            cells = terrain.tiles(days, P)
            self.assertEqual(max(c.height for c in cells), terrain.BASE + P.peak)
            for box in [(24, 291, 952, 410), (12, 452, 376, 177)]:
                x, y, scale = terrain.fit(cells, P, box)
                left, top, w, h = box
                for c in cells:
                    for dx, dy in P.corners():
                        self.assertTrue(
                            left - 1e-6 <= x + (c.x + dx) * scale <= left + w + 1e-6
                        )
                        self.assertTrue(
                            top - 1e-6
                            <= y + (c.y + dy - c.height) * scale
                            <= y + (c.y + dy) * scale
                            <= top + h + 1e-6
                        )

    def test_radar_clearance(self):
        box = (24, 291, 952, 410)
        for peak in (2, 260, 282, 305, 364):
            days = calendar()
            days[list(days)[peak]] = 100000
            shift, extra = terrain.clearance(days, P, box)
            x, y, k = terrain.fit(terrain.tiles(days, P), P, box)
            for c in terrain.tiles(days, P):
                for dx, dy in P.corners():
                    if x + k * (c.x + dx) >= 705:
                        self.assertGreaterEqual(
                            y + shift + k * (c.y + dy - c.height), 489
                        )
                    if x + k * (c.x + dx) <= 386:
                        self.assertLessEqual(y + k * (c.y + dy), 508 + extra)

    def test_static_geometry(self):
        svg = terrain.terrain(calendar(), True, (0, 0, 900, 400), P)
        self.assertNotIn("scaleY", svg)
        self.assertIn("prefers-reduced-motion", svg)
        self.assertEqual(
            svg.count('href="#cap"'), sum(n > 0 for n in calendar().values())
        )
        for c in terrain.tiles(calendar(), P):
            if c.count:
                self.assertIn(f"translate(0 -{terrain.fmt(c.height)})", svg)
                for face in terrain.sides(P.corners(), c.height):
                    self.assertIn(f'd="{face}"', svg)


class GraphTests(unittest.TestCase):
    def test_radar(self):
        self.assertEqual(render.radar_values([0] * 5), [0] * 5)
        radii = render.radar_values([101, 4, 2, 0, 8])
        self.assertEqual(radii[3], 0)
        self.assertAlmostEqual(radii[1], log1p(4) / log1p(1000))
        self.assertTrue(all(0 <= r <= 1 for r in radii))

    def test_angles(self):
        arcs = list(render.segments({"A": 100000, "B": 2500, "C": 1}))
        self.assertEqual(arcs[-1][0], "Other")
        self.assertGreater(arcs[-1][2], 0)
        self.assertAlmostEqual(sum(a for _, _, a in arcs), 360)
        for (_, start, angle), (_, next_start, _) in pairwise(arcs):
            self.assertAlmostEqual(start + angle, next_start)

    def test_week_aggregation(self):
        days = calendar()
        recent = render.weeks(days)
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

    def test_partial_weeks(self):
        self.assertEqual(
            [n for d, n in render.weeks(dict.fromkeys(calendar(11), 1))], [2, 7, 2]
        )

    def test_baseline(self):
        for values in [[0] * 13, [0, 1, 10**9, 0], [1, 2, 9, 0]]:
            ticks, points = render.coordinates(values, 360)
            self.assertEqual(ticks[0], 0)
            self.assertGreaterEqual(ticks[-1], max(values))
            self.assertEqual(len(set(ticks)), 5)
            for v, (x, y) in zip(values, points):
                self.assertTrue(0 < x < 360 and 47 <= y <= 155)
                self.assertEqual(y == 155, v == 0)

    def test_no_overshoot(self):
        _, pts = render.coordinates([0, 1, 6, 7, 0, 0, 99, 30, 2, 0, 1, 2, 3], 360)
        for ((_, a), (_, b)), (_, c, _, d, _, _) in zip(
            pairwise(pts), render.curve(pts)
        ):
            # A Bezier curve stays inside the convex hull of its controls.
            self.assertTrue(min(a, b) <= c <= max(a, b))
            self.assertTrue(min(a, b) <= d <= max(a, b))

    def test_shared_snapshot(self):
        s = fixture()
        s["days"] = calendar()
        files = render.render(s)
        for mode in ("light", "dark"):
            for layout in ("", "-mobile"):
                suffix = layout + "-" + mode + ".svg"
                self.assertIn(
                    f">{sum(s['days'].values()):,}<", files["overview" + suffix]
                )
                self.assertIn(
                    f"{sum(s['days'].values())} contributions",
                    files["landscape" + suffix],
                )
                self.assertIn("Last 13 weeks", files["landscape" + suffix])

    def test_large_display(self):
        for n in [999999, 10**8, 10**11, 10**12]:
            s = fixture(n)
            for mobile in (True, False):
                svg = render.dashboard(s, mobile, render.LIGHT)
                refresh.validate(svg)
                self.assertIn(render.compact(n), svg)
                self.assertEqual(svg.count("Last 365 days"), 1)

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
        self.assertEqual(len(files), 12)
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
        projects = re.findall('href="https://github.com/([^"]+)"', row)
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
