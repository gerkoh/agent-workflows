# Rex

Configuration and keybindings for Rex (`~/.config/rex/init.lua`).

## Setup

```bash
just install rex    # pick rex-config (copies rex/init.lua to ~/.config/rex/init.lua) and rex-skill (runs rex skill setup)
```

Install your agents first: `rex skill setup` puts Rex's skill and session-start hook into the agents it finds on the machine (Claude Code, Codex, OpenCode, Pi). If `~/.config/rex/init.lua` already exists and differs, it is backed up to `init.lua.bak.<time>` before being replaced.

Runtime sockets, `host-id`, and `tsnet` state live under `~/Library/Application Support/rex/`. Reload `~/.config/rex/init.lua` inside a running client with `ctrl+b` then `r`.

## Keybindings (`rex/init.lua`)

- `ctrl+b` then `shift+\`: Split pane right
- `ctrl+b` then `-`: Split pane down
- `ctrl+b` then `h / j / k / l`: Resize active pane by 5% of its split
- `ctrl+b` then `m`: Toggle pane zoom
- `ctrl+b` then `r`: Reload configuration
- `ctrl+b` then `ctrl+r`: Enter exclusive `repeat` mode (`m` to zoom, `Enter` or `Esc` to exit)
- `alt+cmd+left` / `alt+cmd+right`: Previous / next tab
