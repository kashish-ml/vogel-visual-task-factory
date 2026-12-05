"""Export verified tasks as Harbor-style task folders (containerised task packages).

One folder per task:
    <task>/instruction.md          prompt shown to the agent
    <task>/task.toml               metadata, timeouts, resources
    <task>/environment/Dockerfile  container the agent works in (+ image.png)
    <task>/tests/test.sh           verifier: writes reward to /logs/verifier/reward.txt
    <task>/tests/check.py          stdlib-only scorer (same strict parser as vtf.evaluate)
    <task>/tests/expected.json     expected answer (only uploaded at grading time)
    <task>/solution/solve.sh       reference solution for the oracle run

The layout follows Harbor's public task-folder docs. It has NOT been run against a live
Harbor v0.25.x install by the author of this tool, so validate with Harbor before relying on it.
"""
from __future__ import annotations

import json
import os
import shutil
import stat

from .models import build_prompt
from .pipeline import load_tasks

CHECK_PY = '''\
"""Stdlib-only scorer. Prints 1 for a correct answer, else 0."""
import json
import pathlib
import re
import sys

NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen".split())}


def parse(exp, text):
    t = text.strip().lower()
    at = exp["answer_type"]
    if at == "yesno":
        m = re.findall(r"\\b(yes|no)\\b", t)
        return m[0] if len(set(m)) == 1 else None
    if at == "int":
        m = re.search(r"-?\\d+", t)
        if m:
            return int(m.group())
        w = [NUMBER_WORDS[x] for x in re.findall(r"[a-z]+", t) if x in NUMBER_WORDS]
        return w[0] if len(set(w)) == 1 else None
    found = {o for o in exp["options"] if re.search(r"\\b" + re.escape(o.lower()) + r"\\b", t)}
    return found.pop() if len(found) == 1 else None


def main():
    exp = json.loads((pathlib.Path(__file__).parent / "expected.json").read_text())
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/app/answer.txt")
    try:
        got = parse(exp, path.read_text())
    except Exception:
        got = None
    print(1 if got == exp["answer"] else 0)


main()
'''

TEST_SH = """#!/bin/bash
mkdir -p /logs/verifier
python3 /tests/check.py /app/answer.txt > /logs/verifier/reward.txt 2>/dev/null || echo 0 > /logs/verifier/reward.txt
"""

DOCKERFILE = """FROM python:3.12-slim
WORKDIR /app
COPY image.png /app/image.png
"""


def _task_toml(t: dict) -> str:
    return f'''schema_version = "1.4"

[task]
name = "vtf/{t["id"]}"
description = "Synthetic visual task ({t["type"]}, {t["level"]}) with a pixel-verified answer."

[metadata]
author_name = "Kashish Gautam"
difficulty = "{t["level"]}"
category = "visual-reasoning"
tags = ["{t["type"]}", "synthetic-image", "verified"]

[environment]
build_timeout_sec = 300.0
cpus = 1
memory_mb = 1024
storage_mb = 2048

[agent]
timeout_sec = 300.0

[verifier]
timeout_sec = 60.0
'''


def _instruction(t: dict) -> str:
    return ("Look at the image at `/app/image.png`.\n\n"
            f"{build_prompt(t)}\n\n"
            "Write only your final answer to `/app/answer.txt`.\n")


def _write(path: str, text: str, executable: bool = False) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    if executable:
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def export_harbor(data_dir: str, out_dir: str, limit: int | None = None) -> int:
    tasks = load_tasks(data_dir)[:limit]
    for t in tasks:
        root = os.path.join(out_dir, t["id"])
        _write(os.path.join(root, "task.toml"), _task_toml(t))
        _write(os.path.join(root, "instruction.md"), _instruction(t))
        _write(os.path.join(root, "environment", "Dockerfile"), DOCKERFILE)
        os.makedirs(os.path.join(root, "environment"), exist_ok=True)
        shutil.copyfile(os.path.join(data_dir, t["image"]), os.path.join(root, "environment", "image.png"))
        _write(os.path.join(root, "tests", "test.sh"), TEST_SH, executable=True)
        _write(os.path.join(root, "tests", "check.py"), CHECK_PY)
        _write(os.path.join(root, "tests", "expected.json"), json.dumps(
            {"answer": t["answer"], "answer_type": t["answer_type"], "options": t["options"]}))
        _write(os.path.join(root, "tests", "verification.json"), json.dumps(t["verification"], indent=1))
        _write(os.path.join(root, "solution", "solve.sh"),
               f"#!/bin/bash\nprintf '%s\\n' {json.dumps(str(t['answer']))} > /app/answer.txt\n", executable=True)
    return len(tasks)
