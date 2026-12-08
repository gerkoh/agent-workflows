#!/usr/bin/env bash
# Show a status tracker file live, and scrollable, in a sibling Herdr pane.
#
#   trackstatus.sh open  <tracker.md> [title]   open (or reuse) the pane; prints its pane id
#   trackstatus.sh close <tracker.md>           close the pane this script opened
#   trackstatus.sh view  <tracker.md>           what the pane runs (not called directly)
#
# The pane runs `less` on the tracker, so it scrolls (arrows, PgUp/PgDn, g/G,
# /search). A background loop in the same pane presses `R` in less whenever the
# file changes, which reloads it without losing the scroll position. Editing the
# file is the whole update mechanism. The pane id is remembered in
# <tracker.md>.pane, so a second `open` reuses the pane instead of stacking new ones.
set -euo pipefail

die() { echo "trackstatus: $*" >&2; exit 1; }
abspath() { python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$1"; }  # absolute path even if it does not exist yet; works on macOS and Linux

[[ "${HERDR_ENV:-}" == 1 ]] || die "not running inside a Herdr pane"
command -v herdr >/dev/null || die "herdr CLI not on PATH"

cmd=${1:-}; file=${2:-}
[[ -n "$cmd" && -n "$file" ]] || die "usage: trackstatus.sh open|close|view <tracker.md> [title]"
file=$(abspath "$file")
state="$file.pane"
self=$(abspath "$0")
json() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

# Foreground command lines of a pane, space-joined; empty if the pane is gone.
foreground() {
    herdr pane process-info --pane "$1" 2>/dev/null \
        | json "' '.join(p['cmdline'] for p in d['result']['process_info']['foreground_processes'])" \
        2>/dev/null || true
}

case "$cmd" in
view)
    # Runs inside the status pane. less shows a private copy: editors may replace
    # the tracker with a new file, and less would keep reading the old one. The
    # copy is overwritten in place (same file), then key R makes less reread it.
    copy="$file.view"
    cat "$file" >"$copy"
    (
        last=$(cksum <"$file" 2>/dev/null || true)   # content, not mtime: same on macOS and Linux
        while sleep 2; do
            now=$(cksum <"$file" 2>/dev/null) || break
            if [[ "$now" != "$last" ]]; then
                last=$now
                cat "$file" >"$copy"
                herdr pane send-text "$HERDR_PANE_ID" R >/dev/null 2>&1 || break
            fi
        done
    ) &
    watcher=$!
    trap 'kill "$watcher" 2>/dev/null || true' EXIT
    less -S -c "$copy"
    ;;
open)
    title=${3:-$(basename "$file" .md)}
    if [[ ! -e "$file" ]]; then
        mkdir -p "$(dirname "$file")"
        printf '%s\n\n| Item | What | Status | Ref |\n|------|------|--------|-----|\n\nNotes\n- (none yet)\n' \
            "$title" >"$file"
    fi
    viewer="bash '$self' view '$file'"
    id=""
    if [[ -s "$state" ]] && herdr pane get "$(<"$state")" >/dev/null 2>&1; then
        id=$(<"$state")
        running=$(foreground "$id")
        if [[ "$running" == *"view $file"* ]]; then
            echo "$id"
            exit 0
        fi
        # Back at a shell prompt (e.g. the user quit less): reuse the pane.
        # Anything else in the foreground: leave it alone, open a new pane.
        shells=$(echo "$running" | tr ' ' '\n' | grep -cvE '^(-?(ba|z|fi)?sh|/[^ ]*/(ba|z|fi)?sh)?$' || true)
        [[ "$shells" -eq 0 ]] || id=""
    fi
    if [[ -z "$id" ]]; then
        # Always below the caller (the user's preference), full width so the table
        # fits; the caller keeps 70% of the height.
        id=$(herdr pane split --current --direction down --ratio 0.7 --cwd "$PWD" --no-focus \
            | json "d['result']['pane']['pane_id']")
        herdr pane rename "$id" "status: $title" >/dev/null 2>&1 || true
    fi
    herdr pane run "$id" "$viewer" >/dev/null
    herdr pane wait-output "$id" --match "$(head -n1 "$file" | cut -c1-40)" --timeout 15000 >/dev/null \
        || die "pane $id did not show $file"
    echo "$id" >"$state"
    echo "$id"
    ;;
close)
    [[ -s "$state" ]] || die "no pane recorded for $file"
    herdr pane close "$(<"$state")" >/dev/null 2>&1 || true
    rm -f "$state" "$file.view"
    ;;
*)
    die "unknown command '$cmd' (open|close|view)"
    ;;
esac
