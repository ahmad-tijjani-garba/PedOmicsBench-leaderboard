# PedOmicsBench leaderboard

Scores for [PedOmicsBench](https://doi.org/10.5281/zenodo.25529864), a multi-omics benchmark for paediatric cancer. Every
score is shown next to what batch variables alone achieve on the same patients.

- **Leaderboard:** https://ahmad-tijjani-garba.github.io/PedOmicsBench-leaderboard/
- **Submit a method:** [RULES.md](RULES.md)

| Path | Contents |
|---|---|
| `submissions/` | one folder per submitted method |
| `baselines.json` | scores of the paper's models, made by `scripts/make_baselines.py` |
| `truth/` | labels, folds, batch variables and data types held, from benchmark version 0.8.6 |
| `scripts/score.py` | the checker and scorer |
| `verified.json` | names of the submissions a maintainer has reproduced |
| `site/` | the web page |

Maintainers: read each pull request's check summary, look at the description and code link, then merge. Merging to `main`
scores everything again and publishes the page. To mark an entry as verified, add its folder name to `verified.json`.

Code is under the BSD 3-Clause licence. Data in `truth/`, derived from OpenPedCan (CC0), and submissions are under CC BY 4.0.
