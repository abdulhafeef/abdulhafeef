"""Responsive layouts of self-contained SVG images for GitHub Markdown."""

import itertools
from datetime import timedelta
from html import escape
from math import ceil, cos, log1p, log10, pi, sin

from terrain import DAY, NIGHT, Projection, clearance, terrain

DARK = (
    "#111923",
    "#2d3948",
    "#f0f6fc",
    "#b6c2d2",
    "#b69cff",
    "#22d3ee",
    "#839fff",
    "#65e6cb",
)
LIGHT = (
    "#ffffff",
    "#d1d9e0",
    "#17213a",
    "#526078",
    "#6734c7",
    "#00758a",
    "#235db4",
    "#08766c",
)
COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "HTML": "#e34c26",
    "CSS": "#8b5cf6",
    "Python": "#3572a5",
    "Java": "#b07219",
    "C": "#555555",
    "C++": "#f34b7d",
}
ICONS = [
    "M2 14l6-6 5 5 9-10M15 3h7v7",
    "M1 12h6m10 0h6M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0",
    "M5 7v10M3 5a2 2 0 1 0 4 0 2 2 0 1 0-4 0M3 19a2 2 0 1 0 4 0 2 2 0 1 0-4 0M17 19a2 2 0 1 0 4 0 2 2 0 1 0-4 0M19 17V9q0-4-4-4h-4m3-3-3 3 3 3",
    "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M11.25 12a.75 .75 0 1 0 1.5 0a.75 .75 0 1 0-1.5 0",
]


def text(x, y, value, size=14, color=2, anchor="start", weight=400):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="C{color}_" text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>'


