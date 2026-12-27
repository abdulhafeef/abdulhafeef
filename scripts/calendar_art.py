"""GitHub README statistics and calendar. No network, account or fixture dependencies."""

from __future__ import annotations

from datetime import timedelta
from math import dist, sqrt

from snk import HOME, first_hits, route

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
LIGHT_BAND = (
    "#7836DB",
    "#553ADC",
    "#254ECE",
    "#0070C8",
    "#008BB9",
    "#009BAD",
    "#009982",
    "#09994C",
    "#659D0A",
    "#C49400",
    "#DB7600",
    "#E44C1B",
    "#D71D56",
)
ONE = timedelta(days=1)


def mix(a, b, part):
    def channel(s, i):
        return int(s[i : i + 2], 16)

    return "#" + "".join(
        f"{round(channel(a, i) * (1 - part) + channel(b, i) * part):02x}"
        for i in (1, 3, 5)
    )


def hue(fraction, band=BAND):
    z = max(0, min(1, fraction)) * (len(band) - 1)
    lo = min(int(z), len(band) - 2)
    return mix(band[lo], band[lo + 1], z - lo)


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


PITCH = 18
HEAD_RADIUS = 8.4
LEVELS = (
    "NONE",
    "FIRST_QUARTILE",
    "SECOND_QUARTILE",
    "THIRD_QUARTILE",
    "FOURTH_QUARTILE",
)


def motion_path(moves):
    """Round Snk turns and measure one closed path in SVG units."""
    points = []
    distances = []
    contacts = {}
    centers = []
    radius = 4.0
    reach = PITCH - HEAD_RADIUS - 7

    def append(x, y):
        point = (x, y)
        distances.append(distances[-1] + dist(points[-1], point) if points else 0.0)
        points.append(point)

    # Begin at the incoming tangent. Rotate the timeline to the middle of
    # the home turn below, so the head and tail share one seamless loop.
    for i, (x, y) in enumerate(moves[:-1]):
        px, py = moves[i - 1] if i else moves[-2]
        nx, ny = moves[i + 1]
        dx, dy = nx - x, ny - y
        cx, cy = 32 + PITCH * x, 15 + PITCH * y
        if (x - px, y - py) == (dx, dy):
            append(cx, cy)
            centers.append(distances[-1])
            contacts[i + 1] = distances[-1] + reach
            continue
        # A quadratic corner stays inside the tile. The leading edge touches
        # the next tile when its outgoing displacement reaches 'reach'.
        touch = sqrt(reach / radius)
        for t in sorted([j / 8 for j in range(9)] + [touch]):
            incoming = radius * (1 - t) ** 2
            outgoing = radius * t * t
            append(
                cx + (px - x) * incoming + dx * outgoing,
                cy + (py - y) * incoming + dy * outgoing,
            )
            if t == 0.5:
                centers.append(distances[-1])
            if t == touch:
                contacts[i + 1] = distances[-1]
    append(*points[0])
    length = distances[-1]
    start = centers[0]
    frames = []
    for distance, (x, y) in zip(distances, points, strict=True):
        frames.append(
            f"{100 * distance / length:.7f}%{{transform:translate({x:.4f}px,{y:.4f}px)}}"
        )
    delays = [(centers[-i] if i else start) / length for i in range(len(HOME))]
    return (
        "".join(frames),
        length,
        delays,
        {k: (d - start) / length for k, d in contacts.items()},
    )


def calendar_data(daily, end, light=False, *, levels=None):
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
        base = "#E9EEF3" if light else mix("#131927", hue(x / 52), 0.132)
        if levels is None:
            # Legacy count-only inputs use four equal bands, as in the solver.
            level = (4 * n + peak - 1) // peak
        else:
            level = LEVELS.index(levels.get(d))
            if bool(n) != bool(level):
                raise ValueError("GitHub level contradicts the contribution count")
        pigment = base
        if n:
            # Date rank stretches the palette across the active days even in sparse years.
            # Amount is encoded separately by intensity, so a small late day stays small.
            fraction = rank / (active - 1) if active > 1 else 0.43
            shade = hue(0.92 * fraction + 0.08 * x / 52, LIGHT_BAND if light else BAND)
            if light:
                pigment = mix("#FFFFFF", shade, (0, 0.4, 0.6, 0.8, 1)[level])
            else:
                pigment = mix(base, shade, (0, 0.30, 0.50, 0.75, 1)[level])
            rank += 1
        cells.append((x, y, d, n, base, pigment))
    return cells


