"""Data-only SVG renderer. Standard library. No network, clock, or example values."""

from __future__ import annotations

import itertools
import math
from datetime import timedelta
from html import escape

HUES = [
    "#b178ff",
    "#8846f8",
    "#633efa",
    "#3759ff",
    "#1583ff",
    "#08b0fe",
    "#00d3ea",
    "#14e4c1",
    "#30e794",
    "#72ec53",
    "#b7ef33",
    "#e5ee24",
    "#ffdf31",
    "#ffb52e",
    "#ff8039",
    "#ff5960",
    "#ff397e",
    "#f334ad",
    "#d634d4",
]
MONTHS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]
DAY = timedelta(days=1)
FONT = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif"


def stamp(day, year=False):
    text = f"{day.day:02d} {MONTHS[day.month - 1]}"
    return text + f" {day.year}" if year else text


def swatch(x):
    i = min(len(HUES) - 2, max(0, math.floor(x)))
    mix = max(0, min(1, x - i))
    rgb = [
        round(
            int(HUES[i][j : j + 2], 16) * (1 - mix)
            + int(HUES[i + 1][j : j + 2], 16) * mix
        )
        for j in (1, 3, 5)
    ]
    return "#" + "".join(f"{c:02x}" for c in rgb)


def glint(x):
    c = swatch(x)
    return "#" + "".join(
        f"{round(int(c[i : i + 2], 16) * 0.68 + 255 * 0.32):02x}" for i in (1, 3, 5)
    )


def validate(daily, end, length):
    # An incomplete feed must not become a misleading zero-filled chart.
    records = [
        (end - DAY * n, daily.get(end - DAY * n)) for n in reversed(range(length))
    ]
    if any(type(n) is not int or n < 0 for _, n in records):
        raise ValueError("Expected complete daily data with nonnegative integer counts")
    return records


def weekly_counts(daily, end):
    """Last 13 Sunday-start weeks, including the current partial week."""
    first = end - DAY * ((end.weekday() + 1) % 7 + 84)
    rows = validate(daily, end, (end - first).days + 1)
    return [
        (rows[i][0], sum(v for _, v in rows[i : i + 7])) for i in range(0, len(rows), 7)
    ]


def line_path(values, left, base, width, height, high):
    # Monotone Hermite interpolation. No undershoot below zero or invented peaks.
    step = width / (len(values) - 1)
    ys = [base - height * n / high for n in values]
    ds = [a - b for a, b in zip(ys[1:], ys)]
    slopes = [ds[0]]
    slopes += [
        2 * a * b / (a + b) if a * b > 0 else 0 for a, b in itertools.pairwise(ds)
    ]
    slopes += [ds[-1]]
    path = f"M{left} {ys[0]:.2f}"
    for i, y in enumerate(ys[1:]):
        x = left + step * i
        path += (
            f"C{x + step / 3:.2f} {ys[i] + slopes[i] / 3:.2f} "
            f"{x + step * 2 / 3:.2f} {y - slopes[i + 1] / 3:.2f} {x + step:.2f} {y:.2f}"
        )
    return path, ys


def canvas(w, h, title, description, content, style="", light=False):
    fg, bg = ("#152431", "#ffffff") if light else ("#edf3fc", "#0d1117")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc" '
        f'font-family="{FONT}" fill="{fg}"><title id="title">{escape(title)}</title>'
        f'<desc id="desc">{escape(description)}</desc><style>{style}</style>'
        f'<rect width="100%" height="100%" fill="{bg}"/>{content}</svg>\n'
    )


def txt(x, y, text, size, color="inherit", weight=400, anchor="start"):
    return (
        f'<text x="{round(x, 2)}" y="{round(y, 2)}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(text))}</text>'
    )


def ink(light):
    """Shared chart spectrum with stronger contrast on white."""
    if light:
        return (
            "#7231BA",
            "#4933C2",
            "#1259BB",
            "#006395",
            "#006E5B",
            "#28721F",
            "#726300",
            "#955000",
            "#B53A12",
            "#B41C50",
        )
    return (
        "#c193ff",
        "#9070ff",
        "#538fff",
        "#24c8fd",
        "#2cdebe",
        "#81eb75",
        "#cfed51",
        "#ffd351",
        "#ff924a",
        "#ff5c88",
    )


