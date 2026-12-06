# Agent Workflows. `just` lists the recipes. Needs jq.
#
#   just install global-skills          pick which third-party skills to install
#   just install global-skills --all    install them all, no page

set positional-arguments

[private]
default:
    @just --justfile '{{justfile()}}' --list

# Pick third-party skills to install (`just install global-skills`); add --all to skip the page
install group *flags:
    #!/usr/bin/env bash
    set -euo pipefail -o noglob
    manifest='{{justfile_directory()}}/manifest.json'
    group=$1; shift
    all=''
    for f in "$@"; do
        case $f in --all) all=1 ;; *) echo "Unknown option $f (only --all)" >&2; exit 1 ;; esac
    done
    if ! jq -e --arg g "$group" '.[$g] | type == "array"' "$manifest" >/dev/null; then
        echo "Unknown group '$group'. Try: just install global-skills" >&2
        exit 1
    fi

    cmds=() labels=() picked=()
    IFS=$'\n'
    for row in $(jq -r --arg g "$group" '.[$g][] | "\(.name)\t\(.source)\t\(.role)\t\(.install)"' "$manifest"); do
        IFS=$'\t' read -r name source role install <<<"$row"
        cmds+=("$install") picked+=(0)
        labels+=("$(printf '%-18s %-24s %s' "$name" "$source" "$role")")
    done
    unset IFS
    n=${#cmds[@]}

    if [[ -n $all ]]; then
        for ((i = 0; i < n; i++)); do picked[i]=1; done
    else
        # The install page: plain bash, so it needs nothing beyond jq.
        cursor=0
        tput civis 2>/dev/null || true
        trap 'tput cnorm 2>/dev/null || true' EXIT
        while :; do
            cols=$(stty size </dev/tty 2>/dev/null | awk '{print $2}'); cols=${cols:-80}   # each redraw, so resizing works
            room=$((cols - 9))
            printf '\033[H\033[2J\033[1mInstall %s\033[0m\n' "$group"
            printf '\033[2m↑/↓ or j/k move · space select · a all/none · enter install · q quit\033[0m\n\n'
            for ((i = 0; i < n; i++)); do
                box='[ ]'; [[ ${picked[i]} == 1 ]] && box='\033[32m[x]\033[0m'
                row=${labels[i]}
                ((${#row} > room)) && row="${row:0:room-1}…"
                if ((i == cursor)); then printf ' \033[7m> %b %s\033[0m\n' "$box" "$row"
                else printf '   %b %s\n' "$box" "$row"; fi
            done
            IFS= read -rsn1 key </dev/tty
            if [[ $key == $'\033' ]]; then IFS= read -rsn2 -t 1 rest </dev/tty || rest=''; key+=$rest; fi
            case $key in
                $'\033[A' | k) ((cursor > 0)) && cursor=$((cursor - 1)) ;;
                $'\033[B' | j) ((cursor < n - 1)) && cursor=$((cursor + 1)) ;;
                ' ') picked[cursor]=$((1 - picked[cursor])) ;;
                a) any=0
                   for ((i = 0; i < n; i++)); do [[ ${picked[i]} == 0 ]] && any=1; done
                   for ((i = 0; i < n; i++)); do picked[i]=$any; done ;;
                q) printf '\033[H\033[2J'; echo "Nothing installed."; exit 0 ;;
                '') break ;;
            esac
        done
        printf '\033[H\033[2J'
    fi

    count=0
    for ((i = 0; i < n; i++)); do
        [[ ${picked[i]} == 1 ]] || continue
        count=$((count + 1))
        echo "+ ${cmds[i]}"
        bash -c "${cmds[i]}"
    done
    ((count > 0)) || echo "Nothing selected."
