"""GitHub README statistics and calendar. No network, account or fixture dependencies."""

from __future__ import annotations

from datetime import timedelta
from math import sqrt

DARK = ("#bd94ff", "#39d6ef", "#ffd458", "#ff7973")
LIGHT = ("#7841c6", "#007993", "#995305", "#c9324c")
BAND = (
    "#a774ff",
    "#866bff",
    "#537aff",
    "#388efd",
    "#12bcf5",
    "#12d6e6",
    "#24dab4",
    "#5ae985",
    "#b8e953",
    "#ffe755",
    "#ffb445",
    "#ff7654",
    "#ff4479",
)
ONE = timedelta(days=1)


def mix(a, b, part):
    def channel(s, i):
        return int(s[i : i + 2], 16)

    return "#" + "".join(
        f"{round(channel(a, i) * (1 - part) + channel(b, i) * part):02x}"
        for i in (1, 3, 5)
    )


def hue(fraction):
    z = max(0, min(1, fraction)) * (len(BAND) - 1)
    lo = min(int(z), len(BAND) - 2)
    return mix(BAND[lo], BAND[lo + 1], z - lo)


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


def calendar_data(daily, end, light=False):
    """Return (week, weekday, date, count, base, active) for each of 365 days."""
    start = end - 364 * ONE
    offset = (start.weekday() + 1) % 7
    dates = [start + i * ONE for i in range(365)]
    values = [daily.get(d) for d in dates]
    counts_ok(values)
    active = sum(v > 0 for v in values)
    peak = max(1, max(values))
    rank = 0
    cells = []
    for i, (d, n) in enumerate(zip(dates, values)):
        x, y = divmod(offset + i, 7)
        # Soft colour across the entire calendar. No bright marks for zero days.
        base = mix(
            "#edf0f7" if light else "#131927", hue(x / 52), 0.1355 if light else 0.132
        )
        pigment = base
        if n:
            # Date rank stretches the palette across the active days even in sparse years.
            # Amount is encoded separately by intensity, so a small late day stays small.
            fraction = rank / (active - 1) if active > 1 else 0.43
            shade = hue(0.92 * fraction + 0.08 * x / 52)
            strength = sqrt(n / peak)
            if light:
                pigment = mix(
                    "#fcfdff", mix(shade, "#050f23", 0.34), 0.56 + 0.44 * strength
                )
            else:
                pigment = mix(base, shade, 0.62 + 0.38 * strength)
            rank += 1
        cells.append((x, y, d, n, base, pigment))
    return cells


def route(cells):
    """Visit active cells once by week, moving one orthogonal tile per step."""
    by_week = {}
    for x, y, _, n, *_ in cells:
        if n:
            by_week.setdefault(x, []).append(y)
    moves = [(-2, 3)]
    for x in range(-1, 56):
        y = moves[-1][1]
        marks = by_week.get(x, [])
        if marks:
            # Enter the nearer extreme row through the previous empty column
            # when possible. A spare outside lane avoids reversing over the tail.
            lo, hi = min(marks), max(marks)
            first = lo if abs(y - lo) <= abs(y - hi) else hi
            if y != first:
                lane = x - 1
                if lane in by_week:
                    # Walk the full previous column in the same direction instead.
                    first = y
                else:
                    sign = 1 if first > y else -1
                    for row in range(y + sign, first + sign, sign):
                        moves.append((lane, row))
            y = first
        moves.append((x, y))
        if marks:
            # Consecutive occupied columns exit at the edge towards the next week.
            if y <= lo:
                target = hi
                if x + 1 in by_week:
                    target = max(target, max(by_week[x + 1]))
            else:
                target = lo
                if x + 1 in by_week:
                    target = min(target, min(by_week[x + 1]))
            sign = 1 if target > y else -1
            for row in range(y + sign, target + sign, sign):
                moves.append((x, row))
    return moves