def blend(a, b, weight):
    result = "#"
    for j in (1, 3, 5):
        av, bv = int(a[j : j + 2], 16), int(b[j : j + 2], 16)
        result += f"{round(av + (bv - av) * weight):02x}"
    return result


def spectrum_gradient(ident, left, right, light, animate):
    colors = ink(light)
    css, body, rules = [], [], []
    body.append(
        f'<linearGradient id="{ident}" gradientUnits="userSpaceOnUse" '
        f'x1="{left}" x2="{right}" y1="0" y2="0">'
    )
    for i, color in enumerate(colors):
        cls = f"{ident}stop{i}"
        pos = i / (len(colors) - 1)
        body.append(f'<stop class="{cls}" offset="{pos:.5f}" stop-color="{color}"/>')
        if animate:
            before = colors[max(0, i - 1)]
            after = colors[min(len(colors) - 1, i + 1)]
            glint_color = blend(color, "#ffffff" if not light else "#162346", 0.42)
            css += [
                (
                    f"@keyframes {cls}{{0%,100%{{stop-color:{before}}}"
                    f"31%{{stop-color:{after}}}41%{{stop-color:{glint_color}}}"
                    f"54%{{stop-color:{color}}}78%{{stop-color:{before}}}}}"
                )
            ]
            rules += [
                f".{cls}{{animation:{cls} 12s {pos * 9 - 12:.3f}s ease-in-out infinite}}"
            ]
    body.append("</linearGradient>")
    if animate:
        css += ["@media (prefers-reduced-motion:no-preference){", *rules, "}"]
    return "".join(body), "".join(css)


def heading_svg(title, light=False):
    if title not in ("Contributions & Stats", "GitHub Activity"):
        raise ValueError("Unexpected title")
    w = 285 if title.startswith("Contributions") else 210
    grad, _ = spectrum_gradient("heading", 0, w, light, False)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="37" '
        f'viewBox="0 0 {w} 37" font-family="{FONT}"><title>{escape(title)}</title>'
        f"<defs>{grad}</defs>"
        + txt(w / 2, 27, title, 24, "url(#heading)", 700, "middle")
        + "</svg>\n"
    )


