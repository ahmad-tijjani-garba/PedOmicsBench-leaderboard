#!/usr/bin/env bash
# Usage: check_pr.sh <trusted main checkout> <pull request checkout> <base sha>
# The scorer always comes from main; the pull request supplies data files only.
set -euo pipefail
base=$1; pr=$2; sha=$3; out=${GITHUB_STEP_SUMMARY:-/dev/null}
files=$(git -C "$pr" -c core.quotePath=true diff --no-renames --name-only "$sha"...HEAD)
if ! grep -q '^"\?submissions/' <<<"$files"; then echo "No submission in this pull request." | tee -a "$out"; exit 0; fi
folders=$(grep '^submissions/' <<<"$files" | cut -d/ -f2 | sort -u || true)
if grep -qv '^submissions/[a-z0-9-]*/\(submission\.json\|predictions\.csv\)$' <<<"$files" || [ "$(wc -l <<<"$folders")" != 1 ]; then
  echo "**The submission was not accepted.** A pull request may only add submission.json and predictions.csv in one folder under submissions/." | tee -a "$out"; exit 1; fi
if [ -e "$base/submissions/$folders" ]; then echo "Note: this replaces the existing entry '$folders'. A maintainer must confirm that the same authors sent it." | tee -a "$out"; fi
if [ ! -d "$pr/submissions/$folders" ]; then echo "This pull request removes '$folders'." | tee -a "$out"; exit 0; fi
set +e; python "$base/scripts/score.py" check "$pr/submissions/$folders" > result.md; code=$?; set -e
cat result.md | tee -a "$out"; exit $code
