"""Scene generators and renderer.

A task's `scene` is plain JSON, and `render()` is a pure function of it, so
every image can be regenerated from (seed, index).
The *answer* is known by construction (we chose the values/positions);
`vtf.verify` then re-derives it from the rendered pixels only.
"""
from __future__ import annotations

import random

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Polygon, Rectangle  # noqa: E402

PALETTE = {
    "red": "#e41a1c", "blue": "#377eb8", "green": "#4daf4a", "orange": "#ff7f00",
    "purple": "#984ea3", "brown": "#a65628", "pink": "#f781bf", "teal": "#17becf",
}
W, H, DPI = 640, 480, 100
TASK_TYPES = ["bar_tallest", "bar_compare", "count_color", "line_final_highest", "spatial_extreme"]
LEVELS = {
    "easy": dict(bars=(3, 4), bar_gap=0.30, shapes=(3, 6), colors=2, kinds=1,
                 lines=(2, 3), line_gap=0.25, sp_shapes=(3, 4), sp_gap=14),
    "medium": dict(bars=(5, 6), bar_gap=0.15, shapes=(6, 11), colors=3, kinds=2,
                   lines=(3, 4), line_gap=0.15, sp_shapes=(4, 5), sp_gap=10),
    "hard": dict(bars=(6, 7), bar_gap=0.08, shapes=(10, 16), colors=4, kinds=3,
                 lines=(4, 5), line_gap=0.10, sp_shapes=(5, 6), sp_gap=7),
}
WORDS = ["Apple", "Mango", "Grape", "Lemon", "Peach", "Cherry", "Banana", "Melon", "Papaya", "Guava"]
TITLES = ["Units sold", "Monthly visits", "Votes received", "Items stocked", "Daily orders"]
SHAPE_KINDS = ["circle", "square", "triangle"]
R = 5  # shape radius in scene units (scene is 100 x 75)


def _place(rng, n, min_sep, margin=9, w=100, h=75, tries=4000):
    pts = []
    for _ in range(tries):
        if len(pts) == n:
            return pts
        x, y = rng.uniform(margin, w - margin), rng.uniform(margin, h - margin)
        if all((x - a) ** 2 + (y - b) ** 2 >= min_sep ** 2 for a, b in pts):
            pts.append((round(x, 2), round(y, 2)))
    if len(pts) == n:
        return pts
    raise RuntimeError("placement failed")


def _bar_task(rng, cfg, ttype):
    n = rng.randint(*cfg["bars"])
    labels = rng.sample(WORDS, n)
    colors = rng.sample(list(PALETTE), n)
    orient = rng.choice(["v", "h"])
    word = "tallest" if orient == "v" else "longest"
    comp = "taller" if orient == "v" else "longer"
    gap = cfg["bar_gap"] * 100
    while True:
        values = [rng.randint(8, 100) for _ in range(n)]
        top = sorted(values, reverse=True)
        if ttype == "bar_tallest" and top[0] - top[1] >= gap:
            break
        if ttype == "bar_compare":
            i, j = rng.sample(range(n), 2)
            if abs(values[i] - values[j]) >= gap:
                break
    scene = dict(kind="bar", labels=labels, colors=colors, values=values, orientation=orient,
                 title=rng.choice(TITLES))
    q = dict(labels=labels, colors=colors, orientation=orient)
    if ttype == "bar_tallest":
        ans = labels[values.index(max(values))]
        return scene, dict(q, mode="tallest"), f"Which bar is the {word}?", "choice", list(labels), ans
    a, b = labels[i], labels[j]
    ans = "yes" if values[i] > values[j] else "no"
    return (scene, dict(q, mode="compare", a=a, b=b),
            f"Is the {a} bar {comp} than the {b} bar?", "yesno", ["yes", "no"], ans)


def _count_task(rng, cfg):
    n = rng.randint(*cfg["shapes"])
    colors = rng.sample(list(PALETTE), cfg["colors"])
    kinds = SHAPE_KINDS[: cfg["kinds"]]
    pos = _place(rng, n, min_sep=15)
    shapes = [dict(kind=rng.choice(kinds), color=rng.choice(colors), x=x, y=y) for x, y in pos]
    target = rng.choice(colors)
    if not any(s["color"] == target for s in shapes):
        shapes[0]["color"] = target
    ans = sum(s["color"] == target for s in shapes)
    return (dict(kind="shapes", shapes=shapes), dict(color=target),
            f"How many {target} shapes are in the image?", "int", None, ans)


