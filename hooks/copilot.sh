#!/bin/sh
# Prints the rules as JSON: Copilot ignores the plain text that Claude Code reads.
set -e
cd "$COPILOT_PLUGIN_ROOT"
printf '{"additionalContext":"'
{ echo "Plugin folder: $COPILOT_PLUGIN_ROOT"; cat hooks/preamble.md AGENTS.md; } |
  sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' -e 's/$/\\n/' | tr -d '\r\n'
printf '"}\n'