def weekly_svg(
    daily,
    end,
    *,
    name,
    login,
    public_repos,
    owned_forks,
    light=False,
    mobile=False,
    animate=True,
):
    rows = weekly_counts(daily, end)
    values = [n for _, n in rows]
    unit = max(1, max(values) / 4)
    scale = 10 ** math.floor(math.log10(unit))
    gap = next(
        int(s * scale) for s in (1, 2, 2.5, 3, 4, 5, 6, 8, 10) if int(s * scale) >= unit
    )
    high = gap * 4
    muted, rule, bg = (
        ("#35485D", "#BAC8D5", "#ffffff")
        if light
        else ("#aab9cf", "#273041", "#0d1117")
    )
    purple, rose = ink(light)[0], ink(light)[-1]
    w, h = (650, 338) if mobile else (1000, 226)
    head = 120 if mobile else 40
    start = 15 if mobile else 358
    base = head + (150 if mobile else 136)
    height = base - head - 32
    left, right = start + 58, w - 24
    path, ys = line_path(values, left, base, right - left, height, high)
    gradient, css = spectrum_gradient("trace", left, right, light, animate)
    s = [
        "<defs>",
        gradient,
        (
            '<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">'
            '<stop stop-color="white" stop-opacity=".37"/><stop offset="1" stop-color="white" stop-opacity=".035"/></linearGradient>'
        ),
        f'<mask id="under"><path d="{path}V{base}H{left}Z" fill="url(#fade)"/></mask></defs>',
    ]
    accent = "#955000" if light else "#ffd266"
    if mobile:
        s += [
            txt(15, 35, name, 28, accent, 700),
            txt(15, 65, "@" + login, 20, purple, 500),
            txt(
                right,
                35,
                f"{public_repos} public repositories",
                20,
                muted,
                anchor="end",
            ),
            txt(right, 65, f"{owned_forks} owned forks", 19, muted, anchor="end"),
            f'<path d="M15 82H{right}" stroke="{rule}"/>',
        ]
    else:
        s += [
            txt(22, 82, name, 32, accent, 720),
            txt(22, 113, "@" + login, 19, purple, 520),
            txt(
                22,
                155,
                f"{public_repos} public repositories · {owned_forks} owned forks",
                16,
                muted,
            ),
            f'<path d="M322 30V196" stroke="{rule}"/>',
        ]
    s += [
        txt(start, head, "Weekly contributions", 26 if mobile else 21, weight=650),
        txt(right, head, "Last 13 weeks", 21 if mobile else 16, muted, anchor="end"),
    ]
    for i in range(5):
        y = base - i * height / 4
        s += [
            f'<path d="M{left} {y}H{right}" stroke="{rule}" stroke-dasharray="4 6"/>',
            txt(left - 12, y + 5, gap * i, 21 if mobile else 14, muted, anchor="end"),
        ]
    if any(values):
        s.append(
            f'<rect x="{left}" y="{base - height}" width="{right - left}" height="{height}" '
            'fill="url(#trace)" mask="url(#under)"/>'
        )
    s.append(
        f'<path d="{path}" fill="none" stroke="url(#trace)" stroke-width="3.6" stroke-linecap="round"/>'
    )
    for i, (week, n) in enumerate(rows):
        x = left + i * (right - left) / 12
        s.append(
            f'<circle cx="{x:.2f}" cy="{ys[i]:.2f}" r="4" fill="transparent"><title>'
            f"{stamp(week, True)} – {stamp(min(week + 6 * DAY, end), True)} · {n}</title></circle>"
        )
        if i % 3 == 0:
            s.append(
                txt(
                    x + 12 if i == 0 else x + 5 if i == 12 else x,
                    base + 30,
                    stamp(week),
                    21 if mobile else 14,
                    muted,
                    anchor="end" if i == 12 else "middle",
                )
            )
    s += [
        f'<circle class="halo" cx="{right}" cy="{ys[-1]:.2f}" r="10" fill="{rose}" opacity=".08"/>',
        f'<circle cx="{right}" cy="{ys[-1]:.2f}" r="5.7" stroke="url(#trace)" stroke-width="3.3" fill="{bg}"/>',
    ]
    style = css + (
        (
            "@media (prefers-reduced-motion:no-preference){.halo{animation:p 3s ease-in-out infinite}}"
            "@keyframes p{50%{opacity:.27}}"
        )
        if animate
        else ""
    )
    desc = ", ".join(f"{stamp(d, True)} {v}" for d, v in rows)
    return canvas(
        w,
        h,
        "Weekly contributions",
        f"Week starting {desc}. Through {stamp(end, True)}.",
        "".join(s),
        style,
        light,
    )


