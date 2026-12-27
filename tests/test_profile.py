import itertools
import re
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import activity
import collect
import refresh
import render
import typing_svg

D = date(2024, 2, 29)


def fixture(n=1):
    days = {D + collect.DAY * i: n for i in range(365)}
    return {
        "days": days,
        "categories": [n, 0, 0, 0, int(bool(n))],
        "joined": D,
        "public": 2,
        "originals": 1,
        "year": n,
        "lifetime": n * 365,
        "commits": n,
        "streaks": (0, 2),
        "stars": n,
        "forks": 0,
        "sizes": {"C++": 10, "A&B": 2},
        "languages": {"C++": 1},
    }


def collection():
    return {
        "totalCommitContributions": 2,
        "totalPullRequestContributions": 0,
        "totalIssueContributions": 1,
        "totalPullRequestReviewContributions": 0,
        "totalRepositoriesWithContributedCommits": 1,
        "restrictedContributionsCount": 4,
        "commitContributionsByRepository": [{"repository": {"isPrivate": False}}],
        "contributionCalendar": {
            "totalContributions": 7,
            "weeks": [{"contributionDays": [{"date": str(D), "contributionCount": 7}]}],
        },
    }


class Data(unittest.TestCase):
    def test_leap_and_years(self):
        intervals = list(collect.windows(date(2023, 6, 2), date(2025, 1, 1)))
        self.assertTrue(all((b - a).days < 365 for a, b in intervals))
        self.assertTrue(
            all(
                b + collect.DAY == c for (_, b), (c, _) in itertools.pairwise(intervals)
            )
        )
        self.assertEqual(
            sum((b - a).days + 1 for a, b in intervals),
            (date(2025, 1, 1) - date(2023, 6, 2)).days + 1,
        )
        self.assertEqual(sum(a <= D <= b for a, b in intervals), 1)

    def test_restricted_is_not_commits(self):
        days, c = collect.normalize(collection(), D, D)
        self.assertEqual((sum(days.values()), c), (7, [2, 0, 1, 0, 1]))

    def test_private_guard(self):
        c = collection()
        c["commitContributionsByRepository"][0]["repository"]["isPrivate"] = True
        with self.assertRaises(ValueError):
            collect.normalize(c, D, D)

    def test_padded_future_day(self):
        c = collection()
        c["contributionCalendar"]["weeks"][0]["contributionDays"].append(
            {"date": str(D + collect.DAY), "contributionCount": 800}
        )
        self.assertEqual(collect.normalize(c, D, D)[0], {D: 7})

    def test_missing_day(self):
        with self.assertRaises(ValueError):
            collect.normalize(collection(), D, D + collect.DAY)

    def test_calendar_total(self):
        c = collection()
        c["contributionCalendar"]["totalContributions"] = 8
        with self.assertRaises(ValueError):
            collect.normalize(c, D, D)

    def test_invalid_count(self):
        for n in (-1, None, False, 1.2, "0"):
            with self.assertRaises(ValueError):
                collect.number(n)

    def test_streaks(self):
        for days, answer in [
            ([], (0, 0)),
            ([1, 2, 0], (2, 2)),
            ([3, 1, 0, 0], (0, 2)),
            ([0, 1, 0, 2, 3], (2, 2)),
        ]:
            self.assertEqual(collect.streaks(days), answer)

    def test_pages(self):
        with patch("collect.api", side_effect=[list(range(100)), [100]]) as api:
            self.assertEqual(list(collect.pages("path?q=1")), list(range(101)))
            api.assert_called_with("path?q=1&per_page=100&page=2")

    def test_forks_stars_languages(self):
        r = {
            "owner": {"login": collect.USER},
            "private": False,
            "fork": False,
            "stargazers_count": 3,
            "forks_count": 1,
            "language": "C",
        }
        rows = [
            dict(r, name="a"),
            dict(r, name="b", fork=True),
            dict(r, name=collect.USER),
        ]
        with (
            patch("collect.pages", return_value=rows),
            patch("collect.api", return_value={"C": 24}) as api,
        ):
            result = collect.repositories(3)
            self.assertEqual(
                result,
                {
                    "public": 3,
                    "originals": 2,
                    "stars": 9,
                    "forks": 2,
                    "languages": {"C": 1},
                    "sizes": {"C": 24},
                },
            )
            api.assert_called_once()

    def test_missing_repo(self):
        with patch("collect.pages", return_value=[]), self.assertRaises(ValueError):
            collect.repositories(1)

    @patch("collect.time.sleep")
    def test_rate_limit(self, sleep):
        with patch(
            "collect.subprocess.run",
            return_value=subprocess.CompletedProcess([], 1, b"", b"HTTP 429"),
        ) as run:
            with self.assertRaises(RuntimeError):
                collect.api("test")
            run.assert_called_once()

    @patch("collect.time.sleep")
    def test_timeout(self, sleep):
        with patch(
            "collect.subprocess.run", side_effect=subprocess.TimeoutExpired([], 35)
        ) as run:
            with self.assertRaises(RuntimeError):
                collect.api("test")
            self.assertEqual(run.call_count, 3)

    def test_graphql_partial_errors(self):
        with (
            patch(
                "collect.subprocess.run",
                return_value=subprocess.CompletedProcess(
                    [], 0, b'{"errors":[{}],"data":{}}'
                ),
            ),
            self.assertRaises(ValueError),
        ):
            collect.api("graphql")

    def test_no_auth(self):
        with (
            patch.dict("os.environ", {}, clear=True),
            patch(
                "collect.subprocess.run",
                return_value=subprocess.CompletedProcess([], 1, b"", b"HTTP 401"),
            ),
            self.assertRaises(RuntimeError),
        ):
            collect.api("test")


