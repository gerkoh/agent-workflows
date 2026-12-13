#!/bin/bash
# Claude Code status line: where you are, the model, context use, prompt-cache warmth
# and usage limits. Claude Code cuts a status line off at the pane's edge instead of
# wrapping it, so this script wraps itself: it measures the pane and starts a new line
# before a piece would run past the edge. Needs jq. Works on macOS and Linux.
input=$(cat)
# A UTF-8 locale that is actually installed, so wc -m and ${var:0:n} count characters,
# not bytes (en_US.UTF-8 is missing on many Linux/WSL boxes; C.utf8 is missing on older macOS).
utf8=$(locale -a 2>/dev/null | grep -iE '^(c|en_us)\.utf-?8$' | head -1)
utf8=${utf8:-C.UTF-8}

field() { echo "$input" | jq -r "$1"; }

# Pane width: Claude Code passes it as $COLUMNS (STATUSLINE_WIDTH overrides, for testing;
# 80 if neither is set). It indents the status line, so keep a few columns spare.
width=${STATUSLINE_WIDTH:-${COLUMNS:-80}}
width=$((width - 4))

pieces=()
add() { pieces+=("$1"); }

# Visible width of a piece: colour codes take no space, and these emoji take two columns.
visible() {
  local plain extra
  plain=$(printf '%b' "$1" | sed $'s/\033\\[[0-9;]*m//g')
  extra=$(printf '%s' "$plain" | grep -o '[🧠🤖⚡❄]' | wc -l)
  echo $(( $(printf '%s' "$plain" | LC_ALL=$utf8 wc -m) + extra ))
}

# ~ for the home folder; a long path keeps only its last two folders.
cwd=$(field '.workspace.current_dir // .cwd')
shown=$cwd
case $shown in "$HOME" | "$HOME"/*) shown="~${shown#"$HOME"}" ;; esac
if [ ${#shown} -gt 40 ]; then
  shown="…/$(basename "$(dirname "$shown")")/$(basename "$shown")"
fi
add "\033[01;32m$(whoami)@$(hostname -s)\033[00m:\033[01;34m${shown}\033[00m"

# Checked-out branch, or the short commit when HEAD is detached; nothing outside a repo.
branch=$(git -C "$cwd" --no-optional-locks symbolic-ref --short -q HEAD 2>/dev/null \
  || git -C "$cwd" --no-optional-locks rev-parse --short HEAD 2>/dev/null)
[ -n "$branch" ] && add "\033[01;33m(⎇ ${branch})\033[00m"

add BREAK   # stats always start on their own line

model=$(field '.model.display_name // empty')
[ -n "$model" ] && add "\033[01;35m[🤖 ${model}]\033[00m"

BAR_WIDTH=10
color_for() {
  if [ "$1" -ge 90 ]; then printf '\033[01;31m'     # red
  elif [ "$1" -ge 70 ]; then printf '\033[01;33m'   # yellow
  else printf '\033[00;32m'; fi                     # green
}
bar() {
  local pct=$1 on=$2 off=$3 i out='' filled=$(( $1 * BAR_WIDTH / 100 ))
  for ((i = 0; i < BAR_WIDTH; i++)); do
    if [ "$i" -lt "$filled" ]; then out+=$on; else out+=$off; fi
  done
  printf '%s' "$out"
}

# Context window: bracketed square/dot bar and k-token counts.
pct=$(field '.context_window.used_percentage // 0'); pct=${pct%.*}
tokens=$(field '.context_window.total_input_tokens // 0')
size=$(field '.context_window.context_window_size // 0')
ctx="\033[01;36m🧠 ctx\033[00m \033[00;37m[\033[00m$(color_for "$pct")$(bar "$pct" '■' '·')\033[00m\033[00;37m]\033[00m \033[01;37m$(printf '%3s' "$pct")%\033[00m"
# used_percentage counts against the window the session compacts at (400k by default on
# 1M models), not context_window_size, so show that window: tokens / pct, to the nearest 50k.
# Below 5% the division is too coarse; fall back to the full window.
if [ "$pct" -ge 5 ]; then
  limit=$(( (tokens * 100 / pct + 25000) / 50000 * 50000 ))
else
  limit=$size
fi
[ "$limit" -gt 0 ] && ctx+=" \033[00;37m$((tokens / 1000))k/$((limit / 1000))k\033[00m"
add "$ctx"

# Prompt-cache expiry as a wall-clock time: the status line only redraws on activity,
# so a countdown goes stale but "till HH:MM" stays true.
if [ "$(field '.prompt_cache.caching_observed // false')" = "true" ]; then
  exp=$(field '.prompt_cache.expires_at // empty')
  if [ "$(field '.prompt_cache.warm // false')" = "true" ] && [ -n "$exp" ] && [ "$exp" -gt "$(date +%s)" ]; then
    at=$(date -d "@$exp" +%H:%M 2>/dev/null || date -r "$exp" +%H:%M)
    add "\033[01;32m⚡ cache till ${at}\033[00m \033[00;37m($(field '.prompt_cache.ttl // empty'))\033[00m"
  else
    add "\033[01;31m❄ cache cold\033[00m"
  fi
fi

# Usage limits (Claude.ai Pro/Max only; absent until the first API response):
# shaded bar and time until reset.
limit() {
  local label=$1 window=$2 pct resets diff piece
  pct=$(field ".rate_limits.${window}.used_percentage // empty")
  [ -z "$pct" ] && return
  pct=${pct%.*}
  piece="$(color_for "$pct")${label} $(bar "$pct" '▓' '░')\033[00m \033[01;37m$(printf '%3s' "$pct")%\033[00m"
  resets=$(field ".rate_limits.${window}.resets_at // empty")
  if [ -n "$resets" ]; then
    diff=$(( resets - $(date +%s) ))
    [ "$diff" -gt 0 ] && piece+=" \033[00;36m→$((diff / 3600))h$(printf '%02d' $(( (diff % 3600) / 60 )))m\033[00m"
  fi
  add "$piece"
}
limit 5h five_hour
limit 7d seven_day

# Lay the pieces out: fill each line, and start a new one rather than run past the edge.
line='' used=0
for piece in "${pieces[@]}"; do
  if [ "$piece" = BREAK ]; then
    [ -n "$line" ] && printf '%b\n' "$line"
    line='' used=0
    continue
  fi
  w=$(visible "$piece")
  # A piece wider than the whole pane (say, a very long hostname) can't wrap, so cut it
  # to fit and end it with …; it loses its colours, which only happens in this rare case.
  if [ "$w" -gt "$width" ]; then
    plain=$(printf '%b' "$piece" | sed $'s/\033\\[[0-9;]*m//g')
    keep=$((width - 1))
    while :; do
      piece="$(LC_ALL=$utf8; printf '%s' "${plain:0:keep}")…"
      w=$(visible "$piece")
      [ "$w" -le "$width" ] && break
      keep=$((keep - 1))   # emoji take two columns, so trim until it really fits
    done
  fi
  if [ -n "$line" ] && [ $((used + 1 + w)) -gt "$width" ]; then
    printf '%b\n' "$line"
    line=$piece used=$w
  elif [ -n "$line" ]; then
    line+=" $piece" used=$((used + 1 + w))
  else
    line=$piece used=$w
  fi
done
[ -n "$line" ] && printf '%b\n' "$line"
