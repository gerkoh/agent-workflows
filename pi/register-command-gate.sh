#!/usr/bin/env bash
# Register this checkout as a Pi package, so Pi loads pi/extensions/command-gate.
# Run by the command-gate item in `just install pi`. Safe to run again: it only adds
# the checkout to "packages" in ~/.pi/agent/settings.json once, keeps every other
# setting, and backs the file up first. Then run /reload in Pi.
set -euo pipefail

command -v jq >/dev/null || { echo "command-gate: jq is required (edits ~/.pi/agent/settings.json)" >&2; exit 1; }
repo=$(cd "$(dirname "$0")/.." && pwd)
settings="$HOME/.pi/agent/settings.json"

if [[ -e $settings ]]; then
    if ! jq -e 'type == "object"' "$settings" >/dev/null 2>&1; then
        echo "$settings is not a JSON object; not touching it" >&2
        exit 1
    fi
    if jq -e --arg r "$repo" '(.packages // []) | any(. == $r or (type == "object" and .source == $r))' "$settings" >/dev/null; then
        echo "Already registered: $repo"
        exit 0
    fi
    cp "$settings" "$settings.bak.$(date +%Y%m%d-%H%M%S)"
    tmp=$(mktemp)
    jq --arg r "$repo" '.packages = ((.packages // []) + [$r])' "$settings" >"$tmp"
    mv "$tmp" "$settings"
else
    mkdir -p "$(dirname "$settings")"
    jq -n --arg r "$repo" '{packages: [$r]}' >"$settings"
fi
echo "Registered $repo in $settings (run /reload in Pi)"