def terrain(daily, end, animate=True, *, light=False):
    """Project one tile per real day. Each column inherits an animated pigment."""
    rows = validate(daily, end, 365)
    offset = (rows[0][0].weekday() + 1) % 7
    peak = max(1, max(n for _, n in rows))
    # x and y are independent of time. Black overlays leave shaded sides in any hue.
    top = "M0 0l14.7 4.1 -10.4 8.8 -14.7 -4.1Z"
    defs = [
        (
            '<linearGradient id="depth" x1="0" y1="0" x2="0" y2="1">'
            '<stop stop-color="#fff" stop-opacity=".21"/><stop offset=".42" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#090722" stop-opacity=".21"/></linearGradient>'
        ),
        (
            f'<g id="lid"><path d="{top}"/><path d="{top}" fill="#fff" opacity=".055"/>'
            '<path d="M-10.4 8.8L0 0l14.7 4.1" stroke="#fff" stroke-opacity=".32" '
            'stroke-width=".9" fill="none"/></g>'
        ),
    ]
    groups, css = [], []
    defined = set()

    def pigment(position, highlight=False):
        color = glint(position) if highlight else swatch(position)
        if light:
            return blend(color, "#152431", 0.14 if highlight else 0.22)
        return color

    for week in range(53):
        k = 1.02 + (week / 52) * 15.84
        color = pigment(k)
        if animate:
            # A travelling tide of colour. Its position wraps seamlessly every 12s.
            css += [
                (
                    f"@keyframes w{week}{{0%,100%{{fill:{pigment(k - 0.93)}}}"
                    f"25%{{fill:{pigment(k + 0.72)}}}33%{{fill:{pigment(k + 0.93, True)}}}"
                    f"40%{{fill:{pigment(k + 1.12)}}}65%{{fill:{pigment(k + 0.62)}}}}}"
                )
            ]
        x, y = 101 + 16.4 * week, 104 + 4.56 * week
        groups.append(
            f'<g class="w{week}" transform="translate({x:.2f} {y:.2f})" fill="{color}">'
        )
        for dow in range(7):
            idx = week * 7 + dow - offset
            if not 0 <= idx < len(rows):
                continue
            d, n = rows[idx]
            height = 10 + (max(1, round(78 * math.sqrt(n / peak))) if n else 0)
            if (ident := f"b{height}") not in defined:
                defined.add(ident)
                a = f"M-10.4 8.8l14.7 4.1v{height}l-14.7 -4.1Z"
                b = f"M4.3 12.9l10.4 -8.8v{height}l-10.4 8.8Z"
                defs += [
                    (
                        f'<g id="{ident}"><path d="{a}{b}"/><path d="{a}" fill="#050924" opacity=".29"/>'
                        f'<path d="{b}" fill="#080b22" opacity=".52"/><path d="{a}{b}" fill="url(#depth)"/><use href="#lid"/></g>'
                    )
                ]
            groups.append(
                f'<use href="#{ident}" x="{-11.8 * dow:.1f}" y="{10 * dow - height}">'
                f"<title>{d.isoformat()} · {n}</title></use>"
            )
        groups.append("</g>")
    if animate:
        css += ["@media (prefers-reduced-motion:no-preference){"]
        for w in range(53):
            delay = -(12 - w * 0.18)
            css.append(f".w{w}{{animation:w{w} 12s {delay:.2f}s ease-in-out infinite}}")
        css.append("}")
    return "<defs>" + "".join(defs) + "</defs>" + "".join(groups), "".join(css)


def radar(counts, x, y, light, size=16):
    if len(counts) != 5 or any(type(n) is not int or n < 0 for n in counts):
        raise ValueError(
            "Pass the five nonnegative category counts in documented order"
        )
    labels = ["Commits", "PRs", "Issues", "Reviews", "Repos"]
    mx = max(1, max(counts))
    radius = 62
    grid, label = ("#BAC8D5", "#35485D") if light else ("#394559", "#bdc9db")
    palette = ink(light)
    nodes = [palette[i] for i in (3, 7, 9, 0, 4)]
    paint, _ = spectrum_gradient("radarInk", x - 40, x + 40, light, False)

    def point(i, r):
        angle = 2 * math.pi * i / 5
        return x + math.sin(angle) * r, y - math.cos(angle) * r

    def ring(fracs):
        return " ".join(
            "{:.2f},{:.2f}".format(*point(i, radius * r)) for i, r in enumerate(fracs)
        )

    s = [
        "<g><defs>" + paint + "</defs>",
        "<title>Relative activity · log(1 + count)</title>",
    ]
    for j in range(1, 5):
        s.append(f'<polygon points="{ring([j / 4] * 5)}" fill="none" stroke="{grid}"/>')
    for i, title in enumerate(labels):
        a, b = point(i, radius)
        xx, yy = point(i, radius + 13)
        s += [
            f'<path d="M{x} {y}L{a:.2f} {b:.2f}" stroke="{grid}"/>',
            txt(
                xx,
                yy + (-2 if i == 0 else 11 if i in (2, 3) else 5),
                title,
                size,
                label,
                500,
                ("middle", "start", "start", "end", "end")[i],
            ),
        ]
    rr = [math.log1p(n) / math.log1p(mx) for n in counts]
    s += [
        f'<polygon points="{ring(rr)}" fill="url(#radarInk)" fill-opacity=".29" stroke="url(#radarInk)" stroke-width="2.1"/>'
    ]
    for i, r in enumerate(rr):
        a, b = point(i, r * radius)
        s.append(
            f'<circle cx="{a:.2f}" cy="{b:.2f}" r="4.1" fill="{nodes[i]}" stroke="#1b2e40">'
            f"<title>{labels[i]} · {counts[i]}</title></circle>"
        )
    return "".join(s) + "</g>"


