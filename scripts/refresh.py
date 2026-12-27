"""Validate an entire refresh before replacing any file."""

import hashlib
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from activity import recent, replace
from collect import USER, collect
from render import render

ROOT = Path(__file__).resolve().parents[1]


HEADER_SHA256 = "03a8c80ba060902460d241e4ba5f88431148ba36bb55728e5a08652f0be0446f"
LIGHT_HEADER_SHA256 = "2cf4c99b58680513882b7dea4ee16a21c09000fa202ea3d6fb7da0560b3fb25b"


def validate_header(data, *, light=False):
    if hashlib.sha256(data).hexdigest() != (
        LIGHT_HEADER_SHA256 if light else HEADER_SHA256
    ):
        raise ValueError("Unexpected profile header")


def validate(svg, *, fit=False):
    if re.search(r"@import|url\s*\((?!#)", svg, re.IGNORECASE):
        raise ValueError("External dependency")
    root = ET.fromstring(svg)
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("Expected SVG")
    _, _, w, h = map(float, root.attrib["viewBox"].split())
    width, height = (float(root.attrib[k]) for k in ("width", "height"))
    if (
        w <= 0
        or h <= 0
        or (not fit and (w, h) != (width, height))
        or min(width, height) <= 0
        or abs(width * h / w - height) > 0.5
    ):
        raise ValueError("Incorrect SVG size")
    ids = set()
    for node in root.iter():
        if "id" in node.attrib:
            key = node.attrib["id"]
            if not key or key in ids:
                raise ValueError("Invalid SVG id")
            ids.add(key)
        if node.tag.split("}")[-1] in ("script", "foreignObject", "image"):
            raise ValueError("Unsafe SVG")
        if any(k.lower().startswith("on") for k in node.attrib):
            raise ValueError("Unsafe SVG")
        for k, v in node.attrib.items():
            if k.endswith("href") and not v.startswith("#"):
                raise ValueError("External dependency")
    if not set(re.findall(r'(?:url\(#|href="#)([\w.-]+)', svg)) <= ids:
        raise ValueError("Unknown reference")
    if len(root) < 2 or re.search(r'"C\d_"', svg):
        raise ValueError("Incomplete SVG")
    return root


def write(path, data):
    if path.exists() and path.read_bytes() == data.encode():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data.encode())
    temp = Path(f.name)
    try:
        temp.chmod(0o644)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def repository_list(text, inventory):
    """List owned public projects that are not already curated above."""
    start = "<!--START_SECTION:repositories-->"
    end = "<!--END_SECTION:repositories-->"
    if (
        text.count(start) != 1
        or text.count(end) != 1
        or text.index(start) >= text.index(end)
    ):
        raise ValueError("Invalid repository markers")
    prefix, rest = text.split(start)
    selected = set(
        re.findall(
            rf'(?:href="|\]\()https://github.com/{USER}/([A-Za-z0-9_.-]+)[")]',
            prefix.split("<details>", 1)[0],
        )
    )
    groups = {False: [], True: []}
    for name in sorted(inventory, key=str.casefold):
        if name in selected:
            continue
        row = inventory[name]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in {".", ".."}:
            raise ValueError("Invalid repository name")
        label = name.replace("_", r"\_")
        link = f"[{label}](https://github.com/{USER}/{name})"
        groups[row["fork"]].append(link + (" (archived)" if row["archived"] else ""))
    lines = [
        f"**{label}** · " + " · ".join(groups[fork])
        for fork, label in [(False, "Other public non-forks"), (True, "Public forks")]
        if groups[fork]
    ]
    return prefix + start + "\n" + "\n\n".join(lines) + "\n" + end + rest.split(end)[1]


def refresh(stats, lines, root=ROOT):
    readme = root / "README.md"
    updated = replace(readme.read_bytes().decode(), lines)
    if "inventory" in stats:
        updated = repository_list(updated, stats["inventory"])
    files = render(stats)
    for svg in files.values():
        validate(svg)
    for ref in re.findall(r'(?:src|srcset)="(assets/[^"]+)"', updated):
        ref, _, fragment = ref.partition("#")
        if ref in ("assets/header.png", "assets/header-light.png") and not fragment:
            validate_header(
                (root / ref).read_bytes(), light=ref == "assets/header-light.png"
            )
            continue
        if ref.startswith("assets/generated/"):
            if ref.split("/")[-1] not in files:
                raise ValueError("Missing generated graphic")
            content = files[ref.split("/")[-1]]
        else:
            content = (root / ref).read_text()
            validate(content, fit=ref.startswith("assets/projects/") and "-fit-" in ref)
        if fragment and f'id="{fragment}"' not in content:
            raise ValueError("Missing SVG target")
    for name, svg in files.items():
        write(root / "assets/generated" / name, svg)
    write(readme, updated)


if __name__ == "__main__":
    snapshot = collect()
    refresh(snapshot, recent(snapshot["inventory"]))