def card(height, body, palette, width=360):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="{FONT}" style="font-variant-numeric:tabular-nums">
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="{RADIUS}" fill="C0_" stroke="C1_"/>
{body}
</svg>'''
    for i, color in enumerate(palette):
        svg = svg.replace(f'"C{i}_"', f'"{color}"')
    return svg + "\n"


def shares(counter):
    ranked = sorted(
        ((n, k) for k, n in counter.items() if n), key=lambda p: (-p[0], p[1])
    )
    total = sum(counter.values())
    major = [(k, n) for n, k in ranked[:4] if n / total >= 0.01 and len(k) <= 16]
    other = total - sum(n for _, n in major)
    if other:
        major.append(("Other", other))
    return [(k, n, n / total) for k, n in major]


FONT = "system-ui, -apple-system, Segoe UI, sans-serif"
RADIUS = 18
PAD = 30
STROKE = 1.8
ICON = 24
GRID = 'stroke="C1_" stroke-dasharray="5 5"'
STAR = "M12 2l3 6.6 7 .9-5.2 5.1 1.3 7-6.1-3.4-6.1 3.4 1.3-7L2 9.5l7-.9Z"
FORK = "M5 7v2q0 3 3 3h8q3 0 3-3V7m-7 5v5M3 5a2 2 0 1 0 4 0 2 2 0 1 0-4 0M17 5a2 2 0 1 0 4 0 2 2 0 1 0-4 0M10 19a2 2 0 1 0 4 0 2 2 0 1 0-4 0"


def compact(n):
    if n < 1_000_000:
        return f"{n:,}"
    for unit, div in [("T", 10**12), ("B", 10**9), ("M", 10**6)]:
        if n >= div:
            return f"{n / div:.1f}".removesuffix(".0") + unit


def group(x, y, body, scale=1):
    return f'<g transform="translate({x} {y}) scale({scale})">{body}</g>'


def line(x, y, x2, y2):
    return f'<path stroke="C1_" d="M{x} {y}L{x2} {y2}"/>'


def icon(path, x, y, color, size=ICON):
    return group(
        x,
        y,
        f'<path d="{path}" fill="none" stroke="C{color}_" stroke-width="{STROKE}" stroke-linecap="round" stroke-linejoin="round"/>',
        size / 24,
    )


def dashboard(s, mobile, palette):
    w, h, cols = (400, 268, 2) if mobile else (1000, 164, 4)
    row = 105 if mobile else 114
    body = ""
    values = [sum(s["days"].values()), *s["categories"][:3]]
    for i, label in enumerate(["Contributions", "Commits", "Pull requests", "Issues"]):
        x = w / cols * (i % cols + 0.5)
        y = (i // cols) * row
        value = compact(values[i])
        size = min(38 if mobile else 44, int((w / cols - 60) / (0.68 * len(value))))
        iw = 27 if mobile else 32
        body += icon(
            ICONS[i],
            x - (len(value) * size * 0.60 + iw + 12) / 2,
            y + 42 - iw / 2,
            i + 4,
            iw,
        )
        body += text(
            x + (iw + 12) / 2, y + 42 + 0.36 * size, value, size, i + 4, "middle", 720
        )
        body += text(x, y + 85, label, 18 if mobile else 20, 2, "middle", 600)
        if i % cols:
            body += line(x - w / cols / 2, y + 23, x - w / cols / 2, y + 88)
    body += line(20, h - (58 if mobile else 50), w - 20, h - (58 if mobile else 50))
    if mobile:
        body += (
            line(20, 105, 380, 105)
            + text(200, 233, "Last 365 days", 15, 3, "middle", 600)
            + text(
                200,
                254,
                "Commits, PRs and issues reflect visible activity",
                15,
                3,
                "middle",
            )
        )
    else:
        body += text(
            500,
            145,
            "Last 365 days  ·  Commits, PRs and issues reflect visible activity",
            17,
            3,
            "middle",
        )
    return card(h, body, palette, w)


def weeks(days):
    """Thirteen Sunday-start calendar weeks, clipped at either boundary."""
    end = max(days)
    first = end - timedelta(days=(end.weekday() + 1) % 7 + 84)
    buckets = {}
    for d, n in sorted(days.items()):
        if d >= first:
            start = d - timedelta(days=(d.weekday() + 1) % 7)
            buckets[start] = buckets.get(start, 0) + n
    return list(buckets.items())


def curve(points):
    # Harmonic mean of like-signed adjacent secants for uniform x spacing.
    delta = [b[1] - a[1] for a, b in itertools.pairwise(points)]
    tangents = (
        [0]
        + [
            2 * a * b / (a + b) if a * b > 0 else 0
            for a, b in itertools.pairwise(delta)
        ]
        + [0]
    )
    for i, ((x, y), (u, v)) in enumerate(itertools.pairwise(points)):
        dx = (u - x) / 3
        yield (x + dx, y + tangents[i] / 3, u - dx, v - tangents[i + 1] / 3, u, v)


def coordinates(values, w):
    peak = max(1, max(values))
    base = 10 ** max(0, int(log10(peak / 4)))
    step = next(
        n * base
        for n in (1, 2, 2.5, 3, 4, 5, 6, 8, 10)
        if n * base >= peak / 4 and (n * base) % 1 == 0
    )
    ticks = [int(i * step) for i in range(5)]
    left = 64 if peak >= 10000 else 38
    return ticks, [
        (
            left + (w - 12 - left) * i / max(1, len(values) - 1),
            155 - n * 108 / ticks[-1],
        )
        for i, n in enumerate(values)
    ]


def area(days, w):
    data = weeks(days)
    ticks, points = coordinates([n for d, n in data], w)
    body = text(0, 20, "Weekly contributions", 20, weight=650) + text(
        w, 20, "Last 13 weeks", 15, 3, "end"
    )
    body += """<defs>
    <linearGradient id="stroke"><stop stop-color="C4_"/><stop offset=".65" stop-color="C6_"/><stop offset="1" stop-color="C7_"/></linearGradient>
    <linearGradient id="fill" x2="0" y2="1"><stop stop-color="C5_" stop-opacity=".32"/><stop offset="1" stop-color="C4_" stop-opacity=".04"/></linearGradient></defs>"""
    left = points[0][0]
    for i, tick in enumerate(ticks):
        y = 155 - 27 * i
        body += (
            text(left - 10, y + 5, compact(tick), 14, 3, "end")
            + f'<path {GRID} d="M{left} {y}H{w - 10}"/>'
        )
    x, y = points[-1]
    path = f"M{left} {points[0][1]}" + "".join(
        "C" + " ".join(f"{v:.2f}" for v in segment) for segment in curve(points)
    )
    body += f'<path d="{path}V155H{left}Z" fill="url(#fill)"/><path fill="none" stroke="url(#stroke)" stroke-width="3.4" stroke-linecap="round" d="{path}"/><circle cx="{x}" cy="{y}" r="5" fill="C0_" stroke="C7_" stroke-width="3"/>'
    for i, ((d, _), (x, _)) in enumerate(zip(data, points)):
        if i % (4 if w < 450 else 3) == 0:
            body += text(
                x,
                180,
                d.strftime("%d %b"),
                14,
                3,
                "end" if i == len(points) - 1 else "middle",
            )
    return body


def identity(s):
    owned = s["public"] - s["originals"]
    body = text(0, 34, "Abdul Hafeef", 32, weight=720) + text(
        0, 64, "@abdulhafeef", 20, 4, weight=550
    )
    body += text(
        0,
        111,
        f"{compact(s['public'])} public repositories · {compact(owned)} forks",
        18 if s["public"] < 1000 else 14,
        2,
    )
    return body + text(0, 141, f"Joined {s['joined']:%B %Y}", 17, 3)


def radar_values(counts):
    maximum = max(10, 10 ** ceil(log10(max(1, *counts))))
    return [log1p(n) / log1p(maximum) for n in counts]


def radar(counts):
    def point(i, r):
        a = i * 2 * pi / 5
        return round(76 * r * sin(a), 2), round(-76 * r * cos(a), 2)

    def polygon(radii, style):
        points = " ".join(
            f"{x},{y}" for x, y in [point(i, v) for i, v in enumerate(radii)]
        )
        return f'<polygon points="{points}" {style}/>'

    body = ""
    for r in (0.25, 0.5, 0.75, 1):
        body += polygon([r] * 5, 'stroke="C1_" stroke-width="1.5" fill="none"')
    for i in range(5):
        body += line(0, 0, *point(i, 1))
    values = radar_values(counts)
    body += polygon(
        values, 'stroke="C4_" stroke-width="2.6" fill="C4_" fill-opacity=".23"'
    )
    for i, (x, y, label, anchor) in enumerate(
        [
            (0, -89, "Commits", "middle"),
            (84, -18, "PRs", "start"),
            (57, 79, "Issues", "start"),
            (-57, 79, "Reviews", "end"),
            (-84, -18, "Repos", "end"),
        ]
    ):
        a, b = point(i, values[i])
        body += f'<circle cx="{a}" cy="{b}" r="4.4" fill="C7_" stroke="C0_" stroke-width="1.2"/>'
        body += text(x, y, label, 17, 3, anchor, 550)
    return body


def segments(counter):
    start = 0
    for lang, n, part in shares(counter):
        yield lang, start, 360 * part
        start += part * 360


def donut(counter):
    total = sum(counter.values())
    body = text(0, 19, "Code by measured bytes", 19, weight=650)
    if not total:
        return body + text(0, 98, "No classified code", 16, 3)
    unit = min(4, int(log10(total) / 3))
    body += text(68, 107, f"{total / 1000**unit:.2f}", 20, 2, "middle", 650) + text(
        68, 128, ["B", "kB", "MB", "GB", "TB"][unit], 15, 3, "middle"
    )
    for i, (lang, start, angle) in enumerate(segments(counter)):
        color = COLORS.get(lang, "#8391a5")
        y = 56 + i * 27
        body += f'<circle cx="68" cy="108" r="55" transform="rotate(-90 68 108)" fill="none" stroke="{color}" stroke-width="19" pathLength="360" stroke-dasharray="{angle:.10g} 360" stroke-dashoffset="{-start:.10g}"/>'
        body += f'<circle cx="164" cy="{y - 5}" r="5" fill="{color}"/>'
        body += text(178, y, lang, min(16, 172 // len(lang)), 2, weight=500)
        body += text(
            348, y, f"{angle / 360:.1%}" if angle >= 0.36 else "<0.1%", 16, 3, "end"
        )
    return body


def footer(s, mobile, dark):
    parts = ""
    for x, symbol, label, key in [
        (0, STAR, "stars", "stars"),
        (148, FORK, "forks received", "forks"),
    ]:
        parts += icon(symbol, x, 0, 4 if not x else 6, 22) + text(
            x + 30,
            18,
            f"{compact(s[key])} {label}",
            16 if s[key] < 10000 else 14,
            3,
            weight=550,
        )
    legend = text(0, 17, "Less", 16, 3)
    for i, col in enumerate(NIGHT if dark else DAY):
        legend += f'<rect x="{48 + i * 22}" y="2" width="17" height="17" rx="4" fill="{col}"/>'
    legend += text(210, 17, "More", 16, 3)
    return parts + group(52 if mobile else 688, 40 if mobile else 0, legend)


DEFAULT_PROJECTION = Projection()


def activity(s, mobile, palette, projection=DEFAULT_PROJECTION):
    dark = palette == DARK
    days = s["days"]
    period = f"{min(days):%d %b %Y} – {max(days):%d %b %Y}"
    body = f"<desc>{sum(days.values())} contributions over 365 days</desc>"
    if mobile:
        body += group(24, 12, identity(s), 0.9) + line(20, 158, 380, 158)
        body += group(20, 178, area(days, 360)) + line(20, 380, 380, 380)
        body += text(20, 415, "Contribution landscape", 21, weight=650) + text(
            20, 441, period, 16, 3
        )
        body += terrain(days, dark, (12, 452, 376, 177), projection)
        body += group(200, 754, radar(s["categories"]), 1.06) + group(
            26, 867, donut(s["sizes"])
        )
        body += line(20, 1064, 380, 1064) + group(30, 1082, footer(s, True, dark))
        return card(1162, body, palette, 400)
    body += group(PAD, 38, identity(s)) + line(350, 32, 350, 193)
    body += group(382, 20, area(days, 588)) + line(PAD, 222, 970, 222)
    body += text(PAD, 263, "Contribution landscape", 22, weight=650) + text(
        970, 263, period, 17, 3, "end"
    )
    box = (24, 291, 952, 410)
    drop, extra = clearance(days, projection, box)
    body += group(0, drop, terrain(days, dark, box, projection))
    body += group(840, 397, radar(s["categories"])) + group(
        PAD, 518 + drop + extra, donut(s["sizes"])
    )
    body += group(
        0,
        drop + extra,
        line(PAD, 721, 970, 721) + group(PAD, 742, footer(s, False, dark)),
    )
    return card(785 + drop + extra, body, palette, 1000)


def history(s, mobile, palette):
    end = max(s["days"])
    _, pr, issues, reviews, repos = s["categories"]
    groups = [
        (
            "Account history",
            [
                ("Lifetime contributions", s["lifetime"]),
                ("Lifetime visible commits", s["commits"]),
                (f"Contributions in {end.year}", s["year"]),
                ("Public repositories", s["public"]),
                ("Public non-forks", s["originals"]),
                ("Stars received", s["stars"]),
            ],
        ),
        (
            "Last 365 days",
            [
                ("Active days", sum(n > 0 for n in s["days"].values())),
                ("Visible commits", s["categories"][0]),
                ("Pull requests", pr),
                ("Issues", issues),
                ("Reviews", reviews),
                ("Repos with commits", repos),
            ],
        ),
        (
            "Streaks in days",
            [("Current", s["streaks"][0]), ("All-time longest", s["streaks"][1])],
        ),
    ]
    body = ""
    languages = shares(s["languages"])
    height = (640 if mobile else 191) + 24 * max(2, len(languages))
    for i, (title, items) in enumerate(groups):
        x, y = (22, [30, 258, 485][i]) if mobile else (26 + 330 * i, 36)
        width = 354 if mobile else 285
        body += text(x, y, title, 19, weight=650)
        for j, (label, value) in enumerate(items):
            yy = y + 32 + 28 * j
            body += text(x, yy, label, 16, 3) + text(
                x + width, yy, compact(value), 16, 4, "end", 650
            )
        if i < 2:
            body += (
                line(20, y + 191, 380, y + 191)
                if mobile
                else line(x + 307, 24, x + 307, height - 22)
            )
    y += 103
    body += text(x, y, "Primary languages", 18, weight=650)
    for j, (lang, n, ratio) in enumerate(languages):
        yy = y + 27 + j * 24
        body += text(x, yy, lang, 15, 3) + text(
            x + width, yy, f"{n} · {ratio:.1%}", 15, 6, "end"
        )
    body += text(
        x,
        height - 20,
        f"{sum(s['languages'].values())} classified public non-forks",
        14,
        3,
    )
    return card(height, body, palette, 400 if mobile else 1000)


def render(s):
    return {
        f"{name}{'-mobile' if mobile else ''}-{theme}.svg": draw(s, mobile, palette)
        for theme, palette in [("dark", DARK), ("light", LIGHT)]
        for mobile in (False, True)
        for name, draw in [
            ("overview", dashboard),
            ("history", history),
            ("landscape", activity),
        ]
    }
