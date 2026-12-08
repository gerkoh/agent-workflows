#!/usr/bin/env bash
# Open a side Claude session in a sibling Herdr pane, primed with this session's context.
#
#   sidetrack.sh open  [--focus TEXT] [--direction right|down|tab] [--brief-dir DIR]
#   sidetrack.sh close <pane_id>
#
# Reads the calling session's transcript (CLAUDE_CODE_SESSION_ID), writes a brief
# with brief.py, then starts `claude --append-system-prompt-file <brief>` in a new
# pane. The main thread's context only grows by this command's one-line output.
set -euo pipefail

die() { echo "sidetrack: $*" >&2; exit 1; }
here=$(dirname "$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$0")")
json() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

[[ "${HERDR_ENV:-}" == 1 ]] || die "not running inside a Herdr pane"
command -v herdr >/dev/null || die "herdr CLI not on PATH"

cmd=${1:-}; shift || true
case "$cmd" in
open)
    focus="" direction="" brief_dir="${TMPDIR:-/tmp}"
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --focus) focus=$2; shift 2 ;;
            --direction) direction=$2; shift 2 ;;
            --brief-dir) brief_dir=$2; shift 2 ;;
            *) die "unknown option $1" ;;
        esac
    done
    sid=${CLAUDE_CODE_SESSION_ID:-}
    [[ -n "$sid" ]] || die "CLAUDE_CODE_SESSION_ID not set (not called from Claude Code?)"
    transcript=$(ls -t "$HOME"/.claude/projects/*/"$sid".jsonl 2>/dev/null | head -n1)
    [[ -n "$transcript" ]] || die "no transcript for session $sid"

    mkdir -p "$brief_dir"
    brief="$brief_dir/sidetrack-$(date +%Y%m%d-%H%M%S).md"
    python3 "$here/brief.py" "$transcript" "$brief" --main-pane "${HERDR_PANE_ID:-?}" --focus "$focus"

    # Geometry: wide caller -> right, otherwise down (herdr skill guidance).
    if [[ -z "$direction" ]]; then
        width=$(herdr pane layout --current | json "[p for p in d['result']['layout']['panes'] if p['pane_id']=='$HERDR_PANE_ID'][0]['rect']['width']")
        (( width >= 160 )) && direction=right || direction=down
    fi
    if [[ "$direction" == tab ]]; then
        id=$(herdr tab create --workspace "$HERDR_WORKSPACE_ID" --cwd "$PWD" --label sidetrack \
            | json "d['result']['root_pane']['pane_id']")
    else
        id=$(herdr pane split --current --direction "$direction" --ratio 0.5 --cwd "$PWD" --no-focus \
            | json "d['result']['pane']['pane_id']")
    fi
    herdr pane rename "$id" "sidetrack" >/dev/null 2>&1 || true

    name="sidetrack-$(date +%H%M%S)"
    state=ready
    if ! err=$(herdr agent start "$name" --kind claude --pane "$id" --timeout 60000 \
        -- --append-system-prompt-file "$brief" 2>&1 >/dev/null); then
        # A startup dialog (e.g. folder trust) is the user's to answer, never ours.
        [[ "$err" == *agent_not_ready* ]] || die "claude did not start in pane $id: $err (brief: $brief)"
        state="waiting on a startup dialog for the user"
    fi
    # Submit the question only once start reported the agent ready for input.
    question=""
    if [[ -n "$focus" ]]; then
        if [[ "$state" != ready ]]; then
            question="not sent (claude is waiting on a startup dialog; ask it there once answered)"
        elif err=$(herdr agent prompt "$name" "$focus" 2>&1 >/dev/null); then
            question=submitted
        else
            question="not sent ($err)"
        fi
    fi
    herdr agent focus "$name" >/dev/null 2>&1 || true
    echo "pane=$id agent=$name state=$state brief=$brief${question:+ question=$question}"
    ;;
close)
    [[ -n "${1:-}" ]] || die "usage: sidetrack.sh close <pane_id>"
    herdr pane close "$1" >/dev/null
    ;;
*)
    die "usage: sidetrack.sh open [--focus TEXT] [--direction right|down|tab] | close <pane_id>"
    ;;
esac