class Output(unittest.TestCase):
    def test_light_skills_survive_github_srcset_parsing(self):
        md = (ROOT / "README.md").read_text()
        # GitHub splits srcset on literal commas, even inside query strings.
        dark = re.search(r'src="(https://skillicons[.]dev/[^"]+)"', md)[1]
        light = dark.replace(",", "%2C") + "&theme=light"
        self.assertIn(f'srcset="{light}"', md)

    def test_summary(self):
        value = activity.summary("[bad](javascript:x) <b> @test | **hi**")
        self.assertNotIn("<", value)
        self.assertNotIn("](", value)
        self.assertIn(r"\@", value)

    def test_sensitive_title(self):
        for title in (
            "contact test@example.org",
            "visit https://example.org",
            "a" * 40,
        ):
            self.assertFalse(activity.summary(title))

    def test_duplicate_and_private(self):
        def event(action, public=True, n=2):
            return {
                "public": public,
                "repo": {"name": "a/b"},
                "type": "PullRequestEvent",
                "payload": {
                    "action": action,
                    "number": n,
                    "pull_request": {"title": "New feature"},
                },
            }

        lines = activity.activity(
            [
                event("opened"),
                event("merged"),
                event("labeled"),
                event("merged", False, 3),
            ]
        )
        self.assertEqual(
            lines, ["Merged [b PR #2](https://github.com/a/b/pull/2) · New feature"]
        )

    def test_markers(self):
        original = "x\n" + activity.START + "\nold\n" + activity.END + "\ny"
        self.assertEqual(activity.replace(original, []), original)
        self.assertEqual(
            activity.replace(original, ["ok"]), original.replace("old", "1. ok")
        )
        for bad in [original * 2, "", activity.END + activity.START]:
            with self.assertRaises(ValueError):
                activity.replace(bad, [])

    def test_invalid_does_not_replace(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = activity.START + "\nprevious\n" + activity.END
            (root / "README.md").write_text(old)
            with (
                patch(
                    "refresh.render",
                    return_value={
                        "a.svg": render.card(44, "<title>A</title>", render.DARK),
                        "b.svg": "bad",
                    },
                ),
                self.assertRaises(refresh.ET.ParseError),
            ):
                refresh.refresh(fixture(), ["new"], root)
            self.assertEqual((root / "README.md").read_text(), old)
            self.assertFalse((root / "assets").exists())

    def test_idempotent(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(activity.START + activity.END)

            def snapshot():
                refresh.refresh(fixture(), ["ok"], root)
                return {
                    p: (p.read_bytes(), p.stat().st_mtime_ns)
                    for p in root.rglob("*")
                    if p.is_file()
                }

            self.assertEqual(snapshot(), snapshot())

    def test_svg_ids(self):
        for data in (
            '<g id="a"/><g id="a"/>',
            '<use href="#missing"/>',
            "<script/>",
            "<image/>",
            "<style>@import 'external.css'</style>",
            '<g fill="url(https://example.org)"/>',
        ):
            with self.assertRaises(ValueError):
                refresh.validate(render.card(12, data, render.LIGHT))

    def test_readme(self):
        md = (ROOT / "README.md").read_text()
        activity.replace(md, [])
        paths = re.findall(r'(?:src|srcset)="(assets/[^"]+)"', md)
        self.assertEqual(len(paths), 69)
        self.assertEqual(sum(p.endswith("#still") for p in paths), 1)
        self.assertEqual(sum("-static" in p for p in paths), 8)
        self.assertEqual(
            {p.name for p in (ROOT / "assets/generated").iterdir()},
            set(render.render(fixture())),
        )
        paths = [p.split("#")[0] for p in paths]
        self.assertEqual(
            {p for p in paths if p.startswith("assets/generated/")},
            {"assets/generated/" + name for name in render.render(fixture())},
        )
        for path in paths:
            if path.endswith(".svg"):
                refresh.validate((ROOT / path).read_text(), fit="-fit-" in path)
        self.assertEqual((ROOT / "assets/typing.svg").read_text(), typing_svg.typing())

    def test_typing_colours(self):
        svg = typing_svg.typing()
        light, dark = svg.split("@media(prefers-color-scheme:dark)")
        self.assertIn("svg{color:#006E5B}", light)
        self.assertIn(".block{fill:#955000}", light)
        self.assertIn("svg{color:#6EE1BD}.block{fill:#FFCA60}", dark)

    def test_header_and_heading_sources(self):
        md = (ROOT / "README.md").read_text()
        self.assertIn(
            '<img src="assets/header.png" width="100%" alt="Abdul Hafeef — Computational Intelligence &amp; Statistical Learning">',
            md,
        )
        self.assertIn(
            'media="(prefers-color-scheme: light)" srcset="assets/header-light.png"', md
        )
        light = (ROOT / "assets/header-light.png").read_bytes()
        refresh.validate_header(light, light=True)
        self.assertEqual(int.from_bytes(light[16:20]), 3 * int.from_bytes(light[20:24]))
        with self.assertRaises(ValueError):
            refresh.validate_header(light)
        self.assertNotIn("header.svg", md)
        data = (ROOT / "assets/header.png").read_bytes()
        refresh.validate_header(data)
        self.assertEqual(int.from_bytes(data[16:20]), 3 * int.from_bytes(data[20:24]))
        with self.assertRaises(ValueError):
            refresh.validate_header(data[:-1])
        self.assertEqual(typing_svg.LINES[0], "What if the outlier is the clue?")
        self.assertNotIn("Student", typing_svg.typing())
        for key, slug, title in [
            ("stats", "contributions--stats", "Contributions &amp; Stats"),
            ("activity", "github-activity", "GitHub Activity"),
        ]:
            block = md.split(f'<a name="{slug}"></a>')[1].split("</h2>")[0]
            self.assertIn(f'{key}-title-light.svg" alt="{title}"', block)
            self.assertIn(f'{key}-title-dark.svg"', block)

    def test_dimensions(self):
        with self.assertRaises(ValueError):
            refresh.validate(
                render.card(34, "<title>A</title>", render.LIGHT).replace(
                    'height="34"', 'height="0"'
                )
            )

    def test_empty_and_large(self):
        for n in [0, 123456789]:
            s = fixture(n)
            s["sizes"] = {}
            for svg in render.render(s).values():
                refresh.validate(svg)
                self.assertNotIn("NaN", svg)

    def test_languages(self):
        shares = render.shares({"A": 900, "B": 99, "C": 1})
        self.assertAlmostEqual(sum(v for _, _, v in shares), 1)
        self.assertEqual(shares[-1], ("Other", 1, 0.001))
        self.assertEqual(render.shares({}), [])
        self.assertIn("A&amp;B", render.render(fixture())["landscape-dark.svg"])

    def test_cells(self):
        s = fixture()
        s["days"][D] = 0
        svg = render.render(s)["landscape-light.svg"]
        self.assertEqual(svg.count('href="#b'), 365)
        self.assertEqual(svg.count('href="#b88"'), 364)
        self.assertIn("364 contributions", svg)

    def test_workflow_targets(self):
        for name, branch in [("profile", "main"), ("snake", "output")]:
            workflow = (ROOT / f".github/workflows/{name}.yml").read_text()
            self.assertIn("HEAD:" + branch, workflow)
            self.assertIn("github.ref == 'refs/heads/main'", workflow)
            # Pushes may only refresh the corresponding generator on main.
            allowed = [f".github/workflows/{name}.yml"]
            if name == "profile":
                allowed.extend(
                    f"scripts/{module}.py"
                    for module in (
                        "activity",
                        "calendar_art",
                        "collect",
                        "refresh",
                        "render",
                        "spectrum",
                    )
                )
            else:
                allowed.extend(
                    f"scripts/{module}.py"
                    for module in ("calendar_art", "collect", "refresh", "snake", "snk")
                )
            self.assertEqual(workflow.count("  push:"), 1)
            self.assertEqual(
                workflow.split("  push:\n")[1].split("\n\n")[0].splitlines(),
                [
                    "    branches: [main]",
                    "    paths:",
                    *[f"      - {path}" for path in allowed],
                ],
            )
            for bad in ["--force", "pull_request", "secrets.GH_TOKEN"]:
                self.assertNotIn(bad, workflow)
            for action in re.findall(r"uses: (\S+)", workflow):
                self.assertRegex(action, "@[0-9a-f]{40}$")
