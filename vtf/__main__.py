"""CLI:  python -m vtf {generate,verify,evaluate,report,demo} ..."""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

from .evaluate import evaluate
from .harbor_export import export_harbor
from .models import get_model
from .pipeline import generate_dataset, verify_dataset
from .report import build_gallery, build_report


def _stats(data):
    p = os.path.join(data, "generation_stats.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="vtf", description="Visual Task Factory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate"); g.add_argument("--n", type=int, default=100)
    g.add_argument("--seed", type=int, default=42); g.add_argument("--out", default="data")
    v = sub.add_parser("verify"); v.add_argument("--data", default="data")
    e = sub.add_parser("evaluate"); e.add_argument("--data", default="data")
    e.add_argument("--model", default="oracle", help="oracle | random | claude | openai")
    e.add_argument("--model-id"); e.add_argument("--out"); e.add_argument("--limit", type=int)
    r = sub.add_parser("report"); r.add_argument("--data", default="data")
    r.add_argument("--results", nargs="+", default=None); r.add_argument("--out", default="report.md")
    gl = sub.add_parser("gallery"); gl.add_argument("--data", default="data")
    gl.add_argument("--results", nargs="*", default=None); gl.add_argument("--out", default="gallery.html")
    gl.add_argument("--limit", type=int, default=60)
    hb = sub.add_parser("export-harbor", help="write Harbor-style task folders")
    hb.add_argument("--data", default="data"); hb.add_argument("--out", default="harbor_tasks")
    hb.add_argument("--limit", type=int)
    d = sub.add_parser("demo", help="generate + verify + oracle/random sanity run + report")
    d.add_argument("--n", type=int, default=60); d.add_argument("--seed", type=int, default=42)
    a = ap.parse_args(argv)

    if a.cmd == "generate":
        s = generate_dataset(a.n, a.seed, a.out)
        print(f"kept {s['kept']}/{a.n}, rejected renders: {s['rejected']} {s['reject_reasons']}")
    elif a.cmd == "verify":
        res = verify_dataset(a.data)
        print(f"checked {res['checked']} tasks, problems: {len(res['problems'])}")
        for p in res["problems"]:
            print("  ", p)
        return 1 if res["problems"] else 0
    elif a.cmd == "evaluate":
        m = get_model(a.model, a.model_id)
        out = a.out or os.path.join("results", m.name.replace(":", "_").replace("/", "_") + ".jsonl")
        rows = evaluate(a.data, m, out, a.limit)
        print(f"{m.name}: {sum(x['correct'] for x in rows)}/{len(rows)} correct -> {out}")
    elif a.cmd == "report":
        files = a.results or sorted(glob.glob("results/*.jsonl"))
        open(a.out, "w", encoding="utf-8").write(build_report(a.data, files, _stats(a.data)))
        print("wrote", a.out)
    elif a.cmd == "export-harbor":
        n = export_harbor(a.data, a.out, a.limit)
        print(f"wrote {n} Harbor task folders to {a.out}")
    elif a.cmd == "gallery":
        build_gallery(a.data, a.results if a.results is not None else sorted(glob.glob("results/*.jsonl")), a.out, a.limit)
        print("wrote", a.out)
    else:  # demo
        data = "data"
        s = generate_dataset(a.n, a.seed, data)
        print(f"generated {s['kept']} verified tasks (rejected renders: {s['rejected']})")
        res = verify_dataset(data)
        print(f"re-verification: {res['checked']} checked, {len(res['problems'])} problems")
        files = []
        for name in ("oracle", "random"):
            m = get_model(name)
            out = f"results/{name}.jsonl"
            if os.path.exists(out):
                os.remove(out)
            rows = evaluate(data, m, out)
            print(f"{name}: {sum(x['correct'] for x in rows)}/{len(rows)}")
            files.append(out)
        open("report.md", "w", encoding="utf-8").write(build_report(data, files, _stats(data)))
        print("wrote report.md")
        build_gallery(data, files, "gallery.html")
        print("wrote gallery.html")
        print(f"exported {export_harbor(data, 'harbor_tasks', 12)} sample Harbor task folders to harbor_tasks/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
