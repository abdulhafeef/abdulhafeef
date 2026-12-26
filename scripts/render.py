"""Responsive layouts of self-contained SVG images for GitHub Markdown."""

from html import escape

from calendar_art import stats_svg
from collect import USER
from spectrum import heading_svg, landscape_svg, shares, weekly_svg

DARK = (
    "#0d1117",
    "#273041",
    "#edf3fc",
    "#aab9cf",
    "#b39afb",
    "#55c9ee",
    "#6faaff",
    "#54e1c6",
)
LIGHT = (
    "#ffffff",
    "#d9dfeb",
    "#172039",
    "#46546c",
    "#7441bf",
    "#00758a",
    "#146dc4",
    "#008375",
)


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


FONT = "system-ui, -apple-system, Segoe UI, sans-serif"
RADIUS = 18


def compact(n):
    if n < 1_000_000:
        return f"{n:,}"
    for unit, div in [("T", 10**12), ("B", 10**9), ("M", 10**6)]:
        if n >= div:
            return f"{n / div:.1f}".removesuffix(".0") + unit


def line(x, y, x2, y2):
    return f'<path stroke="C1_" d="M{x} {y}L{x2} {y2}"/>'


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
                ("Joined", s["joined"].strftime("%b %Y")),
                ("Public non-forks", s["originals"]),
                ("Stars received", s["stars"]),
                ("Forks received", s["forks"]),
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
    height = (670 if mobile else 216) + 24 * max(2, len(languages))
    for i, (title, items) in enumerate(groups):
        x, y = (22, [30, 286, 513][i]) if mobile else (26 + 330 * i, 36)
        width = 354 if mobile else 285
        body += text(x, y, title, 19, weight=650)
        for j, (label, value) in enumerate(items):
            yy = y + 32 + 28 * j
            body += text(x, yy, label, 16, 3) + text(
                x + width,
                yy,
                value if isinstance(value, str) else compact(value),
                16,
                4,
                "end",
                650,
            )
        if i < 2:
            body += (
                line(20, y + len(items) * 28 + 23, 380, y + len(items) * 28 + 23)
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
    days = s["days"]
    end = max(days)
    files = {}
    for theme, palette in [("dark", DARK), ("light", LIGHT)]:
        light = theme == "light"
        files[f"stats-title-{theme}.svg"] = heading_svg(
            "Contributions & Stats", light=light
        )
        files[f"activity-title-{theme}.svg"] = heading_svg(
            "GitHub Activity", light=light
        )
        for mobile in (False, True):
            suffix = f"{'-mobile' if mobile else ''}-{theme}.svg"
            files["overview" + suffix] = stats_svg(
                sum(days.values()), *s["categories"][:3], light=light, mobile=mobile
            )
            files["history" + suffix] = history(s, mobile, palette)
            for animate in (True, False):
                variant = ("" if animate else "-static") + suffix
                options = {
                    "light": light,
                    "mobile": mobile,
                    "animate": animate,
                }
                files["weekly" + variant] = weekly_svg(
                    days,
                    end,
                    name="Abdul Hafeef",
                    login=USER,
                    public_repos=s["public"],
                    owned_forks=s["public"] - s["originals"],
                    **options,
                )
                files["landscape" + variant] = landscape_svg(
                    days,
                    end,
                    counts=s["categories"],
                    languages=s["sizes"],
                    **options,
                )
    return files
