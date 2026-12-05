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
        m = re.findall(r"\b(yes|no)\b", t)
        return m[0] if len(set(m)) == 1 else None
    if at == "int":
        m = re.search(r"-?\d+", t)
        if m:
            return int(m.group())
        w = [NUMBER_WORDS[x] for x in re.findall(r"[a-z]+", t) if x in NUMBER_WORDS]
        return w[0] if len(set(w)) == 1 else None
    found = {o for o in exp["options"] if re.search(r"\b" + re.escape(o.lower()) + r"\b", t)}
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
