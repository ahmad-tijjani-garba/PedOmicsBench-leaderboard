import json, shutil, sys, tempfile, unittest
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import score as S
EX = json.loads((S.ROOT / "examples/submission.json").read_text())


def cidx(t, e, r):
    c = p = 0
    for i in range(len(t)):
        for j in range(len(t)):
            if e[i] and t[j] > t[i]: p += 1; c += (r[i] > r[j]) + .5 * (r[i] == r[j])
    return c / p


class Scoring(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()); self.f = self.dir / "my-method"; self.f.mkdir()
        self.addCleanup(shutil.rmtree, self.dir)

    def make(self, task="T2_medulloblastoma", types=("cnv", "snv"), pred=None, meta=None, edit=None, complete=False):
        t = S.truth(task); p = S.expected(t, list(types), complete); surv = S.TASKS["tasks"][task]["kind"] == "survival"
        v = pred if pred is not None else (-t.time.astype(float) if surv else t.label)
        d = pd.concat([pd.DataFrame({"task": task, "patient": p, "seed": s, "prediction": v.loc[p].to_numpy()}) for s in S.SEEDS])
        if edit: d = edit(d)
        d.to_csv(self.f / "predictions.csv", index=False)
        m = {**EX, "tasks": {task: {"data_types": list(types), "complete_case": complete}}, **(meta or {})}
        (self.f / "submission.json").write_text(json.dumps(m)); return self.f

    def bad(self, text, **k):
        with self.assertRaisesRegex(S.Invalid, text): S.read(self.make(**k))

    def test_perfect(self):
        r = S.run(self.make())[0]; self.assertEqual(r["score"], 1.0); self.assertGreater(r["margin_ci"][0], 0); self.assertEqual(r["source"], "submitted")
        self.assertEqual(S.run(self.make("T3_medulloblastoma", ("rna",)))[0]["score"], 1.0)

    def test_batch_alone_has_no_margin(self):
        t = S.truth("T2_medulloblastoma"); r = S.run(self.make(pred=pd.Series(t.label.mode()[0], t.index)))[0]
        self.assertLessEqual(r["margin"], 0)

    def test_metrics(self):
        g = np.random.default_rng(1); y, p = g.choice(list("abc"), 60), g.choice(list("abc"), 60)
        self.assertAlmostEqual(S.balacc(y, p, np.ones((1, 60)))[0], np.mean([(p[y == c] == c).mean() for c in "abc"]))
        t, e, r = g.integers(1, 20, 50).astype(float), g.integers(0, 2, 50), g.integers(0, 6, 50).astype(float)
        self.assertAlmostEqual(S.cindex(t, e, r, np.ones((1, 50)))[0], cidx(t, e, r))
        w = g.integers(0, 3, 50); k = np.repeat(np.arange(50), w)      # a weight is the same as repeating the patient
        self.assertAlmostEqual(S.cindex(t, e, r, w[None].astype(float))[0], cidx(t[k], e[k], r[k]))

    def test_rules(self):
        self.bad("set the labels", types=("rna",))
        self.bad("no admissible", meta={"tasks": {"T2_ependymoma": {"data_types": ["rna"]}}})
        self.bad("1 patients missing", edit=lambda d: d[~((d.patient == d.patient.iloc[0]) & (d.seed == 43))])
        self.bad("Duplicate", edit=lambda d: pd.concat([d, d.head(1)]))
        self.bad("Seeds", edit=lambda d: d[d.seed != 44])
        self.bad("unknown class", edit=lambda d: d.assign(prediction="Group 9"))
        self.bad("finite", task="T3_medulloblastoma", types=("rna",), edit=lambda d: d.assign(prediction="inf"))
        self.bad("not expected", complete=True, edit=lambda d: pd.concat([d, d.head(3).assign(patient=["x", "y", "z"])]))
        self.bad("https", meta={"code_url": "javascript:alert(1)"})
        self.bad("rules_confirmed", meta={"rules_confirmed": False})
        self.bad("unknown fields", meta={"score": 1})
        self.bad("benchmark_version", meta={"benchmark_version": "0.8.5"})
        self.make(); (self.f / "run.py").write_text(""); self.assertRaises(S.Invalid, S.read, self.f)

    def test_baselines_complete(self):
        b = json.loads((S.ROOT / "baselines.json").read_text()); done = {r["task"] for r in b}
        self.assertEqual(done, {t for t, v in S.TASKS["tasks"].items() if v["admissible"]})


if __name__ == "__main__":
    unittest.main()
