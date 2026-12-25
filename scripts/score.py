#!/usr/bin/env python3
"""Check and score PedOmicsBench submissions. Reads data files only: no submitted code is ever run.

  python scripts/score.py check submissions/<folder>     check and score one submission
  python scripts/score.py all --out site/data.json       score every submission and add the baselines

Scoring follows pedomicsbench.evaluate(): the metric is computed in every fold, then averaged over folds and seeds.
Batch-only references use the same patients and folds. The margin's interval is a paired patient bootstrap."""
from __future__ import annotations
import argparse, json, math, re, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TASKS = json.loads((ROOT / "truth/tasks.json").read_text(encoding="utf8"))
SEEDS, BOOT, MAX_MB = (42, 43, 44), 1000, 25
REFS = {"cohort": "Cohort", "library": "RNA library", "platform": "DNA platform", "array": "Methylation array"}
TEXT = {"method": 60, "authors": 200, "description": 600, "code_url": 300, "external_data": 400}


class Invalid(Exception):
    """The submission breaks a rule; the message says which."""


def truth(task: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / f"truth/{task}.csv.gz", dtype={"patient": str, "label": str}, keep_default_na=False,
                       na_values={"time": [""], "event": [""]}).set_index("patient")


def expected(t: pd.DataFrame, types: list[str], complete: bool) -> pd.Index:
    h = t[[f"has_{m}" for m in types]].astype(bool)
    return t.index[h.all(axis=1) if complete else h.any(axis=1)]


