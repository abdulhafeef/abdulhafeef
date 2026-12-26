"""Independent checks for the portable renderer. Run with python3 -B -m unittest."""

import sys
import unittest
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from spectrum import DAY, landscape_svg, weekly_counts, weekly_svg

NS = "{http://www.w3.org/2000/svg}"


class SpectrumTests(unittest.TestCase):
    def setUp(self):
        self.end = date(2026, 12, 25)
        self.days = {self.end - i * DAY: 0 for i in range(365)}
        self.opts = {"counts": (0, 0, 0, 0, 0), "languages": {}}

    def test_13_sundays_partial(self):
        for i in range(7):
            end = date(2024, 3, 3) + i * DAY
            days = {end - n * DAY: 1 for n in range(365)}
            weeks = weekly_counts(days, end)
            self.assertEqual(len(weeks), 13)
            self.assertEqual([n for _, n in weeks], [7] * 12 + [i + 1])
            self.assertTrue(all(day.weekday() == 6 for day, _ in weeks))

    def test_365_dates_including_leap_day(self):
        for i in range(7):
            end = date(2024, 3, 3) + i * DAY
            days = {end - n * DAY: n for n in range(365)}
            svg = ET.fromstring(landscape_svg(days, end, **self.opts))
            dates = [
                u.find(NS + "title").text.split(" · ")[0]
                for u in svg.iter(NS + "use")
                if u.get("href").startswith("#b")
            ]
            self.assertEqual(dates, sorted(d.isoformat() for d in days))

    def test_reject_invalid_data(self):
        for bad in (-1, True, None, 1.25, "5"):
            days = dict(self.days)
            days[self.end] = bad
            with self.assertRaises(ValueError):
                landscape_svg(days, self.end, **self.opts)
        self.days.pop(self.end - 250 * DAY)
        with self.assertRaises(ValueError):
            landscape_svg(self.days, self.end, **self.opts)

    def test_geometry_is_fixed(self):
        self.days[self.end] = 34
        self.days[self.end - DAY] = 1
        moving = landscape_svg(self.days, self.end, **self.opts)
        still = landscape_svg(self.days, self.end, **self.opts, animate=False)
        self.assertIn("prefers-reduced-motion", moving)
        self.assertNotIn("animation:", still)
        self.assertEqual(still.split("</style>")[1], moving.split("</style>")[1])
        self.assertIn('href="#b88"', moving)
        self.assertIn('href="#b10"', moving)
        self.assertNotIn("transform:", moving)

    def test_output(self):
        for light in (False, True):
            for mobile in (False, True):
                attrs = {"light": light, "mobile": mobile}
                land = landscape_svg(
                    self.days,
                    self.end,
                    **attrs,
                    counts=(109, 4, 2, 0, 8),
                    languages={"A&B": 1, "C": 3},
                )
                self.assertNotIn(" MB", land)
                self.assertIn("25.0%", land)
                self.assertIn("A&amp;B", land)
                self.assertNotIn("nan", land.casefold())
                ET.fromstring(land)
                w = weekly_svg(
                    self.days,
                    self.end,
                    **attrs,
                    name="<A&B>",
                    login="test",
                    public_repos=0,
                    owned_forks=0,
                )
                self.assertIn("&lt;A&amp;B&gt;", w)
                ET.fromstring(w)

    def test_no_artificial_peaks_on_zero_weeks(self):
        w = weekly_svg(
            self.days, self.end, name="A", login="a", public_repos=1, owned_forks=0
        )
        line = ET.fromstring(w).find(f"{NS}path[@stroke='url(#trace)']")
        self.assertEqual(line.get("d").count("176.00"), 37)


if __name__ == "__main__":
    unittest.main()
