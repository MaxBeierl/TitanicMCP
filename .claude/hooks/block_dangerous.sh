#!/usr/bin/env bash
# This script was written by Claude Code.
# PreToolUse hook: block dangerous Bash commands and edits to sensitive files.
# Exit 2 = block the tool call; stderr is fed back to Claude.
set -u

input=$(cat)
tool=$(jq -r '.tool_name' <<<"$input")

block() {
  echo "Blocked by .claude/hooks/block_dangerous.sh: $1" >&2
  exit 2
}

case "$tool" in
Bash)
  cmd=$(jq -r '.tool_input.command // ""' <<<"$input")

  patterns=(
    'rm[[:space:]]+(-[a-zA-Z]*[rf][a-zA-Z]*[[:space:]]+)+(/|~|\$HOME|\*|\.)([[:space:]]|$)|destructive rm (root, home, cwd or wildcard)'
    'git[[:space:]]+push[[:space:]].*(--force|-f)([[:space:]]|$)|force push'
    'git[[:space:]]+reset[[:space:]]+--hard|git reset --hard'
    'git[[:space:]]+clean[[:space:]]+-[a-zA-Z]*f|git clean -f'
    '(^|[;&|[:space:]])sudo[[:space:]]|sudo'
    '(curl|wget)[^|]*\|[[:space:]]*(sudo[[:space:]]+)?(ba|z)?sh|piping a download into a shell'
    'chmod[[:space:]]+(-R[[:space:]]+)?777|chmod 777'
    'drop[[:space:]]+(table|database|schema)|SQL DROP statement'
    'truncate[[:space:]]+table|SQL TRUNCATE'
    'mkfs|dd[[:space:]]+.*of=/dev/|disk-destroying command'
    '>[[:space:]]*/dev/sd|writing to a raw disk'
  )
  for entry in "${patterns[@]}"; do
    regex=${entry%|*}
    reason=${entry##*|}
    if grep -Eiq -- "$regex" <<<"$cmd"; then
      block "$reason. Ask the user to run it themselves if it is really needed."
    fi
  done

  # Shell-level access to secrets / the DuckDB data files.
  if grep -Eq '(^|[[:space:]/])\.env([[:space:]]|$|\.)|id_rsa|id_ed25519|\.pem([[:space:]]|$)' <<<"$cmd"; then
    block "command touches a secrets file (.env, SSH key, .pem)."
  fi
  ;;

Write | Edit | NotebookEdit)
  path=$(jq -r '.tool_input.file_path // .tool_input.notebook_path // ""' <<<"$input")
  if grep -Eq '(^|/)\.env(\..*)?$|(^|/)\.git/|(^|/)uv\.lock$|\.pem$|id_rsa|id_ed25519|(^|/)\.venv/' <<<"$path"; then
    block "editing '$path' is not allowed (secrets, .git, uv.lock or .venv). Use the proper tool, e.g. 'uv add', instead."
  fi
  ;;
esac

exit 0
