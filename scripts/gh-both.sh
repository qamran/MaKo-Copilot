#!/usr/bin/env bash
# Run one `gh` command against both GitHub repos so issues stay mirrored.
#   scripts/gh-both.sh issue comment 22 --body "..."
#   scripts/gh-both.sh issue close 22 --reason completed
#   scripts/gh-both.sh issue create --title "..." --body-file f.md --milestone "Phase 3: Advanced RAG" --label phase-3,enhancement
# For `issue create`, it checks that both repos assigned the same issue number.
set -euo pipefail

REPOS=(
  "qamran/sprint2_project"
  "TuringCollegeSubmissions/qshahz-AE.AFA.updated0209.2.5"
)

outputs=()
for repo in "${REPOS[@]}"; do
  out=$(gh "$@" -R "$repo")
  echo "[$repo] $out"
  outputs+=("$out")
done

if [[ "${1:-}" == "issue" && "${2:-}" == "create" ]]; then
  first=${outputs[0]##*/}
  second=${outputs[1]##*/}
  if [[ "$first" != "$second" ]]; then
    echo "ERROR: issue numbers differ (#$first vs #$second); fix by hand before referencing them" >&2
    exit 1
  fi
fi
