#!/usr/bin/env python3
"""Maintainers: score the paper's stored predictions with score.py and write baselines.json."""
import argparse, glob, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent)); import score as S
MD = {"logreg": "Logistic regression", "rf": "Random forest", "hgb": "Gradient boosting", "cox_l2": "Penalised Cox model", "tabpfn": "TabPFN", "mofa": "MOFA+ with logistic regression", "mogonet": "MOGONET (own implementation)"}
def job(x):
    (t, f, m), d = x; ty = S.TASKS["tasks"][t]["admissible"] if f in ("concat", "all") else f.split("+"); e = S.truth(t); n = set(d.patient)
    cc = n != set(S.expected(e, ty, False)); full = n == set(S.expected(e, ty, True))
    return {"id": f"{m}-{f}", "task": t, "method": MD[m], "authors": "PedOmicsBench authors", "description": "Baseline from the paper." + ("" if not cc or full else " Scored on part of the patients."),
            "code_url": "", "external_data": "None", "data_types": ty, "complete_case": cc, "source": "baseline", **S.score(t, d)}
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results", type=Path); ap.add_argument("--jobs", type=int, default=1); a = ap.parse_args(); K = ["task", "features", "model"]
    u = pd.concat([pd.read_parquet(f) for f in glob.glob(str(a.results / "union_s*/predictions.parquet"))]).rename(columns={"pred": "prediction"}); v = pd.read_parquet(a.results / "survival/survival_predictions.parquet").rename(columns={"risk": "prediction"}); v["model"] = "cox_l2"
    X = [u[u.model.isin(MD)], v]
    for f in glob.glob(str(a.results / "upgrade/modern/*_predictions.parquet")) + glob.glob(str(a.results / "upgrade/modern/tab_*/*.parquet")):
        d = pd.read_parquet(f).rename(columns={"pred": "prediction"}); print(f, list(d.columns), d.model.unique() if "model" in d else "", file=sys.stderr); X.append(d)
    J = []
    for d in X:
        if "exclusion" in d: d = d[(d.exclusion == "strict") | ~d.task.str.startswith("T2")]
        for k, g in d.astype({c: str for c in K}).groupby(K):
            if k[2] in MD and k[0] in S.TASKS["tasks"] and (k[1] in ("concat", "all") or set(k[1].split("+")) <= set(S.TASKS["tasks"][k[0]]["admissible"])):
                g = g[["patient", "seed", "fold", "prediction"]].astype({"patient": str, "seed": int})
                if g.duplicated(["patient", "seed"]).any() or set(g.seed) != {42, 43, 44} or g.groupby("seed").patient.nunique().nunique() != 1: print("skip", k, len(g), sorted(set(g.seed)), file=sys.stderr); continue
                e = S.truth(k[0])
                for s, q in g.groupby("seed"): assert (e.loc[q.patient, f"fold_{s}"].to_numpy() == q.fold.astype(int).to_numpy()).all(), k
                J.append((k, g.drop(columns="fold")))
    with ProcessPoolExecutor(a.jobs) as ex: R = list(ex.map(job, sorted(J, key=lambda j: -len(j[1]))))
    R.sort(key=lambda r: (r["task"], -r["score"])); (S.ROOT / "baselines.json").write_text(json.dumps(R, indent=1)); print(len(R), "rows")
