#!/usr/bin/env python3
"""Maintainers: write truth/ (labels, folds, batch variables, assays held) from a benchmark build."""
import argparse, json
from pathlib import Path
import pandas as pd
import pedomicsbench as pob
ap = argparse.ArgumentParser(); ap.add_argument("build"); ap.add_argument("out", type=Path); a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
b = pob.Benchmark(a.build); c = b.cohort; meta = {}
COL = {"cohort": "cohort", "library": "rna_library", "platform": "dna_platform", "array": "methyl_array"}
for n in b.tasks():
    t = b.task(n); d = pd.DataFrame(index=pd.Index(t.patients, name="patient")); s = t.kind == "survival"
    if s: d["time"], d["event"] = t.survival.time.round(6), t.survival.event
    else: d["label"] = t.labels
    for k in (42, 43, 44): d[f"fold_{k}"] = t.folds(k).reindex(d.index).astype(int)
    for k, v in COL.items(): d[k] = c.reindex(d.index)[v].fillna("missing")
    for m in b.modalities: d[f"has_{m}"] = d.index.isin(list(b.assayed(m))).astype(int)
    assert d.notna().all().all(), n
    meta[n] = {"kind": t.kind, "admissible": list(t.admissible), "n": len(d), **({"deaths": int(d.event.sum())} if s else {"classes": sorted(set(d.label))})}
    if t.admissible: d.to_csv(a.out / f"{n}.csv.gz", compression={"method": "gzip", "mtime": 0})
(a.out / "tasks.json").write_text(json.dumps({"version": "0.8.6", "seeds": [42, 43, 44], "tasks": meta}, indent=1))
