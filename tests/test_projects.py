"""Check the curated links independently from the automatic inventory."""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import refresh

MD = (ROOT / "README.md").read_text()
SECTION = MD.split('alt="Projects"')[1].split("<details>")[0]
EXPECTED = [
    ("abdulhafeef/spendwise-ai", "SpendWise AI"),
    ("abdulhafeef/built-it", "Built-It"),
    ("abdulhafeef/digital-seva", "Digital Seva"),
    ("mshareef-git/Osmium", "Osmium"),
    ("abdulhafeef/omarchy-tsukiyo-theme", "Tsukiyo 月夜"),
]


class Projects(unittest.TestCase):
    def test_independent_links(self):
        links = re.findall(
            r'<a href="https://github.com/([^"]+)"><picture>.*?<img alt="([^"]+)"[^>]*></picture></a>',
            SECTION,
        )
        self.assertEqual([(repo, alt.split(" — ")[0]) for repo, alt in links], EXPECTED)
        self.assertIn("meditation feature for our four-person project", links[3][1])
        self.assertNotIn("milky-way", MD.split("<!--START_SECTION:repositories-->")[0])
        self.assertEqual(SECTION.count("</picture></a>"), 5)
        self.assertIn('alt="Open source"', SECTION)

    def test_responsive_card_sources(self):
        cards = re.findall(r'<a href="[^"]+"><picture>(.*?)</picture></a>', SECTION)
        self.assertEqual(len(cards), 5)
        for index, card in enumerate(cards):
            self.assertNotIn("min-width", card)
            self.assertEqual(
                re.findall(r"max-width: (\d+)px", card),
                ["680", "680", "939", "939", "1239", "1239"],
            )
            for theme in ("light", "dark"):
                paths = re.findall(rf"assets/projects/[a-z-]+-{theme}\.svg", card)
                self.assertEqual(len(paths), 4)
                widths = (382, 184, 263) if index < 3 else (382, 278, 397)
                for path, variant, width in zip(
                    paths[1:], ("stack", "mid", "fit"), widths, strict=True
                ):
                    self.assertTrue(path.endswith(f"-{variant}-{theme}.svg"))
                    self.assertIn(f'width="{width}"', (ROOT / path).read_text())

    def test_footer(self):
        footer = MD.split("<!--END_SECTION:activity-->")[1]
        self.assertIn("One outlier can change the question.", footer)
        self.assertNotIn("assets/footer.svg", MD)
        self.assertLess(footer.index("assets/footer/"), footer.index("zyh3699"))
        for path in (ROOT / "assets/footer").glob("*.svg"):
            svg = path.read_text()
            if "still" in path.name:
                self.assertNotRegex(svg, r"@keyframes|animation|<animate")
            else:
                self.assertIn("@keyframes", svg)

    def test_notes(self):
        for link in (
            "https://spendwise-ai-iota.vercel.app",
            "https://digital-seva-website.pages.dev/",
            "https://github.com/mshareef-git/Osmium/pull/3",
            "https://github.com/mshareef-git/Osmium/pull/4",
        ):
            self.assertIn(f"]({link})", MD)
        self.assertIn(
            "five guided meditations with separate voice and ambient audio controls", MD
        )

    def test_discovery_preserves_curated_content(self):
        inventory = {
            name.split("/")[1]: {"fork": False, "archived": False}
            for name, _ in EXPECTED
        }
        inventory["omarchy-milky-way-theme"] = {"fork": False, "archived": False}
        inventory["another"] = {"fork": True, "archived": False}
        changed = refresh.repository_list(MD, inventory)
        before, after = changed.split("<!--START_SECTION:repositories-->")
        extra, tail = after.split("<!--END_SECTION:repositories-->")
        self.assertTrue(MD.startswith(before) and MD.endswith(tail))
        self.assertIn("Project notes, demos and contributions", before)
        self.assertIn("mshareef-git/Osmium/pull/3", before)
        self.assertIn("omarchy-milky-way-theme", extra)
        self.assertIn("Public forks** · [another]", extra)
        self.assertNotIn("spendwise-ai", extra)
        self.assertNotIn("digital-seva", extra)
        # Recent activity can independently link to the same project.
        showcase = "https://github.com/abdulhafeef/digital-seva"
        description = "Bilingual online application and travel services platform."
        self.assertIn(f'<a href="{showcase}"><picture>', before)
        self.assertIn(f'alt="Digital Seva — {description}"', before)
        self.assertIn(f"**[Digital Seva]({showcase})** · {description}", before)
        self.assertNotIn(f"{showcase}-website", before)
        for size in ("", "fit-"):
            for theme in ("light", "dark"):
                card = ROOT / f"assets/projects/seva-{size}{theme}.svg"
                for line in (
                    "Digital Seva",
                    "Bilingual online application",
                    "and travel services platform.",
                    "FULL STACK / WEB",
                ):
                    self.assertIn(f">{line}</text>", card.read_text())
