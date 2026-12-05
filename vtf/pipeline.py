"""Generate -> render -> independently verify -> keep/reject. Deterministic given the seed."""
from __future__ import annotations

import hashlib
import json
import os
import random

from .generators import LEVELS, TASK_TYPES, make_task, render
from .verify import VerifyError, verify_task

MAX_ATTEMPTS = 5


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_tasks(data_dir: str) -> list[dict]:
    with open(os.path.join(data_dir, "tasks.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def generate_dataset(n: int, seed: int, out_dir: str, log=print) -> dict:
    """Balanced over task types x difficulty levels. Returns generation stats."""
    img_dir = os.path.join(out_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    levels = list(LEVELS)
    stats = {"seed": seed, "requested": n, "kept": 0, "rejected": 0, "reject_reasons": {}}
    kept = []
    for i in range(n):
        ttype, level = TASK_TYPES[i % len(TASK_TYPES)], levels[(i // len(TASK_TYPES)) % len(levels)]
        for attempt in range(MAX_ATTEMPTS):
            rng = random.Random(f"{seed}-{i}-{attempt}")
            task = make_task(rng, ttype, level, f"t{i:04d}")
            rel = f"images/{task['id']}.png"
            path = os.path.join(out_dir, rel)
            render(task, path)
            try:
                v_answer, details = verify_task(task, path)
            except VerifyError as e:
                stats["rejected"] += 1
                stats["reject_reasons"][str(e)] = stats["reject_reasons"].get(str(e), 0) + 1
                continue
            if v_answer != task["answer"]:
                stats["rejected"] += 1
                stats["reject_reasons"]["verifier_disagrees"] = stats["reject_reasons"].get("verifier_disagrees", 0) + 1
                continue
            task.update(image=rel, image_sha256=sha256_file(path),
                        verification=dict(answer=v_answer, details=details, status="agree"))
            kept.append(task)
            break
        else:
            log(f"  gave up on task {i} ({ttype}/{level})")
    with open(os.path.join(out_dir, "tasks.jsonl"), "w", encoding="utf-8") as f:
        for t in kept:
            f.write(json.dumps(t) + "\n")
    stats["kept"] = len(kept)
    with open(os.path.join(out_dir, "generation_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    return stats


def verify_dataset(data_dir: str) -> dict:
    """Re-check a saved dataset from disk: file integrity + fresh pixel verification."""
    problems, tasks = [], load_tasks(data_dir)
    for t in tasks:
        path = os.path.join(data_dir, t["image"])
        if not os.path.exists(path):
            problems.append((t["id"], "image missing"))
            continue
        if sha256_file(path) != t["image_sha256"]:
            problems.append((t["id"], "image hash changed"))
            continue
        try:
            ans, _ = verify_task(t, path)
        except VerifyError as e:
            problems.append((t["id"], f"verifier error: {e}"))
            continue
        if ans != t["answer"]:
            problems.append((t["id"], f"stored answer {t['answer']!r} != pixel answer {ans!r}"))
    return {"checked": len(tasks), "problems": problems}
