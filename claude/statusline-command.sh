#!/bin/bash
input=$(cat)
cwd=$(echo "$input" | jq -r '.workspace.current_dir // .cwd')
user=$(whoami)
host=$(hostname -s)
model=$(echo "$input" | jq -r '.model.display_name // empty')
printf "\033[01;32m%s@%s\033[00m:\033[01;34m%s\033[00m" "$user" "$host" "$cwd"
# Checked-out branch, or the short commit when HEAD is detached; nothing outside a repo.
branch=$(git -C "$cwd" --no-optional-locks symbolic-ref --short -q HEAD 2>/dev/null \
  || git -C "$cwd" --no-optional-locks rev-parse --short HEAD 2>/dev/null)
[ -n "$branch" ] && printf " \033[01;33m(⎇ %s)\033[00m" "$branch"
[ -n "$model" ] && printf " \033[01;35m[🤖 %s]\033[00m" "$model"
printf "\n"

# Usage limits (Claude.ai Pro/Max only; absent until the first API response)
BAR_WIDTH=10

limit_part() {
  local label=$1 window=$2 pct resets color filled i bar=''
  pct=$(echo "$input" | jq -r ".rate_limits.${window}.used_percentage // empty")
  [ -z "$pct" ] && return
  pct=${pct%.*}
  resets=$(echo "$input" | jq -r ".rate_limits.${window}.resets_at // empty")

  if [ "$pct" -ge 90 ]; then color='\033[01;31m'      # red
  elif [ "$pct" -ge 70 ]; then color='\033[01;33m'    # yellow
  else color='\033[00;32m'; fi                        # green

  filled=$(( pct * BAR_WIDTH / 100 ))
  for ((i = 0; i < BAR_WIDTH; i++)); do
    if [ "$i" -lt "$filled" ]; then bar+='▓'; else bar+='░'; fi
  done

  printf " ${color}%s %s\033[00m \033[01;37m%3s%%\033[00m" "$label" "$bar" "$pct"
  if [ -n "$resets" ]; then
    local now diff h m
    now=$(date +%s)
    diff=$(( resets - now ))
    if [ "$diff" -gt 0 ]; then
      h=$(( diff / 3600 ))
      m=$(( (diff % 3600) / 60 ))
      printf " \033[00;36m→%dh%02dm\033[00m" "$h" "$m"
    fi
  fi
}

context_part() {
  local pct tokens size color filled i bar=''
  pct=$(echo "$input" | jq -r '.context_window.used_percentage // 0')
  pct=${pct%.*}
  tokens=$(echo "$input" | jq -r '.context_window.total_input_tokens // 0')
  size=$(echo "$input" | jq -r '.context_window.context_window_size // 0')

  if [ "$pct" -ge 90 ]; then color='\033[01;31m'      # red
  elif [ "$pct" -ge 70 ]; then color='\033[01;33m'    # yellow
  else color='\033[00;32m'; fi                        # green

  filled=$(( pct * BAR_WIDTH / 100 ))
  for ((i = 0; i < BAR_WIDTH; i++)); do
    if [ "$i" -lt "$filled" ]; then bar+='■'; else bar+='·'; fi
  done

  # Deliberately styled differently from limit_part: cyan label, bracketed
  # square/dot bar (vs. shaded blocks), and k-token counts instead of a reset time.
  printf " \033[01;36m🧠 ctx\033[00m \033[00;37m[\033[00m${color}%s\033[00m\033[00;37m]\033[00m \033[01;37m%3s%%\033[00m" "$bar" "$pct"
  if [ "$size" -gt 0 ]; then
    printf " \033[00;37m%sk/%sk\033[00m" "$((tokens/1000))" "$((size/1000))"
  fi

  cache_part
}

# Prompt-cache expiry as a wall-clock time: the status line only redraws on
# activity, so a countdown goes stale but "till HH:MM" stays true.
cache_part() {
  local observed warm exp ttl now
  observed=$(echo "$input" | jq -r '.prompt_cache.caching_observed // false')
  [ "$observed" != "true" ] && return
  warm=$(echo "$input" | jq -r '.prompt_cache.warm // false')
  exp=$(echo "$input" | jq -r '.prompt_cache.expires_at // empty')
  ttl=$(echo "$input" | jq -r '.prompt_cache.ttl // empty')
  now=$(date +%s)
  if [ "$warm" = "true" ] && [ -n "$exp" ] && [ "$exp" -gt "$now" ]; then
    printf " \033[01;32m⚡ cache till %s\033[00m \033[00;37m(%s)\033[00m" "$(date -d "@$exp" +%H:%M 2>/dev/null || date -r "$exp" +%H:%M)" "$ttl"
  else
    printf " \033[01;31m❄ cache cold\033[00m"
  fi
}

context_part
# separator only when the rate-limit meters will actually render
[ -n "$(echo "$input" | jq -r '.rate_limits.five_hour.used_percentage // .rate_limits.seven_day.used_percentage // empty')" ] \
  && printf " \033[00;37m│\033[00m"
limit_part 5h five_hour
limit_part 7d seven_day
