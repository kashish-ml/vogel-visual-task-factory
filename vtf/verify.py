"""Independent verifier.

Re-derives each task's answer from the rendered PNG *pixels only*.
It sees `task["query"]` (labels, colour names, question parameters) but never
`task["scene"]` values or positions, and never `task["answer"]`.
Anything ambiguous or unmeasurable raises VerifyError and the task is rejected.

Known limitation: label text is not OCR'd; we check bar *layout order* instead.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from .generators import PALETTE


class VerifyError(Exception):
    pass


_RGB = {k: np.array([int(v[i:i + 2], 16) for i in (1, 3, 5)]) for k, v in PALETTE.items()}
MIN_PX_GAP = 5      # bars / line ends must differ by at least this many pixels
MIN_CENTROID_GAP = 20


def load(path: str) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(int)


def color_mask(arr: np.ndarray, color: str, tol: int = 6) -> np.ndarray:
    return np.abs(arr - _RGB[color]).sum(axis=2) <= tol


def count_components(mask: np.ndarray, min_area: int = 25) -> int:
    """4-connected component count (own implementation, no scipy dependency)."""
    seen = np.zeros_like(mask, dtype=bool)
    h, w = mask.shape
    count = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        stack, area = [(y0, x0)], 0
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            area += 1
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if area >= min_area:
            count += 1
    return count


def _bar_sizes(arr, q):
    sizes, centers = {}, []
    for lab, col in zip(q["labels"], q["colors"]):
        ys, xs = np.nonzero(color_mask(arr, col))
        if len(ys) == 0:
            raise VerifyError(f"bar '{lab}' not found")
        if q["orientation"] == "v":
            sizes[lab] = int(ys.max() - ys.min() + 1)
            centers.append(xs.mean())
        else:
            sizes[lab] = int(xs.max() - xs.min() + 1)
            centers.append(ys.mean())
    ordered = all(a < b for a, b in zip(centers, centers[1:])) if q["orientation"] == "v" \
        else all(a > b for a, b in zip(centers, centers[1:]))
    if not ordered:
        raise VerifyError("bar layout order does not match label order")
    return sizes


def _verify_bar(arr, q):
    sizes = _bar_sizes(arr, q)
    if q["mode"] == "tallest":
        ranked = sorted(sizes, key=sizes.get, reverse=True)
        if sizes[ranked[0]] - sizes[ranked[1]] < MIN_PX_GAP:
            raise VerifyError("tallest bar ambiguous")
        return ranked[0], {"bar_px": sizes}
    d = sizes[q["a"]] - sizes[q["b"]]
    if abs(d) < MIN_PX_GAP:
        raise VerifyError("compared bars too close")
    return ("yes" if d > 0 else "no"), {"bar_px": sizes}


def _verify_count(arr, q):
    n = count_components(color_mask(arr, q["color"]))
    return n, {"components": n}


def _verify_line(arr, q):
    end_rows = {}
    for col in q["colors"]:
        ys, xs = np.nonzero(color_mask(arr, col))
        if len(ys) == 0:
            raise VerifyError(f"line '{col}' not found")
        right = xs.max()
        end_rows[col] = float(ys[xs >= right - 2].mean())
    ranked = sorted(end_rows, key=end_rows.get)  # smaller row index = higher on screen
    if end_rows[ranked[1]] - end_rows[ranked[0]] < MIN_PX_GAP * 3:
        raise VerifyError("line ends ambiguous")
    return ranked[0], {"end_row_px": {k: round(v, 1) for k, v in end_rows.items()}}


def _verify_spatial(arr, q):
    cent = {}
    for col in q["colors"]:
        ys, xs = np.nonzero(color_mask(arr, col))
        if len(ys) == 0:
            raise VerifyError(f"shape '{col}' not found")
        cent[col] = (xs.mean(), ys.mean())
    d = q["direction"]
    key = {"leftmost": lambda c: cent[c][0], "rightmost": lambda c: -cent[c][0],
           "topmost": lambda c: cent[c][1], "bottommost": lambda c: -cent[c][1]}[d]
    ranked = sorted(cent, key=key)
    if key(ranked[1]) - key(ranked[0]) < MIN_CENTROID_GAP:
        raise VerifyError("extreme shape ambiguous")
    return ranked[0], {"centroids_px": {k: [round(v[0], 1), round(v[1], 1)] for k, v in cent.items()}}


def verify_task(task: dict, image_path: str):
    """Return (answer, details) derived from pixels, or raise VerifyError."""
    arr = load(image_path)
    q, t = task["query"], task["type"]
    if t.startswith("bar_"):
        return _verify_bar(arr, q)
    if t == "count_color":
        return _verify_count(arr, q)
    if t == "line_final_highest":
        return _verify_line(arr, q)
    return _verify_spatial(arr, q)