def snake_svg(daily, end, *, light=False, animate=True, levels=None):
    cells = calendar_data(daily, end, light, levels=levels)
    moves = route(cells) if animate else ()
    hits = first_hits(moves)
    total = sum(c[3] for c in cells)
    active = sum(c[3] > 0 for c in cells)
    pitch, left, top = PITCH, 32, 15
    if animate and total:
        frames, length, phases, contacts = motion_path(moves)
        duration = round(length / 145, 6)

    markup, style, rules, progress = [], [], [], []
    used = 0
    for day_index, (x, y, d, n, base, shade) in enumerate(cells):
        xx, yy = left + x * pitch - 7, top + y * pitch - 7
        markup.append(
            f'<rect x="{xx}" y="{yy}" width="14" height="14" rx="3" fill="{base}"><title>{d.isoformat()} · {n}</title></rect>'
        )
        if not n:
            continue
        k = hits[(x, y)] if animate else day_index
        markup.append(
            f'<rect class="day hit{k}" x="{xx}" y="{yy}" width="14" height="14" '
            f'rx="3" fill="{shade}"><title>{d.isoformat()} · {n}</title></rect>'
        )
        if animate:
            # End the step when the leading edge reaches the tile. Hold until wrap.
            contact = f"{100 * contacts[k]:.7f}%"
            style += [
                f"@keyframes eat{k}{{0%{{opacity:1}}{contact},100%{{opacity:0}}}}",
                f"@keyframes add{k}{{0%{{opacity:0}}{contact},100%{{opacity:1}}}}",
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
        track = "#E9EEF3" if light else "#1c2634"
        markup += [
            '<clipPath id="track"><rect x="25" y="182" width="950" height="5" rx="2.5"/></clipPath>',
            f'<g clip-path="url(#track)"><rect x="25" y="182" width="950" height="5" fill="{track}"/>',
        ]
        for k, n, color in sorted(progress):
            length = 950 * n / total
            markup.append(
                f'<rect class="bar piece{k}" x="{cursor:.3f}" y="182" width="{length + 0.2:.3f}" '
                f'height="5" fill="{color}"/>'
            )
            cursor += length
        markup.append("</g>")
        body = ["#ff8a7a", "#ffd45c", "#58ebc2", "#5dc8ff", "#bc96ff", "#fffbea"]
        if light:
            body = ["#C52250", "#B76400", "#006E5B", "#006DA9", "#6939D2", "#152431"]
        style.append("@keyframes crawl{" + frames + "}")
        for index in reversed(range(len(HOME))):
            rules.append(
                f".trail{index}{{animation:crawl {duration}s linear {-phases[index] * duration:.8f}s infinite}}"
            )
            radius = HEAD_RADIUS - index
            # Spread the six V3.2 pigments across the four original segments.
            start_color, end_color = ((5, 5), (4, 3), (3, 2), (1, 0))[index]
            tint = f"url(#segment{index})"
            markup.append(
                f'<linearGradient id="segment{index}"><stop stop-color="{body[start_color]}"/><stop offset="1" stop-color="{body[end_color]}"/></linearGradient>'
            )
            outline = "#FFFFFF" if light else "#0c1220"
            markup += [
                f'<g class="trail trail{index}" transform="translate({left + index * pitch} {top - pitch})">',
                (
                    f'<rect x="{-radius:.2f}" y="{-radius:.2f}" width="{2 * radius:.2f}" height="{2 * radius:.2f}" '
                    f'rx="4.5" fill="{tint}" stroke="{outline}" stroke-width="1.6"/>'
                ),
            ]
            if index == 0:
                markup.append(
                    f'<path d="M-2 -3v1M-2 2v1" stroke="{outline}" stroke-width="2.4" stroke-linecap="round"/>'
                )
            markup.append("</g>")
        style += [
            "@media (prefers-reduced-motion:no-preference){",
            f".day,.bar{{animation-duration:{duration}s;animation-iteration-count:infinite;animation-timing-function:steps(1,end)}}",
            *rules,
            "}",
            "@media (prefers-reduced-motion:reduce){.trail,.bar{display:none}}",
        ]
    assert used == total
    width, height, origin = (
        (1032, 226, "-16 -34") if animate and total else (1000, 138, "0 0")
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="{origin} {width} {height}" overflow="hidden" role="img" aria-labelledby="snakeTitle key">'
        f'<title id="snakeTitle">{total} contributions across {active} active days</title>'
        f'<desc id="key">365 days ending {end.isoformat()}. Hue follows the order of active dates. '
        "Intensity shows activity. Collected days reset after the snake returns home.</desc>"
        f"<style>{''.join(style)}</style>{''.join(markup)}</svg>\n"
    )
