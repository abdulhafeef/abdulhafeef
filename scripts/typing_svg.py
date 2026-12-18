"""Rebuild the centered typing strip after editing the lines below."""

from html import escape

from refresh import ROOT, validate, write

LINES = [
    "AI & Data Science Student",
    "What if the outlier is the clue?",
    "Curiosity, translated into code.",
    "Finding patterns in the unexpected.",
    "Somewhere between logic and imagination.",
]


CELL = 12
WIDTH = 520
HOLD = 2200
GAP = 360
DELETE = 40


def timeline(line):
    """Return cursor edge keyframes and discrete character reveal times in ms."""
    t = 90
    edges = [(0, 0, CELL)]
    visible = [(0, 0)]
    for i, char in enumerate(line):
        x = i * CELL
        # Leading edge opens first. The trailing edge settles on the next cell.
        edges.extend([(t, x, 12), (t + 27, x + 3, 18), (t + 63, x + 12, 12)])
        visible.append((t + 1, x + 12))
        t += 76 + (i * 7 % 17) + (145 if char in ",.?!" else 0)
    idle = t
    t += HOLD
    for i in reversed(range(len(line))):
        x = i * CELL
        edges.extend([(t, x + 12, 12), (t + 16, x + 3, 18), (t + 38, x, 12)])
        visible.append((t + 34, x))
        t += DELETE
    return t + GAP, idle, edges, visible


def typing():
    tracks = [timeline(line) for line in LINES]
    total = sum(track[0] for track in tracks)
    style = [
        """svg{color:#6944b5}text{font:600 20px ui-monospace,Consolas,"Liberation Mono",monospace;font-variant-ligatures:none}
    @media(prefers-color-scheme:dark){svg{color:#b69cff}}
    @media(prefers-reduced-motion:no-preference){
    @supports (x:1px){
    .still{display:none}.motion{display:inline}.block{fill:#b69cff}
    @media(prefers-color-scheme:light){.block{stroke:#6844b5;stroke-width:.7}}
    """.rstrip()
    ]
    body = []
    offset = 0

    def at(ms):
        return f"{100 * ms / total:.4f}%"

    for i, (line, (duration, idle, edges, visible)) in enumerate(zip(LINES, tracks)):
        width = len(line) * CELL
        left = (WIDTH - width) // 2
        if left < CELL:
            raise ValueError("Sentence too long for typing strip")
        timing = f"{total}ms {offset}ms infinite"
        style.append(f"""
        #row{i}{{visibility:hidden;animation:show{i} step-end {timing}}}
        @keyframes show{i}{{0%{{visibility:visible}}{at(duration)},100%{{visibility:hidden}}}}
        .edge{i}{{animation:move{i} linear {timing}}}
        #row{i} .block{{animation:move{i} linear {timing},blink{i} linear {timing}}}
        #mask{i} rect{{animation:reveal{i} step-end {timing}}}
        """)

        def frames(name, items, index=i):
            style.append(
                "@keyframes "
                + name
                + str(index)
                + "{"
                + "".join(at(ms) + "{" + v + "}" for ms, v in items)
                + "}"
            )

        frames("move", [(t, f"x:{x}px;width:{w}px") for t, x, w in edges])
        frames("reveal", [(t, f"width:{w}px") for t, w in visible])
        frames(
            "blink",
            [
                (idle + k + t, f"opacity:{v}")
                for k in (0, 1100)
                for t, v in [(0, 1), (420, 1), (630, 0.25), (820, 0.25), (1010, 1)]
            ],
        )
        rect = '<rect y="12" width="12" height="22" rx="1.4"'
        body.append(f'''<g id="row{i}" transform="translate({left} 0)">
        <defs>
          <text id="sentence{i}" y="30" textLength="{width}" lengthAdjust="spacingAndGlyphs">{escape(line)}</text>
          <clipPath id="mask{i}"><rect width="0" height="46"/></clipPath>
          <clipPath id="cell{i}">{rect} class="edge{i}"/></clipPath>
        </defs>
        {rect} class="block"/>
        <g clip-path="url(#mask{i})">
          <use href="#sentence{i}" fill="currentColor"/>
          <use href="#sentence{i}" clip-path="url(#cell{i})" fill="#17152d"/>
        </g></g>''')
        offset += duration
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="46" viewBox="0 0 {WIDTH} 46">
    <style>{"".join(style)} }} }} #still:target ~ .motion{{display:none}}#still:target ~ .still{{display:inline}}</style><g id="still"/>
    <text class="still" x="{WIDTH // 2}" y="30" text-anchor="middle" fill="currentColor">{escape(LINES[0])}</text>
    <g class="motion" display="none">{"".join(body)}</g></svg>
'''


if __name__ == "__main__":
    svg = typing()
    validate(svg)
    write(ROOT / "assets/typing.svg", svg)