# ---------------------------------------------------------------- reading a submission
def read(folder: Path) -> tuple[dict, pd.DataFrame]:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,48}", folder.name):
        raise Invalid("Folder name: use 3 to 49 lower-case letters, digits or hyphens.")
    names = {p.name for p in folder.iterdir()}
    if names != {"submission.json", "predictions.csv"}:
        raise Invalid(f"The folder must hold exactly submission.json and predictions.csv; found {sorted(names)}.")
    for p in folder.iterdir():
        if p.is_symlink() or not p.is_file():
            raise Invalid(f"{p.name} must be an ordinary file.")
        if p.stat().st_size > MAX_MB * 2**20:
            raise Invalid(f"{p.name} is larger than {MAX_MB} MB.")
    try:
        m = json.loads((folder / "submission.json").read_text(encoding="utf8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise Invalid(f"submission.json is not valid JSON: {e}")
    if not isinstance(m, dict):
        raise Invalid("submission.json must be an object.")
    unknown = set(m) - set(TEXT) - {"tasks", "rules_confirmed", "benchmark_version"}
    if unknown:
        raise Invalid(f"submission.json has unknown fields: {sorted(unknown)}.")
    for k, n in TEXT.items():
        if not isinstance(m.get(k), str) or not m[k].strip():
            raise Invalid(f"submission.json: '{k}' is required (text).")
        if len(m[k]) > n or any(ord(c) < 32 for c in m[k]):
            raise Invalid(f"submission.json: '{k}' must be one line of at most {n} characters.")
    if not re.fullmatch(r"https://[^\s\"'<>]+", m["code_url"]):
        raise Invalid("submission.json: 'code_url' must be an https link to the code.")
    if m.get("benchmark_version") != TASKS["version"]:
        raise Invalid(f"submission.json: 'benchmark_version' must be \"{TASKS['version']}\".")
    if m.get("rules_confirmed") is not True:
        raise Invalid("submission.json: set 'rules_confirmed' to true after reading RULES.md.")
    if not isinstance(m.get("tasks"), dict) or not m["tasks"]:
        raise Invalid("submission.json: 'tasks' must name at least one task.")
    for t, v in m["tasks"].items():
        if t not in TASKS["tasks"]:
            raise Invalid(f"Unknown task '{t}'.")
        ok = TASKS["tasks"][t]["admissible"]
        if not ok:
            raise Invalid(f"{t} has no admissible data type under strict exclusion, so it is not scored.")
        ty = v.get("data_types") if isinstance(v, dict) else None
        if not isinstance(ty, list) or not ty or not all(isinstance(x, str) for x in ty) or len(set(ty)) != len(ty):
            raise Invalid(f"{t}: 'data_types' must list the data types used, each once.")
        if set(ty) - set(ok):
            raise Invalid(f"{t}: {sorted(set(ty) - set(ok))} set the labels or are unknown. Allowed: {ok}.")
        if set(v) - {"data_types", "complete_case"} or not isinstance(v.get("complete_case", False), bool):
            raise Invalid(f"{t}: only 'data_types' and 'complete_case' (true or false) are allowed.")
    try:
        d = pd.read_csv(folder / "predictions.csv", dtype=str, keep_default_na=False)
    except Exception as e:
        raise Invalid(f"predictions.csv cannot be read: {e}")
    if list(d.columns) != ["task", "patient", "seed", "prediction"]:
        raise Invalid("predictions.csv must have the columns task,patient,seed,prediction in this order.")
    if set(d.task) != set(m["tasks"]):
        raise Invalid(f"predictions.csv and submission.json name different tasks: {sorted(set(d.task) ^ set(m['tasks']))[:5]}.")
    if set(d.seed) != {str(s) for s in SEEDS}:
        raise Invalid(f"Seeds must be exactly {SEEDS}.")
    d["seed"] = d.seed.astype(int)
    if d.duplicated(["task", "patient", "seed"]).any():
        r = d[d.duplicated(["task", "patient", "seed"])].iloc[0]
        raise Invalid(f"Duplicate prediction: {r.task}, {r.patient}, seed {r.seed}.")
    for t, v in m["tasks"].items():
        tr = truth(t); need = set(expected(tr, v["data_types"], v.get("complete_case", False)))
        for s, g in d[d.task == t].groupby("seed"):
            miss, extra = need - set(g.patient), set(g.patient) - need
            if miss or extra:
                raise Invalid(f"{t}, seed {s}: {len(miss)} patients missing and {len(extra)} not expected "
                              f"(examples: {sorted(miss)[:2] + sorted(extra)[:2]}). Every patient with a declared data type needs one prediction.")
        if set(d[d.task == t].seed) != set(SEEDS):
            raise Invalid(f"{t}: predictions are needed for seeds {SEEDS}.")
        p = d.loc[d.task == t, "prediction"]
        if TASKS["tasks"][t]["kind"] == "classification":
            bad = set(p) - set(TASKS["tasks"][t]["classes"])
            if bad:
                raise Invalid(f"{t}: unknown class {sorted(bad)[0][:60]!r}. Use the class names in truth/tasks.json.")
        elif not np.isfinite(pd.to_numeric(p, errors="coerce")).all():
            raise Invalid(f"{t}: risks must be finite numbers (higher = earlier death).")
    return m, d


# ---------------------------------------------------------------- scoring
def balacc(y, p, W):
    """Mean per-class recall for each row of patient weights W."""
    hit, s, n = (y == p).astype(float), np.zeros(len(W)), np.zeros(len(W))
    for c in np.unique(y):
        k = y == c; w = W[:, k].sum(1); ok = w > 0
        s[ok] += (W[:, k] @ hit[k])[ok] / w[ok]; n += ok
    return np.where(n > 0, s / np.maximum(n, 1), np.nan)


def cindex(time, event, risk, W):
    """Harrell's C-index for each row of patient weights W; ties in risk count 0.5."""
    later = (time[None] > time[:, None]) & (event[:, None] == 1)
    conc = later * ((risk[:, None] > risk[None]) + 0.5 * (risk[:, None] == risk[None]))
    den = ((W @ later) * W).sum(1); num = ((W @ conc) * W).sum(1)
    return np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)


def reference(ltr, ytr, lte, surv):
    """The loader's rule: one batch variable, class-balanced (survival: deaths per patient-year)."""
    if surv:
        g = ytr.groupby(ltr.to_numpy())[["event", "time"]].sum()
        return lte.map((g.event + .5) / (g.time + 1)).fillna((ytr.event.sum() + .5) / (ytr.time.sum() + 1)).to_numpy(float)
    tab = pd.crosstab(ltr.to_numpy(), ytr.to_numpy(), normalize="columns")
    return lte.map(tab.idxmax(axis=1)).fillna(ytr.mode()[0]).to_numpy(str)


def score(task: str, d: pd.DataFrame, boot: int = BOOT) -> dict:
    """d: patient, seed, prediction."""
    t = truth(task); surv = TASKS["tasks"][task]["kind"] == "survival"; pats = pd.Index(sorted(set(d.patient)))
    if surv:
        t["time"], t["event"] = t.time.astype(float), t.event.astype(int)
    W = np.vstack([np.ones(len(pats)), np.random.default_rng(0).multinomial(len(pats), np.full(len(pats), 1 / len(pats)), size=boot)]).astype(np.float64)
    acc: dict[str, list] = {}
    for s, g in d.groupby("seed"):
        pr = g.set_index("patient").prediction; sub = t.loc[pr.index]; per: dict[str, list] = {}
        for f in sorted(sub[f"fold_{s}"].unique()):
            te = sub.index[sub[f"fold_{s}"] == f]; tr = sub.index[sub[f"fold_{s}"] != f]; w = W[:, pats.get_indexer(te)]
            P = {"model": pr[te].to_numpy(float) if surv else pr[te].to_numpy(str)}
            y = sub[["time", "event"]] if surv else sub["label"]
            P["none"] = np.zeros(len(te)) if surv else np.full(len(te), y.loc[tr].mode()[0])
            for r in REFS:
                if sub.loc[tr, r].nunique() > 1:
                    P[r] = reference(sub.loc[tr, r], y.loc[tr], sub.loc[te, r], surv)
            for k, p in P.items():
                per.setdefault(k, []).append(cindex(sub.time[te].to_numpy(), sub.event[te].to_numpy(), p, w) if surv
                                             else balacc(sub.label[te].to_numpy(str), p, w))
        for k, v in per.items():
            acc.setdefault(k, []).append(np.nanmean(v, axis=0))
    M = {k: np.mean(v, axis=0) for k, v in acc.items()}
    refs = {k: float(v[0]) for k, v in M.items() if k != "model"}
    best = max(refs, key=refs.get); lo, hi = np.nanpercentile((M["model"] - M[best])[1:], [2.5, 97.5])
    a, b = np.nanpercentile(M["model"][1:], [2.5, 97.5]); r = lambda x: round(float(x), 6)
    return {"score": r(M["model"][0]), "score_ci": [r(a), r(b)], "n": len(pats), "reference": REFS.get(best, "No information" if surv else "Majority class"),
            "reference_score": r(refs[best]), "margin": r(M["model"][0] - refs[best]), "margin_ci": [r(lo), r(hi)]}


def run(folder: Path) -> list[dict]:
    m, d = read(folder); out = []
    ver = json.loads((ROOT / "verified.json").read_text(encoding="utf8"))
    for t, v in m["tasks"].items():
        out.append({"id": folder.name, "task": t, "method": m["method"], "authors": m["authors"], "description": m["description"], "code_url": m["code_url"],
                    "external_data": m["external_data"], "data_types": v["data_types"], "complete_case": v.get("complete_case", False),
                    "source": "verified" if folder.name in ver else "submitted", **score(t, d[d.task == t])})
    return out


def table(rows):
    L = ["| Task | Data | Patients | Score | Best batch reference | Margin (95% interval) |", "|---|---|---|---|---|---|"]
    for q in rows:
        L.append(f"| {q['task']} | {'+'.join(q['data_types'])} | {q['n']:,} | {q['score']:.3f} | {q['reference_score']:.3f} ({q['reference']}) | {q['margin']:+.3f} [{q['margin_ci'][0]:.3f}, {q['margin_ci'][1]:.3f}] |")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("check"); c.add_argument("folder", type=Path)
    a = sp.add_parser("all"); a.add_argument("--out", type=Path, required=True); a = ap.parse_args()
    if a.cmd == "check":
        try:
            print("**The submission is valid.**\n\n" + table(run(a.folder)))
        except Invalid as e:
            print(f"**The submission was not accepted.** {e}"); return 1
        return 0
    rows = json.loads((ROOT / "baselines.json").read_text(encoding="utf8"))
    for f in sorted(p for p in (ROOT / "submissions").iterdir() if p.is_dir()):
        try:
            rows += run(f)
        except Invalid as e:
            print(f"{f.name}: {e}"); return 1
    a.out.write_text(json.dumps({"version": TASKS["version"], "tasks": TASKS["tasks"], "rows": rows}, separators=(",", ":")), encoding="utf8")
    print(len(rows), "rows"); return 0


if __name__ == "__main__":
    sys.exit(main())