def _line_task(rng, cfg):
    k, pts = rng.randint(*cfg["lines"]), rng.randint(6, 10)
    colors = rng.sample(list(PALETTE), k)
    while True:
        finals = [rng.randint(10, 95) for _ in range(k)]
        top = sorted(finals, reverse=True)
        if top[0] - top[1] >= cfg["line_gap"] * 100:
            break
    series = [dict(color=c, values=[rng.randint(10, 95) for _ in range(pts - 1)] + [f])
              for c, f in zip(colors, finals)]
    ans = colors[finals.index(max(finals))]
    return (dict(kind="line", series=series, points=pts), dict(colors=colors),
            "Which colored line ends highest at the right edge of the chart?", "choice", list(colors), ans)


def _spatial_task(rng, cfg):
    n = rng.randint(*cfg["sp_shapes"])
    colors = rng.sample(list(PALETTE), n)
    direction = rng.choice(["leftmost", "rightmost", "topmost", "bottommost"])
    axis = 0 if direction in ("leftmost", "rightmost") else 1
    sign = -1 if direction in ("leftmost", "bottommost") else 1
    while True:
        pos = _place(rng, n, min_sep=16)
        ordered = sorted(range(n), key=lambda i: sign * pos[i][axis], reverse=True)
        if abs(pos[ordered[0]][axis] - pos[ordered[1]][axis]) >= cfg["sp_gap"]:
            break
    shapes = [dict(kind=rng.choice(SHAPE_KINDS), color=c, x=x, y=y) for c, (x, y) in zip(colors, pos)]
    ans = colors[ordered[0]]
    return (dict(kind="shapes", shapes=shapes), dict(colors=colors, direction=direction),
            f"What is the color of the {direction} shape?", "choice", list(colors), ans)


def make_task(rng: random.Random, ttype: str, level: str, task_id: str) -> dict:
    """Build one task spec. Retries internally if a random layout is infeasible."""
    cfg = LEVELS[level]
    for _ in range(50):
        try:
            if ttype.startswith("bar_"):
                out = _bar_task(rng, cfg, ttype)
            elif ttype == "count_color":
                out = _count_task(rng, cfg)
            elif ttype == "line_final_highest":
                out = _line_task(rng, cfg)
            else:
                out = _spatial_task(rng, cfg)
            break
        except RuntimeError:
            continue
    else:
        raise RuntimeError(f"could not build {ttype}/{level}")
    scene, query, question, atype, options, answer = out
    return dict(id=task_id, type=ttype, level=level, question=question, answer_type=atype,
                options=options, answer=answer, query=query, scene=scene)


def _draw_shape(ax, s):
    c, x, y = PALETTE[s["color"]], s["x"], s["y"]
    kw = dict(facecolor=c, edgecolor="none", linewidth=0, antialiased=False)
    if s["kind"] == "circle":
        ax.add_patch(Circle((x, y), R, **kw))
    elif s["kind"] == "square":
        ax.add_patch(Rectangle((x - R * 0.85, y - R * 0.85), R * 1.7, R * 1.7, **kw))
    else:
        ax.add_patch(Polygon([(x, y + R), (x - R * 0.87, y - R / 2), (x + R * 0.87, y - R / 2)], **kw))


def render(task: dict, path: str) -> None:
    sc = task["scene"]
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor="white")
    if sc["kind"] == "bar":
        ax = fig.add_axes([0.16, 0.14, 0.80, 0.74])
        n, cols = len(sc["values"]), [PALETTE[c] for c in sc["colors"]]
        kw = dict(color=cols, edgecolor="none", linewidth=0, antialiased=False)
        if sc["orientation"] == "v":
            ax.bar(range(n), sc["values"], width=0.6, **kw)
            ax.set_xticks(range(n), sc["labels"])
            ax.set_ylim(0, 110)
        else:
            ax.barh(range(n), sc["values"], height=0.6, **kw)
            ax.set_yticks(range(n), sc["labels"])
            ax.set_xlim(0, 110)
        ax.set_title(sc["title"])
    elif sc["kind"] == "line":
        ax = fig.add_axes([0.10, 0.12, 0.86, 0.78])
        for s in sc["series"]:
            ax.plot(range(sc["points"]), s["values"], color=PALETTE[s["color"]], linewidth=3,
                    antialiased=False, solid_capstyle="butt")
        ax.set_xlim(-0.3, sc["points"] - 1 + 0.3)
        ax.set_ylim(0, 105)
        ax.grid(True, color="#dddddd")
    else:
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 75)
        ax.axis("off")
        for s in sc["shapes"]:
            _draw_shape(ax, s)
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
