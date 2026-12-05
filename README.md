# Vogel Visual Task Factory

**Innodata AI Hackathon 2026, Challenge 02: Visual Task Factory**

A pipeline that **generates synthetic images and visual questions, verifies every answer
independently from the rendered pixels, and evaluates multimodal AI models** to show where they
succeed and where they struggle.

Author: Kashish Gautam (B.Tech AI & ML, VBSPU Jaunpur)

## The idea in one paragraph

Most visual benchmarks rely on human labels or on another AI to produce the "ground truth".
Here the answer is **known by construction** (we chose the bar values and shape positions), and then a
**second, independent method re-derives the answer from the PNG pixels only** (colour masks, connected
components, centroids). A task is kept only if both agree and the answer is unambiguous by a pixel
margin. Bad or ambiguous tasks are rejected automatically, so a wrong model answer is the model's fault,
not the benchmark's.

```
seed ──► generate scene (answer known) ──► render PNG ──► pixel verifier ──► agree? ──► keep
                                                                │ no / ambiguous
                                                                └──► reject (counted in stats)
tasks.jsonl + images ──► model adapter ──► strict parser ──► score ──► report.md + gallery.html
```

## Quick start

```bash
pip install -r requirements.txt
python -m vtf demo                 # 60 tasks, verify, oracle + random sanity run, report, gallery
python -m unittest discover -s tests -v
```

Step by step:

```bash
python -m vtf generate --n 300 --seed 42 --out data       # build dataset
python -m vtf verify   --data data                        # re-check from disk (hashes + pixels)
python -m vtf evaluate --data data --model claude         # real model (see below)
python -m vtf report   --data data                        # results/*.jsonl -> report.md
python -m vtf gallery  --data data                        # gallery.html for demos
```

Docker: `docker build -t vtf . && docker run vtf`

## Harbor-format task packages

Every verified task can be exported as a containerised **Harbor-style task folder**:

```bash
python -m vtf export-harbor --data data --out harbor_tasks
```

```
harbor_tasks/t0000/
  instruction.md           prompt: "Look at /app/image.png ... write your answer to /app/answer.txt"
  task.toml                metadata, timeouts, resources
  environment/Dockerfile   python:3.12-slim + the task image
  tests/test.sh            verifier, writes reward to /logs/verifier/reward.txt
  tests/check.py           stdlib-only strict scorer;  tests/expected.json (uploaded only at grading time)
  solution/solve.sh        reference solution for the oracle run
```

The expected answer lives only in `tests/`, so the agent never sees it, which also helps against test-data
leakage. Grading was simulated locally (oracle scores 1 on all 60 sample folders, wrong or missing answers
score 0). It has **not** been run on a live Harbor v0.25.x install, so validate with Harbor before relying on it.

## Task types and variation

| Task type | Question example | Verified by |
|---|---|---|
| `bar_tallest` | "Which bar is the tallest/longest?" | pixel extent of each coloured bar |
| `bar_compare` | "Is the Mango bar taller than the Lemon bar?" | pixel extent comparison |
| `count_color` | "How many teal shapes are in the image?" | connected components of one colour |
| `line_final_highest` | "Which line ends highest at the right edge?" | pixel row of each line's last columns |
| `spatial_extreme` | "What is the colour of the leftmost shape?" | colour-mask centroids |

Variation axes: **3 difficulty levels** (more objects, smaller margins between the right answer and the
runner-up, more colours, up to 3 shape kinds), **vertical and horizontal bars**, random labels, titles,
colours, layouts and answer positions. Datasets are balanced across task types and levels.

## Validation evidence (what makes the answers trustworthy)

- **Independent verification:** `vtf/verify.py` never reads scene values, positions or the stored answer.
- **Ambiguity gates:** the right answer must beat the runner-up by a minimum pixel margin or the task is rejected.
- **Re-verification from disk:** `vtf verify` checks the image SHA-256 and re-runs the pixel verifier.
- **Tamper tests:** unit tests confirm a changed answer or a changed image is caught.
- **Determinism:** same seed gives identical images and answers (tested).
- **Sanity baselines:** the `oracle` model scores 100% and the `random` model scores near chance, which shows
  the scoring itself is sound.
- **Strict parser:** ambiguous model responses count as unparseable and are reported separately.
- **Statistics:** reports show 95% Wilson confidence intervals, never bare percentages.
- Stress run: 300 tasks generated, 300 kept, 0 verifier disagreements.

## Evaluating real models

No SDK needed (standard library only). Set environment variables, then run `evaluate`.

```bash
# Anthropic
export ANTHROPIC_API_KEY=...   VTF_MODEL=<model id>
python -m vtf evaluate --data data --model claude

# Any OpenAI-compatible vision endpoint
export VTF_BASE_URL=https://host/v1   VTF_API_KEY=...   VTF_MODEL=<model id>
python -m vtf evaluate --data data --model openai
```

Runs are **resumable** (finished tasks are skipped), and API failures are logged per task without stopping the run.
`python -m vtf report` then compares every model in `results/` side by side.

## Results

> Replace this section with the real numbers from `report.md` after running a real model.
> Sanity baselines on the 60-task sample in `report.md`: oracle 100%, random 22%.

## Limitations (honest)

- Synthetic charts and shapes only; real photographs are out of scope.
- Label text is not OCR'd: the verifier checks bar *layout order* rather than reading the text.
- The verifier shares the palette and the label order with the generator, so it is independent in
  *answer logic*, not in every assumption.
- Counting tasks assume shapes of one colour do not touch (enforced by the layout sampler).

## Roadmap

More task types (pie charts, tables, overlapping objects, occlusion), perturbations (noise, blur,
rotation) to measure robustness, and a coding-task twin for Challenge 01.

## Project layout

```
vtf/generators.py   scenes + renderer      vtf/verify.py     independent pixel verifier
vtf/pipeline.py     generate / re-verify   vtf/models.py     oracle, random, Claude, OpenAI-compatible
vtf/evaluate.py     run + strict scoring   vtf/report.py     report + gallery
tests/              unit and tamper tests  data/ results/    sample outputs
```

MIT licensed.