def snake_svg(daily, end, *, light=False, animate=True):
    cells = calendar_data(daily, end, light)
    moves = route(cells)
    hits = {xy: i for i, xy in enumerate(moves)}
    total = sum(c[3] for c in cells)
    active = sum(c[3] > 0 for c in cells)
    pitch, left, top = 18, 32, 15
    span = len(moves) + 12
    duration = max(12, round(span * 0.09, 2))

    def percent(k):
        return f"{100 * k / span:.4f}%"

    markup, style, rules, progress = [], [], [], []
    used = 0
    for x, y, d, n, base, shade in cells:
        xx, yy = left + x * pitch - 7, top + y * pitch - 7
        markup.append(
            f'<rect x="{xx}" y="{yy}" width="14" height="14" rx="3" fill="{base}"><title>{d.isoformat()} · {n}</title></rect>'
        )
        if not n:
            continue
        k = hits[(x, y)]
        markup.append(
            f'<rect class="day hit{k}" x="{xx}" y="{yy}" width="14" height="14" '
            f'rx="3" fill="{shade}"><title>{d.isoformat()} · {n}</title></rect>'
        )
        # A cell dims after collection and remains distinguishable from an empty day.
        if animate:
            style += [
                (
                    f"@keyframes eat{k}{{0%,{percent(k)}{{opacity:1}}"
                    f"{percent(k + 1)},97.2%{{opacity:.50}}100%{{opacity:1}}}}"
                ),
                (
                    f"@keyframes add{k}{{0%,{percent(k)}{{opacity:0}}"
                    f"{percent(k + 1)},97.2%{{opacity:1}}100%{{opacity:0}}}}"
                ),
            ]
            rules += [
                f".hit{k}{{animation-name:eat{k}}}",
                f".piece{k}{{animation-name:add{k}}}",
            ]
        used += n
        progress.append((k, n, shade))

    # The bar follows the order the snake actually meets cells; segment widths show counts.
    if animate and total:
        cursor = 25.0
        track = "#e6ebf2" if light else "#1c2634"
        markup += [
            '<clipPath id="track"><rect x="25" y="153" width="950" height="5" rx="2.5"/></clipPath>',
            f'<g clip-path="url(#track)"><rect x="25" y="153" width="950" height="5" fill="{track}"/>',
        ]
        for k, n, color in sorted(progress):
            length = 950 * n / total
            markup.append(
                f'<rect class="bar piece{k}" x="{cursor:.3f}" y="153" width="{length + 0.2:.3f}" '
                f'height="5" fill="{color}"/>'
            )
            cursor += length
        markup.append("</g>")
        body = ["#ff8a7a", "#ffd45c", "#58ebc2", "#5dc8ff", "#bc96ff", "#fffbea"]
        if light:
            body = ["#ce4365", "#cf7912", "#0f9675", "#0575ba", "#7850e5", "#212b43"]
        frames = []
        for k, (x, y) in enumerate(moves):
            if 0 < k < len(moves) - 1:
                a, b = moves[k - 1], moves[k + 1]
                if a[0] == x == b[0] or a[1] == y == b[1]:
                    continue
            frames.append(
                f"{percent(k)}{{transform:translate({left + x * pitch}px,{top + y * pitch}px)}}"
            )
        style.append(
            "@keyframes crawl{"
            + "".join(frames)
            + "100%{transform:translate(1022px,69px)}}"
        )
        rules.append(f".trail{{animation:crawl {duration}s linear infinite}}")
        for index, tint in enumerate(body):
            radius = 4.8 + 0.72 * index
            delay = (len(body) - 1 - index) * duration / span
            outline = "#f9fafc" if light else "#0c1220"
            markup += [
                f'<g class="trail" style="animation-delay:{delay:.6f}s" transform="translate(-21 69)">',
                (
                    f'<rect x="{-radius:.2f}" y="{-radius:.2f}" width="{2 * radius:.2f}" height="{2 * radius:.2f}" '
                    f'rx="4.5" fill="{tint}" stroke="{outline}" stroke-width="1.6"/>'
                ),
            ]
            if index == len(body) - 1:
                markup.append(
                    f'<path d="M2 -3v1M2 2v1" stroke="{outline}" stroke-width="2.4" stroke-linecap="round"/>'
                )
            markup.append("</g>")
        style += [
            "@media (prefers-reduced-motion:no-preference){",
            f".day,.bar{{animation-duration:{duration}s;animation-iteration-count:infinite;animation-timing-function:linear}}",
            *rules,
            "}",
            "@media (prefers-reduced-motion:reduce){.trail,.bar{display:none}}",
        ]
    assert used == total
    height = 167 if animate and total else 138
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" '
        f'viewBox="0 0 1000 {height}" overflow="hidden" role="img" aria-labelledby="snakeTitle key">'
        f'<title id="snakeTitle">{total} contributions across {active} active days</title>'
        f'<desc id="key">365 days ending {end.isoformat()}. Hue follows the order of active dates. '
        "Intensity shows activity. The snake temporarily dims collected days.</desc>"
        f"<style>{''.join(style)}</style>{''.join(markup)}</svg>\n"
    )
