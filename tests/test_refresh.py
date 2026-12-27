"""Offline regressions for the public repository index, events and SVG publishing."""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import activity
import collect
import refresh
import render
import snake
from test_profile import fixture

USER = collect.USER
README = (ROOT / "README.md").read_text()
SNAKE = (ROOT / ".github/workflows/snake.yml").read_text()


def event(repo, kind, day, **payload):
    return {
        "public": True,
        "repo": {"name": repo},
        "created_at": f"2026-05-{day:02}T00:00:00Z",
        "type": kind,
        "payload": payload,
    }


def push(repo, day, branch="trunk"):
    return event(repo, "PushEvent", day, ref="refs/heads/" + branch, head=f"{day:040x}")


def info(fork=False, archived=False):
    return {"fork": fork, "archived": archived, "id": 42, "default_branch": "trunk"}


def commit(title, who=USER):
    return {"author": {"login": who}, "commit": {"message": title}}


class ActivityTests(unittest.TestCase):
    def test_multiple_default_branches_and_maintenance(self):
        events = [
            push(USER + "/a", 2),
            push(USER + "/b", 4, "stable"),
            push(USER + "/b", 5),
            push(USER + "/a", 1),
        ]
        with patch(
            "activity.api",
            side_effect=[
                commit("docs: clarify setup"),
                commit("chore: refresh dependencies"),
            ],
        ) as api:
            lines = activity.activity(
                events, {"a": info(), "b": dict(info(), default_branch="stable")}
            )
        self.assertEqual(len(lines), 2)
        self.assertIn("clarify setup", lines[0])
        self.assertIn("refresh dependencies", lines[1])
        self.assertEqual(api.call_count, 2)

    def test_automation_and_duplicate_heads(self):
        repo = USER + "/a"
        events = [
            push(repo, 4),
            push(repo, 3),
            push(repo, 2),
            push(repo, 2),
            push(USER + "/" + USER, 6, "output"),
        ]
        with patch(
            "activity.api",
            side_effect=[
                commit("Refresh contribution charts and recent activity"),
                commit("foo", "ci[bot]"),
                commit("real work"),
            ],
        ):
            lines = activity.activity(events, {"a": info()})
        self.assertEqual(len(lines), 1)
        self.assertIn("real work", lines[0])

    def test_collaborator_merge_over_open(self):
        repo = "team/shared"
        pr = {"number": 17, "title": "Improve audio"}
        opened = event(repo, "PullRequestEvent", 1, action="opened", pull_request=pr)
        merged = event(repo, "PullRequestEvent", 4, action="merged", pull_request=pr)
        with patch(
            "activity.api",
            return_value={"full_name": repo, "private": False, "visibility": "public"},
        ):
            lines = activity.activity([opened, merged, merged], {})
        self.assertEqual(len(lines), 1)
        self.assertIn(
            "Merged [shared PR #17](https://github.com/team/shared/pull/17)", lines[0]
        )

    def test_contribution_feed_filters_private(self):
        repo = {
            "visibility": "PUBLIC",
            "nameWithOwner": "team/project",
            "isFork": False,
        }
        pr = {
            "number": 11,
            "title": "Guide",
            "createdAt": "2026-01-10",
            "mergedAt": "2026-02-01",
            "repository": repo,
        }
        hidden = dict(pr, repository=dict(repo, visibility="PRIVATE"), title="hidden")
        c = {
            k + "Contributions": {"nodes": []}
            for k in ("repository", "pullRequest", "issue", "pullRequestReview")
        }
        c["pullRequestContributions"]["nodes"] = [
            {"pullRequest": x} for x in (pr, hidden)
        ]
        with patch(
            "activity.api",
            return_value={"data": {"user": {"contributionsCollection": c}}},
        ):
            items = list(activity.contributions())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["created_at"], pr["mergedAt"])
        self.assertIn("Merged", activity.activity(items)[0])

    def test_releases_reviews_and_issues(self):
        repo = "team/app"
        events = [
            event(
                repo,
                "ReleaseEvent",
                1,
                action="published",
                release={"tag_name": "v1/rc"},
            ),
            event(
                repo,
                "PullRequestReviewEvent",
                3,
                action="submitted",
                review={"id": 18, "state": "approved"},
                pull_request={"number": 4},
            ),
            event(
                repo,
                "IssuesEvent",
                2,
                action="opened",
                issue={"number": 6, "title": "Bug"},
            ),
        ]
        lines = activity.activity(events)
        self.assertIn("/pull/4#pullrequestreview-18", lines[0])
        self.assertIn("/issues/6", lines[1])
        self.assertIn("/releases/tag/v1%2Frc", lines[2])

    def test_launch_grouping_and_new_project(self):
        repo = USER + "/new"
        events = [event(repo, "CreateEvent", 1, ref_type="repository"), push(repo, 1)]
        with patch("activity.api", return_value=commit("first")):
            self.assertEqual(
                activity.activity(events, {"new": info()}),
                [f"Created [new repository](https://github.com/{repo})"],
            )

    def test_stale_and_nonpublic_events(self):
        events = [
            dict(push("a/b", 2), public=False),
            push(USER + "/deleted", 3),
            push("team/old", 4),
        ]
        with patch("activity.api", return_value={"private": True}) as api:
            self.assertEqual(activity.activity(events, {}), [])
            api.assert_called_once_with("repos/team/old")

    def test_bounded_order_with_collaboration(self):
        events = [
            event(USER + "/busy", "IssuesEvent", n, action="opened", number=n)
            for n in range(3, 14)
        ]
        events.append(
            event("team/app", "PullRequestEvent", 2, action="merged", number=42)
        )
        lines = activity.activity(events)
        self.assertEqual(len(lines), 8)
        self.assertIn("issues/13", lines[0])
        self.assertIn("team/app/pull/42", lines[-1])


