"""Validate an entire refresh before replacing any file."""

import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from activity import recent, replace
from collect import collect
from render import render

ROOT = Path(__file__).resolve().parents[1]


def validate(svg):
    root = ET.fromstring(svg)
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("Expected SVG")
    _, _, w, h = map(float, root.attrib["viewBox"].split())
    if (
        w <= 0
        or h <= 0
        or (w, h) != tuple(float(root.attrib[k]) for k in ("width", "height"))
    ):
        raise ValueError("Incorrect SVG size")
    ids = set()
    for node in root.iter():
        if "id" in node.attrib:
            key = node.attrib["id"]
            if not key or key in ids:
                raise ValueError("Invalid SVG id")
            ids.add(key)
        if node.tag.split("}")[-1] in ("script", "foreignObject", "image") or any(
            k.lower().startswith("on") for k in node.attrib
        ):
            raise ValueError("Unsafe SVG")
        for k, v in node.attrib.items():
            if k.endswith("href") and not v.startswith("#"):
                raise ValueError("External dependency")
    if not set(re.findall(r'(?:url\(#|href="#)([\w.-]+)', svg)) <= ids:
        raise ValueError("Unknown reference")
    if len(root) < 2 or re.search(r'"C\d_"', svg):
        raise ValueError("Incomplete SVG")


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


def refresh(stats, lines, root=ROOT):
    readme = root / "README.md"
    updated = replace(readme.read_bytes().decode(), lines)
    files = render(stats)
    for svg in files.values():
        validate(svg)
    for ref in re.findall(r'(?:src|srcset)="(assets/[^"]+)"', updated):
        ref, _, fragment = ref.partition("#")
        if ref.startswith("assets/generated/"):
            if ref.split("/")[-1] not in files:
                raise ValueError("Missing generated graphic")
            content = files[ref.split("/")[-1]]
        else:
            content = (root / ref).read_text()
            validate(content)
        if fragment and f'id="{fragment}"' not in content:
            raise ValueError("Missing SVG target")
    for name, svg in files.items():
        write(root / "assets/generated" / name, svg)
    write(readme, updated)


if __name__ == "__main__":
    refresh(collect(), recent())
