"""Run the original Platane/Snk solver with our validated grid, without its API client."""

import hashlib
import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from urllib.request import urlopen

REV = "d8f6715049803e982ee5ff501b6b9b7d5deeb09b"
SHA256 = "6eb3255afe42d7e2d198379e1c380d73205b1d05ad277d7b3c2304830a08831d"
HOME = ((0, -1), (1, -1), (2, -1), (3, -1))


@lru_cache(maxsize=1)
def solver():
    # The action bundles its solver privately. Stop before the network/CLI entry
    # point and invoke the same two functions as generateSnakeAnimation.
    path = Path.home() / ".cache" / "profile-snk" / f"{REV}.js"
    if path.exists():
        data = path.read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/Platane/snk/{REV}/svg-only/dist/index.js"
        with urlopen(url, timeout=30) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected Platane/Snk bundle")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    prefix = data.decode().split(
        ";// CONCATENATED MODULE: ../generate-snake-animation/generateSnakeAnimation.ts"
    )[0]
    # Upstream scans every visited pose on the return trip. Index the same
    # four-segment byte tuples without changing traversal order or tie breaks.
    prefix = prefix.replace("const closeList = []", "const closeList = new Set()")
    prefix = re.sub(
        r"closeList\.some\(.*?snakeEquals.*?\((?:s0, )?(n?snake)(?:, s)?\)\)",
        r"closeList.has(\1.toString())",
        prefix,
    )
    prefix = re.sub(
        r"closeList\.push\((n?snake)\)", r"closeList.add(\1.toString())", prefix
    )
    if prefix.count("closeList.has(") != 4:
        raise ValueError("Unexpected solver structure")
    return (
        prefix
        + """
const cells = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const chain = getBestRoute(cellsToGrid(cells), snake4);
chain.push(...getPathToPose(chain.at(-1), snake4));
process.stdout.write(JSON.stringify(chain.map(s => [s[0]-2, s[1]-2])));
})();
"""
    )


@lru_cache(maxsize=16)
def solve(grid):
    peak = max(n for x, y, n in grid)
    if not peak:
        return HOME[:1]
    # Counts determine Snk's four obstacle levels only. SVG pigments use exact counts.
    cells = [{"x": x, "y": y, "level": (4 * n + peak - 1) // peak} for x, y, n in grid]
    result = subprocess.run(
        ["node", "--input-type=commonjs", "-e", solver()],
        input=json.dumps(cells),
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    moves = tuple(map(tuple, json.loads(result.stdout)))
    pose = HOME
    if not moves or moves[0] != HOME[0]:
        raise ValueError("Invalid Snk start")
    for x, y in moves[1:]:
        a, b = pose[0]
        if (
            abs(x - a) + abs(y - b) != 1
            or (x, y) in pose[:-1]
            or not (-2 <= x <= 54 and -2 <= y <= 8)
        ):
            raise ValueError("Invalid Snk step")
        pose = ((x, y), *pose[:-1])
    if pose != HOME or {(x, y) for x, y, n in grid if n} - set(moves):
        raise ValueError("Incomplete Snk cycle")
    return moves


def route(cells):
    return solve(tuple((x, y, n) for x, y, _, n, *_ in cells))


def first_hits(moves):
    hits = {}
    for i, xy in enumerate(moves):
        hits.setdefault(xy, i)
    return hits
