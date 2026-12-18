"""Generate only the curated project badges and their README links."""

from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Repository, label, optical text width at 17px, dark/light ink, 24-unit icon.
PROJECTS = [
    (
        "abdulhafeef/spendwise-ai",
        "SpendWise AI",
        112,
        "65E6A3",
        "097247",
        "M19 8V5a2 2 0 0 0-2-2L5 5a3 3 0 0 0-2 3v10q0 3 3 3h13q2 0 2-2V10q0-2-2-2H3 M21 12h-5a2.5 2.5 0 0 0 0 5h5 M16.5 14.5h.2",
    ),
    (
        "abdulhafeef/built-it",
        "Built-It",
        54,
        "FFB547",
        "995306",
        "M1 21h22M2 21V10h6m0 11V3h8v18m0-13h6v13M5 13v1m0 3v1m14-7v1m0 3v1M11 6h2m-2 4h2m-2 4h2m-1 4v3",
    ),
    (
        "abdulhafeef/digital-seva-website",
        "Digital Seva",
        96,
        "58C5FF",
        "036B9D",
        "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 2C6 7 6 17 12 22C18 17 18 7 12 2M3 8.5h18M3 15.5h18",
    ),
    (
        "mshareef-git/Osmium",
        "Osmium",
        65,
        "FF8088",
        "B53150",
        "M12 20Q3 12 12 3Q21 12 12 20ZM8 10Q5 8 1.5 8Q2 20 12 20Q22 20 22.5 8Q19 8 16 10M2 18Q6 22 12 20Q18 22 22 18",
    ),
    (
        "abdulhafeef/omarchy-tsukiyo-theme",
        "Tsukiyo",
        62,
        "C4A0FF",
        "7140B3",
        "M10 3a9.4 9.4 0 1 0 11 12A8.4 8.4 0 0 1 10 3ZM18 2l.9 3.1L22 6l-3.1.9L18 10l-.9-3.1L14 6l3.1-.9Z",
    ),
    (
        "abdulhafeef/omarchy-milky-way-theme",
        "Milky Way",
        82,
        "8995FF",
        "4953BD",
        "M3 17C-1 10 16 3 17 10C18 15 7 18 9 12C10 9 16 9 15 12C13 18 3 16 6 10M21 7C25 14 8 22 6 15M18 18v4m-2-2h4M5 2v3M3.5 3.5h3",
    ),
]


def badge(project, small, dark):
    _, label, length, accent, ink, path = project
    w, h, size, icon, gap = (148, 44, 14, 20, 7) if small else (216, 50, 17, 24, 10)
    tw = round(length * size / 17)
    x = (w - icon - gap - tw) / 2
    base, fg, tint = (
        ("#0D1117", "#F0F6FC", accent) if dark else ("#FFFFFF", "#172333", ink)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <title>{escape(label)}</title>
  <rect x="4" y="4" width="{w - 8}" height="{h - 8}" rx="11" fill="{base}"/>
  <rect x="4" y="4" width="{w - 8}" height="{h - 8}" rx="11" fill="#{tint}" fill-opacity=".09" stroke="#{tint}" stroke-opacity=".75" stroke-width="1.2"/>
  <path transform="translate({x} {(h - icon) // 2}) scale({icon / 24:.4f})" d="{path}" fill="none" stroke="#{tint}" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round"/>
  <text x="{x + icon + gap}" y="{h / 2 + size * 0.35:.2f}" font-family="system-ui, sans-serif" font-size="{size}" font-weight="600" textLength="{tw}" lengthAdjust="spacingAndGlyphs" fill="{fg}">{escape(label)}</text>
</svg>
"""


def generate():
    assets = {}
    links = []
    for project in PROJECTS:
        repo, label = project[:2]
        stem = "assets/projects/" + repo.split("/")[1].lower()
        for small in (False, True):
            for dark in (False, True):
                name = (
                    stem
                    + ("-small" if small else "")
                    + ("-dark" if dark else "-light")
                    + ".svg"
                )
                assets[name] = badge(project, small, dark)
        links.append(f'''  <a href="https://github.com/{repo}"><picture>
    <source media="(max-width: 700px) and (prefers-color-scheme: dark)" srcset="{stem}-small-dark.svg">
    <source media="(max-width: 700px)" srcset="{stem}-small-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="{stem}-dark.svg">
    <img src="{stem}-light.svg" alt="{escape(label)}">
  </picture></a>''')
    return assets, "\n".join(links)


if __name__ == "__main__":
    readme = ROOT / "README.md"
    text = readme.read_text()
    start = text.index(
        '<p align="center">\n', text.index(">Selected Projects</h2>")
    ) + len('<p align="center">\n')
    end = text.index("\n</p>", start)
    assets, links = generate()
    (ROOT / "assets/projects").mkdir(exist_ok=True)
    for name, svg in assets.items():
        (ROOT / name).write_text(svg)
    readme.write_text(text[:start] + links + text[end:])
