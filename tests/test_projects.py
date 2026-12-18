"""Check the curated links independently from the automatic inventory."""

import re
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import projects
import refresh

MD = (ROOT / "README.md").read_text()
SECTION = MD.split(">Selected Projects</h2>")[1].split("<details>")[0]
EXPECTED = [
    ("abdulhafeef/spendwise-ai", "SpendWise AI"),
    ("abdulhafeef/built-it", "Built-It"),
    ("abdulhafeef/digital-seva-website", "Digital Seva"),
    ("mshareef-git/Osmium", "Osmium"),
    ("abdulhafeef/omarchy-tsukiyo-theme", "Tsukiyo"),
    ("abdulhafeef/omarchy-milky-way-theme", "Milky Way"),
]


class Badges(unittest.TestCase):
    def test_links_and_alt(self):
        anchors = re.findall(
            r'<a href="https://github.com/([^"]+)"><picture>(.*?)</picture></a>',
            SECTION,
            re.DOTALL,
        )
        self.assertEqual(len(anchors), 6)
        for (repo, picture), (expected, title) in zip(anchors, EXPECTED):
            self.assertEqual(repo, expected)
            self.assertEqual(re.findall('alt="([^"]+)"', picture), [title])
            self.assertEqual(picture.count("<img "), 1)
            self.assertEqual(picture.count("<source "), 3)

    def test_sources_and_graphics(self):
        files, links = projects.generate()
        self.assertIn(links, SECTION)
        self.assertEqual(len(files), 24)
        self.assertCountEqual(
            re.findall(r'(?:src|srcset)="([^"]+)"', SECTION), files.keys()
        )
        for name, svg in files.items():
            self.assertEqual((ROOT / name).read_text(), svg)
            refresh.validate(svg)
            root = ET.fromstring(svg)
            self.assertEqual(
                root.get("viewBox"), "0 0 148 44" if "-small-" in name else "0 0 216 50"
            )
            self.assertIsNotNone(root.find("{*}path"))
            self.assertEqual(root.findtext("{*}title"), root.findtext("{*}text"))

    def test_discovery_preserves_curated_content(self):
        inventory = {
            name.split("/")[1]: {"fork": False, "archived": False}
            for name, _ in EXPECTED
        }
        inventory["another"] = {"fork": True, "archived": False}
        changed = refresh.repository_list(MD, inventory)
        before, after = changed.split("<!--START_SECTION:repositories-->")
        extra, tail = after.split("<!--END_SECTION:repositories-->")
        self.assertTrue(MD.startswith(before) and MD.endswith(tail))
        self.assertIn("Project notes, demos and contributions", before)
        self.assertIn("mshareef-git/Osmium/pull/3", before)
        self.assertIn("Public forks** · [another]", extra)
        self.assertNotIn("spendwise-ai", extra)
