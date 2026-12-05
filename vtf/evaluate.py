"""Run a model over the dataset and score responses against verified answers."""
from __future__ import annotations

import json
import os
import re
import time

from .models import build_prompt
from .pipeline import load_tasks

NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen".split())}


def parse_response(task: dict, text: str):
    """Strict parser. Returns the normalised answer, or None if it cannot be parsed unambiguously."""
    t = text.strip().lower()
    at = task["answer_type"]
    if at == "yesno":
        m = re.findall(r"\b(yes|no)\b", t)
        return m[0] if len(set(m)) == 1 else None
    if at == "int":
        m = re.search(r"-?\d+", t)
        if m:
            return int(m.group())
        words = [NUMBER_WORDS[w] for w in re.findall(r"[a-z]+", t) if w in NUMBER_WORDS]
        return words[0] if len(set(words)) == 1 else None
    found = {o for o in task["options"] if re.search(r"\b" + re.escape(o.lower()) + r"\b", t)}
    return found.pop() if len(found) == 1 else None


def evaluate(data_dir: str, model, out_path: str, limit: int | None = None, log=print) -> list[dict]:
    """Resumable: tasks already present in out_path are skipped (handy with rate limits)."""
    tasks = load_tasks(data_dir)[:limit]
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    done = {}
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {r["id"]: r for r in map(json.loads, filter(str.strip, f))}
    with open(out_path, "a", encoding="utf-8") as out:
        for i, t in enumerate(tasks):
            if t["id"] in done:
                continue
            t0 = time.time()
            try:
                resp = model.answer(t, os.path.join(data_dir, t["image"]), build_prompt(t))
                err = None
            except Exception as e:  # keep going; record the failure
                resp, err = "", str(e)[:200]
            parsed = parse_response(t, resp) if not err else None
            rec = dict(id=t["id"], model=model.name, type=t["type"], level=t["level"],
                       answer_type=t["answer_type"], expected=t["answer"], response=resp,
                       parsed=parsed, parse_ok=parsed is not None, correct=parsed == t["answer"],
                       error=err, seconds=round(time.time() - t0, 2))
            out.write(json.dumps(rec) + "\n")
            out.flush()
            done[t["id"]] = rec
            if (i + 1) % 10 == 0:
                log(f"  {i + 1}/{len(tasks)} done")
    return [done[t["id"]] for t in tasks if t["id"] in done]
