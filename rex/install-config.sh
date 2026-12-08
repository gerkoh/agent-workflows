#!/usr/bin/env bash
# Copy rex/init.lua to ~/.config/rex/init.lua (or $XDG_CONFIG_HOME/rex/init.lua).
# Run by the rex-config item in `just install rex`. Does nothing if the file already
# matches; backs up a different one to init.lua.bak.<time> before replacing it.
set -euo pipefail

src="$(cd "$(dirname "$0")" && pwd)/init.lua"
dest="${XDG_CONFIG_HOME:-$HOME/.config}/rex/init.lua"

if [[ -e $dest ]] && cmp -s "$src" "$dest"; then
    echo "Already up to date: $dest"
    exit 0
fi
if [[ -e $dest ]]; then
    backup="$dest.bak.$(date +%Y%m%d-%H%M%S)"
    cp "$dest" "$backup"
    echo "Backed up $dest to $backup"
fi
mkdir -p "$(dirname "$dest")"
cp "$src" "$dest"
echo "Installed $dest (reload in Rex with ctrl+b then r)"
