# Agent Workflows

Skills, configs and workflows I use with [coding agents](#agents).

## Prerequisites

| Tool | Used for |
|---|---|
| [`just`](https://github.com/casey/just) | Runs the recipes in the [`justfile`](./justfile) (`just` lists them) |
| [`jq`](https://jqlang.org) | Reads [`manifest.json`](./manifest.json); edits `~/.pi/agent/settings.json` for `just install pi` |
| [Node.js](https://nodejs.org) (`npx`) | Installs skills with `npx skills add`; runs the tests (`npm run check`) |

```bash
brew install just jq node                 # macOS
sudo apt install just jq nodejs npm       # Ubuntu
```

## Agents

The coding agents I use this with, and what this repo gives each one.

- [Claude Code](https://claude.com/claude-code): [skills I use](#skills-i-use)
- [Pi](https://github.com/earendil-works/pi): [skills I use](#skills-i-use) and the [`command-gate`](#command-gate) extension

## Skills I use

Third-party skills I rely on, grouped by where they work. They are listed in [`manifest.json`](./manifest.json) and installed from their own repositories, so they stay up to date and keep their authors' licences.

**`global-skills`** (work in any agent):

| Skill | By | Why I use it |
|---|---|---|
| [`socratic-tutor`](https://github.com/janestreet/agent_skills) | Jane Street | Teaches by asking questions instead of handing over answers, so I actually learn the concept. |
| [`extract-taste`](https://github.com/ibelick/skills/tree/main/skills/extract-taste) | ibelick | Turns a website, image or app into a canvas of its colours, fonts and type in real code, so I can build in that style. |
| [`no-comments`](https://github.com/cursor/plugins/tree/main/pstack/skills/no-comments) | Cursor | Strips comments that only restate the code, and turns comments that state a rule into a test or type check instead. |
| [`agent-browser`](https://github.com/vercel-labs/agent-browser) | Vercel Labs | Lets the agent drive a real browser to check pages, click through UI and take screenshots, so it can verify its own web changes. |

```bash
just install global-skills          # pick which to install
just install global-skills --all    # install them all
```

## Pi

### `command-gate`

A [Pi](https://github.com/earendil-works/pi) extension that makes the agent ask me before it runs a dangerous shell command. Before each `bash` tool call it looks for any phrase from [`restricted-commands.json`](./pi/extensions/command-gate/restricted-commands.json) in the command (`rm -r`, `git push -f`, `sudo` and so on), ignoring case and extra spaces.

- **On a match** it asks me to confirm. With no one to ask, such as in a headless run, it blocks the command.
- **If the list is missing or broken** it blocks every `bash` call until the file is fixed.
- **It only matches text**, so it catches mistakes rather than stopping a determined agent: a command split with quotes (`r''m -rf`) or hidden in a variable (`bash -c "$CMD"`) gets through.

```bash
just install pi                                # register this checkout as a Pi package, then /reload in Pi
pi -e ./pi/extensions/command-gate/index.ts    # or try it for one session only
```

Inside Pi:

| Command | Does |
|---|---|
| `/restricted-cmds` or `/restricted-cmds list` | Show the phrases |
| `/restricted-cmds status` | Say whether the gate is on |
| `/restricted-cmds off` / `on` | Turn the gate off or on for the current session branch |
| `/restricted-cmds add <phrase>` / `remove <phrase>` | Edit `restricted-commands.json` in this checkout, so the change shows up in `git status` |

To work on it: `npm install`, then `npm run check` to typecheck and run the tests.
