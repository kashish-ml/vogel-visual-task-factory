"""Model adapters. Standard library only (urllib), so no SDK is needed.

oracle / random are *sanity-check* baselines: a valid benchmark must give ~100% for
the oracle and chance-level for random. claude / openai call real vision models.
"""
from __future__ import annotations

import base64
import json
import os
import random
import time
import urllib.error
import urllib.request


def build_prompt(task: dict) -> str:
    at = task["answer_type"]
    if at == "choice":
        inst = f"Options: {', '.join(task['options'])}. Answer with exactly one option and nothing else."
    elif at == "yesno":
        inst = "Answer with only 'yes' or 'no'."
    else:
        inst = "Answer with a single whole number and nothing else."
    return f"{task['question']}\n{inst}"


def _b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _post(url: str, headers: dict, body: dict, retries: int = 4) -> dict:
    data = json.dumps(body).encode()
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529) and attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError(f"HTTP {e.code}: {e.read()[:300]!r}") from e
        except urllib.error.URLError:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("unreachable")


class Oracle:
    name = "oracle"

    def answer(self, task, image_path, prompt):
        return str(task["answer"])


class RandomBaseline:
    name = "random"

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def answer(self, task, image_path, prompt):
        if task["answer_type"] in ("choice", "yesno"):
            return self.rng.choice(task["options"])
        return str(self.rng.randint(1, 10))


class Claude:
    """Anthropic Messages API. Env: ANTHROPIC_API_KEY, VTF_MODEL (model id)."""

    def __init__(self, model=None):
        self.model = model or os.environ.get("VTF_MODEL", "claude-sonnet-4-6")
        self.name = f"claude:{self.model}"
        self.key = os.environ["ANTHROPIC_API_KEY"]

    def answer(self, task, image_path, prompt):
        body = {"model": self.model, "max_tokens": 40, "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(image_path)}},
            {"type": "text", "text": prompt}]}]}
        out = _post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": self.key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"}, body)
        return "".join(b.get("text", "") for b in out["content"])


class OpenAICompat:
    """Any OpenAI-compatible /chat/completions vision endpoint.
    Env: VTF_BASE_URL (e.g. https://host/v1), VTF_API_KEY, VTF_MODEL."""

    def __init__(self, model=None):
        self.model = model or os.environ["VTF_MODEL"]
        self.name = f"openai-compat:{self.model}"
        self.base = os.environ["VTF_BASE_URL"].rstrip("/")
        self.key = os.environ["VTF_API_KEY"]

    def answer(self, task, image_path, prompt):
        body = {"model": self.model, "max_tokens": 40, "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + _b64(image_path)}},
            {"type": "text", "text": prompt}]}]}
        out = _post(f"{self.base}/chat/completions",
                    {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}, body)
        return out["choices"][0]["message"]["content"]


def get_model(name: str, model_id: str | None = None):
    if name == "oracle":
        return Oracle()
    if name == "random":
        return RandomBaseline()
    if name == "claude":
        return Claude(model_id)
    if name == "openai":
        return OpenAICompat(model_id)
    raise ValueError(f"unknown model '{name}' (oracle | random | claude | openai)")