class InventoryTests(unittest.TestCase):
    def test_rename_archive_delete_and_deduplicate(self):
        data = {"new": info(), "sample": info(True), "built-it": info()}
        first = refresh.repository_list(README, data)
        self.assertEqual(first.count(f"]({('https://github.com/' + USER)}/new)"), 1)
        self.assertNotIn(
            "[built-it](https://github.com/" + USER + "/built-it) ·",
            first.split("<!--START_SECTION:repositories-->")[1].split(
                "<!--END_SECTION:repositories-->"
            )[0],
        )
        second = refresh.repository_list(first, {"renamed": info(archived=True)})
        self.assertNotIn("[new](", second)
        self.assertNotIn("[sample](", second)
        self.assertIn("renamed) (archived)", second)
        self.assertEqual(
            refresh.repository_list(second, {"renamed": info(archived=True)}), second
        )

    def test_public_pagination(self):
        rows = [
            {
                "name": f"r{i}",
                "private": False,
                "owner": {"login": USER},
                "fork": True,
                "stargazers_count": 1,
            }
            for i in range(102)
        ]
        with patch("collect.api", side_effect=[rows[:100], rows[100:]]) as api:
            self.assertEqual(collect.repositories(102)["stars"], 102)
        api.assert_called_with(f"users/{USER}/repos?type=owner&per_page=100&page=2")

    def test_private_or_incomplete_inventory(self):
        with (
            patch("collect.pages", return_value=[{"name": "test", "private": True}]),
            self.assertRaises(ValueError),
        ):
            collect.public_rows(1)

    def test_failed_page_no_partial_write(self):
        with (
            patch("collect.api", side_effect=[[{}] * 100, RuntimeError("timeout")]),
            self.assertRaises(RuntimeError),
        ):
            collect.public_rows(100)
        with self.assertRaises(ValueError):
            refresh.repository_list(
                README.replace("<!--END_SECTION:repositories-->", ""), {}
            )

    def test_missing_calendar_preserves_previous_graphs(self):
        with TemporaryDirectory() as d:
            path = Path(d)
            (path / "README.md").write_text(activity.START + activity.END)
            s = fixture()
            refresh.refresh(s, ["previous"], path)
            files = {f: f.read_bytes() for f in path.rglob("*") if f.is_file()}
            for day in (min(s["days"]), max(s["days"])):
                incomplete = dict(s["days"])
                del incomplete[day]
                with self.assertRaises(ValueError):
                    refresh.refresh({**s, "days": incomplete}, ["replacement"], path)
                self.assertEqual(
                    files, {f: f.read_bytes() for f in path.rglob("*") if f.is_file()}
                )

    def test_deterministic_refresh_and_placement(self):
        s = fixture()
        s["inventory"] = {"example": info()}
        with TemporaryDirectory() as d:
            path = Path(d)
            manual = "Handwritten intro\n" + README + "\nHandwritten note"
            (path / "README.md").write_text(manual)
            shutil.copytree(ROOT / "assets", path / "assets")

            def run():
                refresh.refresh(s, ["real link"], path)
                return {f: f.read_bytes() for f in path.rglob("*") if f.is_file()}

            a = run()
            self.assertEqual(a, run())
            updated = (path / "README.md").read_text()
            self.assertTrue(updated.startswith("Handwritten intro"))
            self.assertTrue(updated.endswith("Handwritten note"))
            self.assertIn("[example](https://github.com/abdulhafeef/example)", updated)
            self.assertIn("1. real link", updated)
            self.assertEqual(
                updated.split("<!--END_SECTION:repositories-->")[1].split(
                    activity.START
                )[0],
                README.split("<!--END_SECTION:repositories-->")[1].split(
                    activity.START
                )[0],
            )


