#!/usr/bin/env bash
# Show a status tracker (and its shared canvas) live in the browser.
#
#   webtrack.sh open  <tracker.md> [title]   start (or reuse) the server; prints the URL
#   webtrack.sh close <tracker.md>           stop the server this script started
#   webtrack.sh set   <tracker.md> <item> <status> [ref] [--note <text>]  change one row, found by item id
#   webtrack.sh skip  <tracker.md> <item> [--note <text>]               set <item> skipped
#   webtrack.sh add   <tracker.md> <item> <what> <status> [ref] [--note <text>]  add a row
#   webtrack.sh note  <tracker.md> <text>                  add a line under Notes ("C: ..." also into box C)
#   webtrack.sh box   <tracker.md> <id> key=value ...      edit one canvas box (key+=value appends)
#   webtrack.sh log   <tracker.md>                         what the user changed on the canvas since last time
#   webtrack.sh check <tracker.md>                         report rows the page cannot show
#   webtrack.sh sync  <tracker.md>                         rebuild the canvas status board from the table
#
# set, skip and add keep the table grouped by status and move the row's box on the
# canvas status board to its new column (see tracker_edit.py).
#
# The server (trackweb.py) runs detached, so it outlives the agent's shell. Its pid
# and port are remembered in <tracker.md>.web, so a second `open` reuses it.
# First start opens the page in the browser; set NO_BROWSER=1 to skip that.
set -euo pipefail

die() { echo "webtrack: $*" >&2; exit 1; }
abspath() { python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$1"; }  # absolute path even if it does not exist yet; works on macOS and Linux

cmd=${1:-}; file=${2:-}
[[ -n "$cmd" && -n "$file" ]] || die "usage: webtrack.sh open|close|set|skip|add|note|box|log|check|sync <tracker.md> ..."
file=$(abspath "$file")
state="$file.web"
here=$(dirname "$(abspath "$0")")

# True if the recorded server is still running and answering.
alive() {
    [[ -s "$state" ]] || return 1
    read -r pid port <"$state"
    kill -0 "$pid" 2>/dev/null && curl -s -o /dev/null -m 2 "http://localhost:$port/"
}

case "$cmd" in
set|skip|add|note|box|log|check|sync)
    exec python3 "$here/tracker_edit.py" "$cmd" "$file" "${@:3}"
    ;;
open)
    title=${3:-$(basename "$file" .md)}
    if [[ ! -e "$file" ]]; then
        mkdir -p "$(dirname "$file")"
        printf '%s\n\n| Item | What | Status | Ref |\n|------|------|--------|-----|\n\nNotes\n- (none yet)\n' \
            "$title" >"$file"
    fi
    if alive; then
        python3 "$here/tracker_edit.py" sync "$file" || true
        echo "http://localhost:$port/"
        exit 0
    fi
    log="$file.web.log"
    # Detached, so it outlives the agent's shell. setsid is Linux-only; nohup alone works on macOS.
    detach=(nohup); command -v setsid >/dev/null && detach=(setsid nohup)
    "${detach[@]}" python3 "$here/trackweb.py" "$file" --port "${PORT:-8765}" >"$log" 2>&1 </dev/null &
    for _ in $(seq 50); do
        line=$(grep -m1 '^http://' "$log" 2>/dev/null || true)
        [[ -n "$line" ]] && break
        sleep 0.2
    done
    [[ -n "$line" ]] || die "server did not start; see $log"
    url=${line%% *}
    port=${url#http://localhost:}; port=${port%/}
    pid=$(sed -E 's/.*pid: ([0-9]+).*/\1/' <<<"$line")
    echo "$pid $port" >"$state"
    python3 "$here/tracker_edit.py" sync "$file" || true   # the status board, now the server made the canvas
    if [[ -z "${NO_BROWSER:-}" ]]; then
        if grep -qi microsoft /proc/version 2>/dev/null; then
            explorer.exe "$url" >/dev/null 2>&1 || true   # WSL: Windows default browser
        elif command -v xdg-open >/dev/null; then
            xdg-open "$url" >/dev/null 2>&1 || true
        elif command -v open >/dev/null; then
            open "$url" >/dev/null 2>&1 || true
        fi
    fi
    echo "$url"
    ;;
close)
    [[ -s "$state" ]] || die "no server recorded for $file"
    read -r pid _ <"$state"
    if ps -p "$pid" -o args= 2>/dev/null | grep -q trackweb.py; then kill "$pid"; fi
    rm -f "$state"
    ;;
*)
    die "unknown command '$cmd' (open|close|set|skip|add|note|box|log|check|sync)"
    ;;
esac
