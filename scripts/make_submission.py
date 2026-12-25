"""Turn pedomicsbench reports into a submission folder.

    import pedomicsbench as pob
    from make_submission import write
    bench = pob.Benchmark("build/v15_v86")
    reports = [pob.evaluate(bench.task("T2_medulloblastoma"), fit_predict, ["cnv", "snv"])]
    write(reports, "submissions/my-method", method="My method", authors="A. Author, University",
          description="What the model is and how it was tuned.", code_url="https://github.com/me/my-method",
          external_data="None", rules_confirmed=True)
"""
import json
from pathlib import Path
import pandas as pd


def write(reports, folder, *, method, authors, description, code_url, external_data, rules_confirmed, complete_case=False):
    for r in reports:
        if r.exclusion != "strict":
            raise ValueError(f"{r.task} was run under '{r.exclusion}' exclusion; the leaderboard needs 'strict'.")
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    pd.concat([r.predictions.assign(task=r.task) for r in reports])[["task", "patient", "seed", "prediction"]].to_csv(folder / "predictions.csv", index=False)
    (folder / "submission.json").write_text(json.dumps({
        "method": method, "authors": authors, "description": description, "code_url": code_url, "external_data": external_data,
        "benchmark_version": "0.8.6", "rules_confirmed": rules_confirmed,
        "tasks": {r.task: {"data_types": list(r.modalities), "complete_case": complete_case} for r in reports}}, indent=2), encoding="utf8")