def shares(counter):
    ranked = sorted(
        ((n, k) for k, n in counter.items() if n), key=lambda p: (-p[0], p[1])
    )
    total = sum(counter.values())
    major = [
        (k, n)
        for n, k in ranked[:4]
        if k != "Other" and n / total >= 0.01 and len(k) <= 16
    ]
    other = total - sum(n for _, n in major)
    if other:
        major.append(("Other", other))
    return [(k, n, n / total) for k, n in major]


def donut(languages, x, y, light, size=16):
    if any(type(v) is not int or v < 0 for v in languages.values()):
        raise ValueError("Pass nonnegative integer language bytes")
    ordered = shares(languages)
    if not ordered:
        return txt(x - 48, y, "No language data", 17)
    colors = [ink(light)[i] for i in (7, 2, 1, 9, 4)]
    s = []
    angle = 0
    for i, (name, _, portion) in enumerate(ordered):
        sweep = 2 * math.pi * 47 * portion
        c = colors[i]
        percent = f"{100 * portion:.1f}%" if portion >= 0.0005 else "<0.1%"
        row = y + 6 + (i - (len(ordered) - 1) / 2) * 25
        label = name if len(name) <= 11 else name[:10] + "…"
        s += [
            (
                f'<circle cx="{x}" cy="{y}" r="47" stroke="{c}" fill="none" stroke-width="20" '
                f'stroke-dasharray="{sweep:.6f} 300" transform="rotate({angle - 90:.6f} {x} {y})">'
                f"<title>{escape(name)} · {escape(percent)}</title></circle>"
            ),
            f'<circle cx="{x + 87}" cy="{row - 5}" r="5" fill="{c}"/>',
            txt(x + 100, row, label, size, weight=500),
            txt(
                x + (278 if size > 16 else 261),
                row,
                percent,
                size,
                "#35485D" if light else "#a9b8ce",
                anchor="end",
            ),
        ]
        angle += 360 * portion
    return "".join(s)


def landscape_svg(
    daily, end, *, counts, languages, light=False, mobile=False, animate=True
):
    """counts in order commits, PRs, issues, reviews, repositories with commits."""
    blocks, css = terrain(daily, end, animate, light=light)
    muted = "#35485D" if light else "#a9b8ce"
    text = [
        txt(22, 36, "Contribution landscape", 34 if mobile else 21, weight=650),
        txt(
            975,
            36,
            f"{stamp(end - DAY * 364, True)} – {stamp(end, True)}",
            30 if mobile else 16,
            muted,
            anchor="end",
        ),
    ]
    if mobile:
        text += [
            '<g transform="translate(0 48)">',
            blocks,
            "</g>",
            '<g transform="translate(20 615) scale(1.57)">',
            donut(languages, 59, 0, light, size=20),
            "</g>",
            '<g transform="translate(800 615) scale(1.46)">',
            radar(counts, 0, 0, light, size=21),
            "</g>",
        ]
    else:
        text += [
            '<g transform="translate(0 46)">',
            blocks,
            radar(counts, 845, 94, light),
            donut(languages, 94, 365, light),
            "</g>",
        ]
    # Fine, fixed contour lines, no movement of the geometry.
    height = 838 if mobile else 546
    thread, motion = spectrum_gradient("thread", 0, 1000, light, animate)
    css += motion
    text.append(
        f'<defs>{thread}</defs><g transform="translate(0 {height - 45})" '
        'fill="none" stroke="url(#thread)">'
    )
    for i in range(7):
        text.append(
            f'<path opacity="{0.19 + i * 0.036:.2f}" d="M0 {i * 5}C190 {-76 + i * 6} 298 {80 - i * 4} '
            f'487 {i * 4}S795 {81 - i * 9} 1000 {-5 + i * 5}"/>'
        )
    text.append("</g>")
    desc = (
        f"{sum(n for _, n in validate(daily, end, 365))} contributions over 365 days. "
        "Height shows daily counts. Color is decorative. Radar uses log(1 + count). "
        + ", ".join(
            f"{k} {v}"
            for k, v in zip(("commits", "PRs", "issues", "reviews", "repos"), counts)
        )
        + ". Language percentages cover public non-fork code."
    )
    return canvas(
        1000, height, "Contribution landscape", desc, "".join(text), css, light
    )