class VisualTests(unittest.TestCase):
    def test_snake_order_and_sources(self):
        blocks = [
            s
            for s in re.findall(r"<picture>.*?</picture>", README, re.DOTALL)
            if "grid-snake" in s
        ]
        self.assertEqual(len(blocks), 1)
        pos = README.index(blocks[0])
        self.assertLess(
            README.index("</details>", README.index("Contributions &amp; Stats")), pos
        )
        self.assertLess(pos, README.index('alt="GitHub Activity"'))
        self.assertEqual(
            README[:pos].count("<details>"), README[:pos].count("</details>")
        )
        prefix = (
            f"https://raw.githubusercontent.com/{USER}/{USER}/output/{snake.PREFIX}"
        )
        self.assertEqual(
            re.findall(r'(?:src|srcset)="([^"]+)"', blocks[0]),
            [prefix + s + ".svg" for s in ("-dark-static", "-static", "-dark", "")],
        )
        self.assertEqual(blocks[0].count("prefers-reduced-motion: reduce"), 2)

    def test_empty_donut_center(self):
        for name, svg in render.render(fixture()).items():
            if not name.startswith("landscape"):
                continue
            elements = ET.fromstring(svg)
            self.assertNotRegex(svg.lower(), r"\b(?:mb|bytes?)\b")
            arcs = [c for c in elements.findall(".//{*}circle") if c.get("r") == "47"]
            self.assertEqual(len(arcs), 2)
            for c in arcs:
                self.assertEqual(c.get("fill"), "none")
                x, y = float(c.get("cx")), float(c.get("cy"))
                group = next(g for g in elements.iter() if c in g)
                for t in group.findall("{*}text"):
                    self.assertFalse(
                        abs(float(t.get("x")) - x) < 47
                        and abs(float(t.get("y")) - y) < 47
                    )

    def test_workflow_asset_allowlist(self):
        workflow = (ROOT / ".github/workflows/profile.yml").read_text()
        patterns = [
            line.strip().removesuffix("\\").strip()
            for line in workflow.splitlines()
            if line.strip().startswith("assets/generated/")
        ]
        for pattern in patterns:
            self.assertRegex(pattern, r"^assets/generated/[a-z{},.-]+\.svg$")
        names = subprocess.check_output(
            ["bash", "-c", "printf '%s\n' " + " ".join(patterns)], text=True
        ).splitlines()
        self.assertCountEqual(
            names, ["assets/generated/" + f for f in render.render(fixture())]
        )

    def test_staggered_schedules(self):
        for name, minute in [("profile", 17), ("snake", 37)]:
            yaml = (ROOT / f".github/workflows/{name}.yml").read_text()
            self.assertIn(f"cron: '{minute} */2 * * *'", yaml)
            self.assertIn("workflow_dispatch:", yaml)
            self.assertIn("cancel-in-progress: false", yaml)

    def test_output_branch(self):
        self.assertNotIn("Platane", SNAKE)
        self.assertIn("scripts/snake.py collect", SNAKE)
        self.assertIn("source/scripts/snake.py render output", SNAKE)
        self.assertIn(
            "git add -- github-contribution-grid-snake{,-dark}{,-static}.svg", SNAKE
        )
        days = fixture()["days"]
        levels = dict.fromkeys(days, "FIRST_QUARTILE")
        with patch("snake.calendar", return_value=(days, levels)):
            data = snake.snapshot()
        with TemporaryDirectory() as d:
            directory = Path(d)
            (directory / "ocean.gif").write_bytes(b"keep")
            snake.publish(data, directory)
            before = {p.name: p.read_bytes() for p in directory.iterdir()}
            self.assertEqual(before["ocean.gif"], b"keep")
            self.assertEqual(
                set(before) - {"ocean.gif"},
                set(re.findall(r'output/([^"]+\.svg)', README)),
            )
            for name, svg in before.items():
                if name.endswith(".svg"):
                    snake.validate_calendar(
                        svg.decode(),
                        days,
                        max(days),
                        "-dark" not in name,
                        "-static" not in name,
                        levels,
                    )
            bad = json.loads(data)
            bad.pop(min(bad))
            with self.assertRaises(ValueError):
                snake.publish(json.dumps(bad), directory)
            with (
                patch("snake.snake_svg", return_value="<svg/>"),
                self.assertRaises(ValueError),
            ):
                snake.publish(data, directory)
            self.assertEqual(
                before, {p.name: p.read_bytes() for p in directory.iterdir()}
            )

    def test_svg_palette_gate(self):
        days = dict.fromkeys(fixture()["days"], 0)
        end = max(days)
        for n in range(9):
            days[end - n * collect.DAY] = 1
        for light in (True, False):
            for animate in (True, False):
                svg = snake.snake_svg(days, end, light=light, animate=animate)
                snake.validate_calendar(svg, days, end, light, animate)
                for kind in ["day", "base"] + (["bar"] if animate else []):
                    for color in ("#629df8", "#39d353"):
                        root = ET.fromstring(svg)
                        for r in root.findall(".//{*}rect"):
                            if (
                                kind == "base"
                                and r.get("width") == "14"
                                and not r.get("class")
                            ) or r.get("class", "").startswith(kind + " "):
                                r.set("fill", color)
                        with self.assertRaises(ValueError):
                            snake.validate_calendar(
                                ET.tostring(root, encoding="unicode"),
                                days,
                                end,
                                light,
                                animate,
                            )
