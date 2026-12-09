#!/bin/bash
# PreToolUse hook: block destructive git commands and merges before Claude runs them.
# Adapted from mattpocock/skills git-guardrails-claude-code (MIT, Copyright (c) 2026 Matt Pocock).
# Changed: plain `git push` is not blocked here; .claude/settings.json asks before it instead.

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command')

DANGEROUS_PATTERNS=(
  "git reset --hard"
  "reset --hard"
  "git clean -fd"
  "git clean -f"
  "git branch -D"
  "git checkout \."
  "git restore \."
  "push --force"
  "push -f( |$)"
  "gh pr merge"
)

for pattern in "${DANGEROUS_PATTERNS[@]}"; do
  if echo "$COMMAND" | grep -qE "$pattern"; then
    echo "BLOCKED: '$COMMAND' matches dangerous pattern '$pattern'. The user has prevented you from doing this." >&2
    exit 2
  fi
done

exit 0
