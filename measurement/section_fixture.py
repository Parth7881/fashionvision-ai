"""Numeric-only MakeHuman CC0 fixtures, release pinned in the session 41 note.

Read OBJ body faces and displacement data only. Never import upstream scripts.
No mesh, screen image, anthropometric record or garment selection is exported.
"""

import hashlib
import itertools
from pathlib import Path

import numpy as np

ASSETS_SHA256 = {
    "young": "3678fb919c1c24da725526b792217c424357be2e33d2409ed48cbdefddc11bec",
    "old": "6cde627a1eeea81b869df0b1059d89e89913209aa898f44ba6152787371afe28",
}
LEVELS = ("min", "average", "max")
BASES = ("african", "asian", "caucasian")
# Use individual mesh landmarks only for plane height, not a ruler path.
PLANES = {"waist": 4121, "chest": 8439}


def _assets(root):
    files = [root / "base.obj.ref", *sorted(root.glob("*.target"))]
    state = hashlib.sha256()
    for path in files:
        state.update(
            path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest()
        )
    age = next((k for k, v in ASSETS_SHA256.items() if state.hexdigest() == v), None)
    if len(files) != 25 or age is None:
        raise ValueError("Unexpected geometry fixture")
    body = False
    vertices, triangles = [], []
    for line in files[0].read_text(encoding="utf-8").splitlines():
        if line.startswith("v "):
            vertices.append(tuple(map(float, line.split()[1:])))
        elif line.startswith("g "):
            body = line.strip() == "g body"
        elif body and line.startswith("f "):
            a, b, c, d = (int(token.split("/")[0]) - 1 for token in line.split()[1:])
            triangles.extend(((a, b, c), (a, c, d)))
    return np.asarray(vertices), np.asarray(triangles), age


def models(directory):
    root = Path(directory)
    vertices, faces, age = _assets(root)

    def offsets(name):
        diff = np.zeros_like(vertices)
        path = root / (name + ".target")
        if any(
            line.strip() and not line.startswith("#")
            for line in path.read_text().splitlines()
        ):
            data = np.loadtxt(path, ndmin=2)
            diff[data[:, 0].astype(int)] = data[:, 1:]
        return diff

    for template in ("female", "male"):
        base = vertices + sum(offsets(f"{s}-{template}-{age}") for s in BASES) / 3
        for muscle, weight in itertools.product(LEVELS, repeat=2):
            name = f"universal-{template}-{age}-{muscle}muscle-{weight}weight"
            yield name, (base + offsets(name)) * 100, faces


def loops_at(vertices, faces, y):
    """Intersect a horizontal plane with triangles, joining by edge IDs.

    Require closed rings. Do not silently connect separate limbs or fill holes.
    """
    height = vertices[:, 1]
    sides = height[faces] > y
    cut = faces[sides.any(axis=1) & ~sides.all(axis=1)]
    if not len(cut) or np.any(height[cut] == y):
        raise ValueError("Ambiguous or missing section")
    points, neighbors = {}, {}
    for tri in cut.tolist():
        crossings = []
        for i, j in zip(tri, tri[1:] + tri[:1], strict=True):
            if (height[i] > y) == (height[j] > y):
                continue
            edge = min(i, j), max(i, j)
            if edge not in points:
                t = (y - height[i]) / (height[j] - height[i])
                points[edge] = (vertices[i] + t * (vertices[j] - vertices[i]))[[0, 2]]
            crossings.append(edge)
        a, b = crossings
        neighbors.setdefault(a, []).append(b)
        neighbors.setdefault(b, []).append(a)
    if any(len(links) != 2 or links[0] == links[1] for links in neighbors.values()):
        raise ValueError("Open or nonmanifold section")
    loops = []
    while neighbors:
        first = current = next(iter(neighbors))
        ring = []
        previous = None
        while True:
            ring.append(points[current])
            a, b = neighbors.pop(current)
            previous, current = current, (a if previous != a else b)
            if current == first:
                break
        loops.append(np.array(ring))
    return loops
