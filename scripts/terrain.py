"""A calendar plane projected onto week, weekday and vertical screen vectors."""

from dataclasses import dataclass
from math import ceil, sqrt

NIGHT = ("#2b3b66", "#7955d9", "#a57cf1", "#8b9fff", "#629df8", "#22c8e5", "#57e6c3")
DAY = ("#d6e0f2", "#b298f1", "#9463dd", "#746be5", "#4487ec", "#0ca5cf", "#08b899")
BASE = 3.5
DURATION = 1.25
STAGGER = 0.45


@dataclass(frozen=True)
class Projection:
    dx: float = 16
    dy: float = 5.8
    across: float = 10
    down: float = 14
    gap: float = 0.135
    peak: float = 76

    def project(self, week, row):
        return self.dx * week - self.across * row, self.dy * week + self.down * row

    def corners(self):
        r = (1 - self.gap) / 2
        return [
            self.project(i * r, j * r) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]


@dataclass(frozen=True)
class Tile:
    week: int
    row: int
    count: int
    x: float
    y: float
    height: float
    level: int


def intensity(n, maximum, peak):
    ratio = sqrt(n / max(maximum, 1))
    return (BASE + 5 + ratio * (peak - 5) if n else BASE, ceil(ratio * 6))


def tiles(days, projection):
    maximum = max(days.values())
    cells = []
    start = min(days)
    offset = (start.weekday() + 1) % 7
    for d, n in sorted(days.items()):
        week, row = divmod((d - start).days + offset, 7)
        cells.append(
            Tile(
                week,
                row,
                n,
                *projection.project(week, row),
                *intensity(n, maximum, projection.peak),
            )
        )
    # Both basis vectors point toward the viewer. Increasing either index
    # must paint over the preceding tile, including at shared corners.
    return sorted(cells, key=lambda c: (c.week + c.row, c.row))


def fit(cells, projection, box):
    left, top, width, height = box
    dx = max(x for x, _ in projection.corners())
    dy = max(y for _, y in projection.corners())
    lo = min(c.x for c in cells) - dx
    hi = max(c.x for c in cells) + dx
    bottom = max(c.y for c in cells) + dy
    upper = min(c.y - c.height for c in cells) - dy
    scale = min(width / (hi - lo), height / (bottom - upper))
    return (
        left + (width - scale * (hi + lo)) / 2,
        top + (height - scale * (bottom + upper)) / 2,
        scale,
    )


def fmt(n):
    return f"{n:.2f}".rstrip("0").rstrip(".")


def path(points):
    return "M" + " ".join(f"{fmt(x)},{fmt(y)}" for x, y in points) + "Z"


def sides(corners, h):
    _, right, front, left = corners

    def face(a, b):
        return path([a, b, (b[0], b[1] - h), (a[0], a[1] - h)])

    return face(left, front), face(front, right)


def walls(corners, h):
    a, b = sides(corners, h)
    return f'<path class="west" d="{a}"/><path class="east" d="{b}"/>'


def shade(color, amount):
    return "#" + "".join(
        f"{int(int(color[i : i + 2], 16) * amount):02x}" for i in (1, 3, 5)
    )


def terrain(days, dark, box, projection):
    cells = tiles(days, projection)
    x, y, scale = fit(cells, projection, box)
    colors = NIGHT if dark else DAY
    corners = projection.corners()
    west, east = sides(corners, BASE)
    # Interpolate only the upper vertices. The cap is translated intact.
    out = [
        f"""<defs>
    <style>
    .west{{fill:var(--west)}}.east{{fill:var(--east)}}
    @media(prefers-reduced-motion:no-preference){{
      @supports (d:path("M0 0L1 1")){{
        .rise path,.rise use{{animation:{DURATION}s cubic-bezier(.2,.65,.28,1) var(--delay) backwards}}
        .rise .west{{animation-name:west}}.rise .east{{animation-name:east}}.rise use{{animation-name:lift}}
        @keyframes west{{from{{d:path("{west}")}}}}
        @keyframes east{{from{{d:path("{east}")}}}}
        @keyframes lift{{from{{transform:translateY(-{BASE}px)}}}}
      }}
    }}
    #still:target ~ g .rise *{{animation:none}}
    </style>
    <path id="cap" d="{path(corners)}" stroke="white" stroke-opacity=".19" stroke-width=".42"/>
    <g id="base">{walls(corners, BASE)}<path transform="translate(0 -{BASE})" d="{path(corners)}" stroke="white" stroke-opacity=".13" stroke-width=".4"/></g>
    </defs><g id="still"/>
    <g transform="translate({x:.3f} {y:.3f}) scale({scale:.6f})" fill="{colors[0]}" style="--west:{shade(colors[0], 0.73 if dark else 0.85)};--east:{shade(colors[0], 0.54 if dark else 0.73)}">"""
    ]
    for c in cells:
        pos = f"translate({fmt(c.x)} {fmt(c.y)})"
        if not c.count:
            out.append(f'<use href="#base" transform="{pos}"/>')
            continue
        color = colors[c.level]
        out.append(
            f'<g transform="{pos}" class="rise" style="--delay:{c.week * STAGGER / 52:.3f}s;--west:{shade(color, 0.78)};--east:{shade(color, 0.57)}" fill="{color}">{walls(corners, c.height)}<use href="#cap" transform="translate(0 -{fmt(c.height)})"/></g>'
        )
    return "\n".join(out) + "</g>"


def clearance(days, projection, box):
    """Reserve space for the desktop radar and key, including future peaks."""
    cells = tiles(days, projection)
    x, y, scale = fit(cells, projection, box)
    corners = projection.corners()
    dx = max(a for a, _ in corners)
    dy = max(b for _, b in corners)
    top = min(
        y + scale * (c.y - c.height - dy)
        for c in cells
        if x + scale * (c.x + dx) >= 705
    )
    bottom = max(y + scale * (c.y + dy) for c in cells if x + scale * (c.x - dx) <= 386)
    return max(0, ceil(489 - top)), max(0, ceil(bottom + 10 - 518))
