"""Markdown report: accuracy by task type and difficulty, with 95% Wilson intervals,
chance baselines, parse-failure rate and counting error."""
from __future__ import annotations

import json
import math
from collections import defaultdict

from .generators import LEVELS, TASK_TYPES
from .pipeline import load_tasks


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _fmt(k, n):
    if n == 0:
        return "-"
    lo, hi = wilson(k, n)
    return f"{100 * k / n:.0f}% ({k}/{n}; CI {100 * lo:.0f}-{100 * hi:.0f})"


def _load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def build_report(data_dir: str, result_files: list[str], stats: dict | None = None) -> str:
    tasks = {t["id"]: t for t in load_tasks(data_dir)}
    lines = ["# Visual Task Factory: evaluation report", ""]
    if stats:
        lines += [f"Dataset: {stats['kept']} verified tasks (seed {stats['seed']}); "
                  f"{stats['rejected']} candidate renders rejected by the verifier "
                  f"({stats['reject_reasons'] or 'no reasons logged'}).", ""]
    chance = defaultdict(list)
    for t in tasks.values():
        if t["answer_type"] != "int":
            chance[t["type"]].append(1 / len(t["options"]))
    for path in result_files:
        rows = _load(path)
        if not rows:
            continue
        lines += [f"## Model: `{rows[0]['model']}`", ""]
        k = sum(r["correct"] for r in rows)
        pf = sum(not r["parse_ok"] for r in rows)
        lines += [f"Overall: **{_fmt(k, len(rows))}**; unparseable responses: {pf}/{len(rows)}", ""]
        lines += ["| Task type | Chance | " + " | ".join(LEVELS) + " | All |", "|---|---|" + "---|" * (len(LEVELS) + 1)]
        for tt in TASK_TYPES:
            sub = [r for r in rows if r["type"] == tt]
            if not sub:
                continue
            ch = chance.get(tt)
            chs = f"{100 * sum(ch) / len(ch):.0f}%" if ch else "n/a"
            cells = []
            for lv in LEVELS:
                s = [r for r in sub if r["level"] == lv]
                cells.append(_fmt(sum(r["correct"] for r in s), len(s)))
            lines.append(f"| {tt} | {chs} | " + " | ".join(cells) + f" | {_fmt(sum(r['correct'] for r in sub), len(sub))} |")
        counts = [r for r in rows if r["answer_type"] == "int" and isinstance(r["parsed"], int)]
        if counts:
            mae = sum(abs(r["parsed"] - r["expected"]) for r in counts) / len(counts)
            lines += ["", f"Counting: mean absolute error {mae:.2f} objects over {len(counts)} answers."]
        wrong = [r for r in rows if not r["correct"]][:8]
        if wrong:
            lines += ["", "Sample failures (id: expected vs response):"]
            lines += [f"- {r['id']} ({r['type']}/{r['level']}): expected `{r['expected']}`, got `{(r['response'] or r['error'] or '')[:60]}`" for r in wrong]
        lines.append("")
    return "\n".join(lines)


def build_gallery(data_dir: str, result_files: list[str], out_path: str, limit: int = 60) -> None:
    """Self-contained-ish HTML (images referenced by relative path) for demos and screenshots."""
    import html
    import os
    tasks = load_tasks(data_dir)[:limit]
    res = {}
    for p in result_files:
        for r in _load(p):
            res.setdefault(r["id"], []).append(r)
    rel = os.path.relpath(data_dir, os.path.dirname(os.path.abspath(out_path)))
    cards = []
    for t in tasks:
        runs = "".join(
            f"<div class='r {'ok' if r['correct'] else 'bad'}'>{html.escape(r['model'])}: "
            f"{html.escape(str(r['response'])[:40])} {'✔' if r['correct'] else '✘'}</div>"
            for r in res.get(t["id"], []))
        ev = html.escape(json.dumps(t["verification"]["details"])[:160])
        cards.append(
            f"<div class='c'><img src='{rel}/{t['image']}'><b>{html.escape(t['question'])}</b>"
            f"<div class='m'>{t['type']} · {t['level']}</div>"
            f"<div>Verified answer: <b>{html.escape(str(t['answer']))}</b></div>"
            f"<div class='m'>pixel evidence: {ev}</div>{runs}</div>")
    page = ("<!doctype html><meta charset='utf-8'><title>Visual Task Factory gallery</title>"
            "<style>body{font:14px system-ui;margin:16px;background:#fafafa}.g{display:grid;"
            "grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}.c{background:#fff;"
            "border:1px solid #ddd;border-radius:8px;padding:10px}img{width:100%}.m{color:#666;font-size:12px;"
            "word-break:break-all}.ok{color:#1a7f37}.bad{color:#c62828}</style>"
            f"<h2>Visual Task Factory: {len(tasks)} verified tasks</h2><div class='g'>{''.join(cards)}</div>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
