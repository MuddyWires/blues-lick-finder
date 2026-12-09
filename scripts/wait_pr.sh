#!/usr/bin/env bash
# Wait for a PR's checks to appear and finish, then print them and the triage labels.
# Usage: scripts/wait_pr.sh <pr-number>. Exits 1 if a check failed or it times out (15 min).
set -euo pipefail
pr=$1
for _ in $(seq 1 60); do
  checks=$(gh pr checks "$pr" --json name,bucket 2>/dev/null || echo '[]')
  if [ "$checks" != "[]" ] && jq -e 'all(.bucket != "pending")' <<<"$checks" >/dev/null; then
    jq -r '.[] | "\(.name): \(.bucket)"' <<<"$checks"
    gh pr view "$pr" --json labels --jq '"labels: " + ([.labels[].name] | join(", "))'
    jq -e 'all(.bucket != "fail")' <<<"$checks" >/dev/null
    exit $?
  fi
  sleep 15
done
echo "checks still pending after 15 minutes" >&2
exit 1
