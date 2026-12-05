import json
import os
import subprocess
import sys
import shutil
import tempfile
import unittest

from vtf.evaluate import evaluate, parse_response
from vtf.harbor_export import export_harbor
from vtf.models import Oracle, RandomBaseline
from vtf.pipeline import generate_dataset, load_tasks, verify_dataset


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.data = os.path.join(cls.tmp, "d")
        cls.stats = generate_dataset(45, 7, cls.data, log=lambda *_: None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_all_tasks_kept_and_balanced(self):
        tasks = load_tasks(self.data)
        self.assertEqual(len(tasks), 45)
        self.assertEqual({t["type"] for t in tasks}, {"bar_tallest", "bar_compare", "count_color",
                                                      "line_final_highest", "spatial_extreme"})
        self.assertEqual({t["level"] for t in tasks}, {"easy", "medium", "hard"})

    def test_verifier_agrees_with_construction(self):
        res = verify_dataset(self.data)
        self.assertEqual(res["problems"], [])

    def test_deterministic_given_seed(self):
        other = os.path.join(self.tmp, "d2")
        generate_dataset(45, 7, other, log=lambda *_: None)
        a = [(t["id"], t["image_sha256"], t["answer"]) for t in load_tasks(self.data)]
        b = [(t["id"], t["image_sha256"], t["answer"]) for t in load_tasks(other)]
        self.assertEqual(a, b)

    def test_tampered_answer_is_caught(self):
        bad = os.path.join(self.tmp, "bad")
        shutil.copytree(self.data, bad)
        tasks = load_tasks(bad)
        t = tasks[0]
        t["answer"] = "no" if t["answer"] == "yes" else (t["options"][-1] if t["options"] and t["options"][-1] != t["answer"] else "zzz")
        with open(os.path.join(bad, "tasks.jsonl"), "w") as f:
            f.write("\n".join(json.dumps(x) for x in tasks))
        self.assertTrue(verify_dataset(bad)["problems"])

    def test_tampered_image_is_caught(self):
        bad = os.path.join(self.tmp, "bad_img")
        shutil.copytree(self.data, bad)
        t = load_tasks(bad)[0]
        with open(os.path.join(bad, t["image"]), "ab") as f:
            f.write(b"x")
        self.assertIn("image hash changed", str(verify_dataset(bad)["problems"]))

    def test_harbor_export_layout_and_grading(self):
        out = os.path.join(self.tmp, "h")
        self.assertEqual(export_harbor(self.data, out, 5), 5)
        t = load_tasks(self.data)[0]
        root = os.path.join(out, t["id"])
        for rel in ("task.toml", "instruction.md", "environment/Dockerfile", "environment/image.png",
                    "tests/test.sh", "tests/check.py", "tests/expected.json", "solution/solve.sh"):
            self.assertTrue(os.path.exists(os.path.join(root, rel)), rel)
        ans = os.path.join(self.tmp, "answer.txt")
        check = os.path.join(root, "tests", "check.py")
        for text, want in ((str(t["answer"]), "1"), ("definitely wrong 99", "0")):
            with open(ans, "w") as f:
                f.write(text)
            got = subprocess.run([sys.executable, check, ans], capture_output=True, text=True).stdout.strip()
            self.assertEqual(got, want)

    def test_oracle_perfect_random_near_chance(self):
        out = os.path.join(self.tmp, "o.jsonl")
        rows = evaluate(self.data, Oracle(), out, log=lambda *_: None)
        self.assertTrue(all(r["correct"] for r in rows))
        rows = evaluate(self.data, RandomBaseline(1), os.path.join(self.tmp, "r.jsonl"), log=lambda *_: None)
        self.assertLess(sum(r["correct"] for r in rows) / len(rows), 0.6)


class TestParsing(unittest.TestCase):
    def test_choice(self):
        t = {"answer_type": "choice", "options": ["Apple", "Mango"]}
        self.assertEqual(parse_response(t, "The answer is Mango."), "Mango")
        self.assertIsNone(parse_response(t, "Apple or Mango?"))
        self.assertIsNone(parse_response(t, "no idea"))

    def test_yesno_and_int(self):
        self.assertEqual(parse_response({"answer_type": "yesno"}, "Yes."), "yes")
        self.assertEqual(parse_response({"answer_type": "int"}, "There are 7 shapes"), 7)
        self.assertEqual(parse_response({"answer_type": "int"}, "three"), 3)


if __name__ == "__main__":
    unittest.main()
