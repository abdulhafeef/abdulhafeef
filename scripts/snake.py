"""Collect the public calendar in the reader job and render only the output SVGs."""

import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from calendar_art import calendar_data, snake_svg
from collect import DAY, calendar
from refresh import validate, write
from snk import first_hits, route

PREFIX = "github-contribution-grid-snake"


def snapshot():
    end = datetime.now(UTC).date()
    days, levels = calendar(end - 364 * DAY, end, include_levels=True)
    return json.dumps(
        {d.isoformat(): [n, levels[d]] for d, n in days.items()}, separators=(",", ":")
    )


def validate_calendar(svg, days, end, light, animate, levels=None):
    """Check the actual tiles separately from the trail and collection bar."""
    root = validate(svg)
    cells = calendar_data(days, end, light, levels=levels)
    steps = first_hits(route(cells)) if animate else {}
    tiles, pieces = [], []
    for day_index, (x, y, day, count, base, pigment) in enumerate(cells):
        pos = (str(25 + 18 * x), str(8 + 18 * y))
        label = f"{day} · {count}"
        tiles.append((*pos, "", base, label))
        if count:
            step = steps[x, y] if animate else day_index
            tiles.append((*pos, f"day hit{step}", pigment, label))
            if animate:
                pieces.append((step, pigment))
    actual = [
        (
            r.get("x"),
            r.get("y"),
            r.get("class", ""),
            r.get("fill"),
            r.findtext("{*}title"),
        )
        for r in root.findall("{*}rect")
    ]
    if actual != tiles:
        raise ValueError("Calendar dates, counts or colours changed")
    bar = [
        (r.get("class"), r.get("fill"))
        for r in root.findall(".//{*}rect")
        if "bar" in r.get("class", "").split()
    ]
    if bar != [(f"bar piece{k}", c) for k, c in sorted(pieces)]:
        raise ValueError("Unexpected collection sequence")
    if ("@keyframes crawl" in svg) != bool(pieces) or (
        not animate and "@keyframes" in svg
    ):
        raise ValueError("Unexpected snake motion")


def publish(data, directory):
    records = {date.fromisoformat(k): v for k, v in json.loads(data).items()}
    days = {day: record[0] for day, record in records.items()}
    levels = {day: record[1] for day, record in records.items()}
    if len(days) != 365:
        raise ValueError("Expected 365 days")
    end = max(days)
    files = {}
    for light, theme in [(True, ""), (False, "-dark")]:
        for animate, suffix in [(True, ""), (False, "-static")]:
            path = directory / f"{PREFIX}{theme}{suffix}.svg"
            if path.is_symlink():
                raise ValueError("Unexpected output symlink")
            svg = snake_svg(days, end, light=light, animate=animate, levels=levels)
            validate_calendar(svg, days, end, light, animate, levels)
            files[path] = svg
    for path, svg in files.items():
        write(path, svg)
    for path, svg in files.items():
        if path.read_bytes() != svg.encode():
            raise ValueError(f"Failed to verify {path.name}")


if __name__ == "__main__":
    if sys.argv[1:] == ["collect"]:
        print(snapshot())
    elif len(sys.argv) == 3 and sys.argv[1] == "render":
        publish(sys.stdin.read(), Path(sys.argv[2]))
    else:
        sys.exit("Use collect or render DIRECTORY")
