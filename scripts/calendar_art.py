"""GitHub README statistics and calendar. No network, account or fixture dependencies."""

from __future__ import annotations

DARK = ("#bd94ff", "#39d6ef", "#ffd458", "#ff7973")
LIGHT = ("#7841c6", "#007993", "#995305", "#c9324c")


def counts_ok(numbers):
    if any(type(n) is not int or n < 0 for n in numbers):
        raise ValueError("Provide complete nonnegative integer counts.")


def stats_svg(
    total, visible_commits, pull_requests, issues, *, light=False, mobile=False
):
    """Use the existing independently measured totals. No assumptions about their sum."""
    values = (total, visible_commits, pull_requests, issues)
    counts_ok(values)
    labels = ("Contributions", "Visible commits", "Pull requests", "Issues")
    text, muted = ("#202c40", "#505e72") if light else ("#e8edf5", "#a5b4c6")
    width, height = (560, 265) if mobile else (1000, 134)
    palette = LIGHT if light else DARK
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="summary" '
            'font-family="Inter,Segoe UI,Arial,sans-serif" text-anchor="middle">'
        ),
        '<title id="summary">Last 365 days · '
        + " · ".join(f"{n:,} {label}" for n, label in zip(values, labels))
        + "</title>",
        (
            f'<text x="{width // 2}" y="22" font-size="{20 if mobile else 16}" '
            f'fill="{muted}">Last 365 days</text>'
        ),
    ]
    for i, (value, label, color) in enumerate(zip(values, labels, palette)):
        x = 140 + 280 * (i % 2) if mobile else 125 + 250 * i
        y = 84 + 113 * (i // 2) if mobile else 78
        size = min(46 if mobile else 43, int(310 / len(f"{value:,}")))
        parts.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="750">{value:,}</text>'
        )
        parts.append(
            f'<text x="{x}" y="{y + 32}" fill="{text}" '
            f'font-size="{23 if mobile else 19}" font-weight="550">{label}</text>'
        )
    return "".join(parts) + "</svg>\n"
