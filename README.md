# Agent Workflows

Skills, configs and workflows I use with [coding agents](#agents).

![handhold in a real run: the live tracker shows the next item, the agent works on it alone, stops for review, and the tracker marks it done once I approve](docs/media/handhold-demo.gif)

*[`handhold`](./skills/handhold/SKILL.md) with the [`web-trackstatus`](./skills/web-trackstatus/SKILL.md) tracker in a real run: one item, worked alone, stopped for my review, then marked done. [Full quality MP4](docs/media/handhold-demo.mp4) (41s).*

## Prerequisites

| Tool | Used for |
|---|---|
| [`just`](https://github.com/casey/just) | Runs the recipes in the [`justfile`](./justfile) (`just` lists them) |
| [`jq`](https://jqlang.org) | Reads the group files in [`manifests/`](./manifests); edits `~/.pi/agent/settings.json` for `just install pi` |
| [Node.js](https://nodejs.org) (`npx`) | Installs skills with `npx skills add`; runs the tests (`npm run check`) |

```bash
brew install just jq node                 # macOS
sudo apt install just jq nodejs npm       # Ubuntu
```

## Installing

Each group of things I install is one file in [`manifests/`](./manifests), and every item in it carries the exact command that installs it. `just install` lists the groups; `just install <group>` lets me pick items, and `--all` takes them all. Items from this repo that are more than a skill run a script beside what they install: [`pi/register-command-gate.sh`](./pi/register-command-gate.sh) and [`rex/install-config.sh`](./rex/install-config.sh).

### Potential issue: duplicate skills in Claude Code

> [!NOTE]
> `npx skills add` installs on this machine only. Its skills work in Claude Code and Pi but never reach my claude.ai account, so Claude Desktop and claude.ai can't use them.

For a skill I want in Claude Desktop (such as `socratic-tutor`):

1. **Upload it to my claude.ai account.** Desktop and claude.ai get it, and Claude Code [syncs it down](https://code.claude.com/docs/en/skills) into `~/.claude/skills/synced/`.
2. **Leave Claude Code out of its manifest line** (`-a`), so `just install` doesn't add a duplicate. `socratic-tutor` installs with `-g -a pi`, so only Pi gets it from npx.
3. **Upload it again after editing it.** The sync only goes one way.

## Agents

The coding agents I use this with, and what this repo gives each one.

- [Claude Code](https://claude.com/claude-code): [skills I use](#skills-i-use) and the [`orchestrator`](#claude-code) skill
- [Pi](https://github.com/earendil-works/pi): [skills I use](#skills-i-use) and the [`command-gate`](#command-gate) extension

## Base AGENTS.md

[`instructions/AGENTS.md`](./instructions/AGENTS.md) is the base `AGENTS.md` I start every project with: my git conventions, distilled from [Conventional Branch 1.1.0](https://conventionalbranch.org/) and [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/). The `agent_init` function in my dotfiles' `.zshrc` copies it into the current directory, where Codex, Copilot and other agents that read `AGENTS.md` pick it up.

`agent_init` copies from `~/.config/agents/AGENTS.md`, so link that to this repo once. It sits under `~/.config` rather than at `~/AGENTS.md` because some agents read every `AGENTS.md` above the working directory.

```bash
mkdir -p ~/.config/agents
ln -s ~/github-projects/agent-workflows/instructions/AGENTS.md ~/.config/agents/AGENTS.md
cd my-project && agent_init
```

## Skills I use

Skills I rely on, grouped by where they work: other people's and a few of my own. They are listed in [`manifests/global-skills.json`](./manifests/global-skills.json) and installed from their own repositories, so they stay up to date and keep their authors' licences.

**`global-skills`** (work in any agent):

| Skill | By | Why I use it |
|---|---|---|
| [`socratic-tutor`](https://github.com/janestreet/agent_skills) | Jane Street | Teaches by asking questions instead of handing over answers, so I actually learn the concept. |
| [`extract-taste`](https://github.com/ibelick/skills/tree/main/skills/extract-taste) | ibelick | Turns a website, image or app into a canvas of its colours, fonts and type in real code, so I can build in that style. |
| [`no-comments`](https://github.com/cursor/plugins/tree/main/pstack/skills/no-comments) | Cursor | Strips comments that only restate the code, and turns comments that state a rule into a test or type check instead. |
| [`agent-browser`](https://github.com/vercel-labs/agent-browser) | Vercel Labs | Lets the agent drive a real browser to check pages, click through UI and take screenshots, so it can verify its own web changes. |
| [`web-trackstatus`](./skills/web-trackstatus/SKILL.md) | me | Shows the agent's status table, screenshots and a canvas we both edit on a local web page, so I can follow progress without scrolling the conversation. `orchestrator` uses it as its tracker. |
| [`hyperframes-cli`](https://github.com/heygen-com/hyperframes/tree/main/skills/hyperframes-cli) | HeyGen | Lets the agent scaffold, preview and render HyperFrames videos, which are written in HTML and rendered to MP4. |
| [`hyperframes-registry`](https://github.com/heygen-com/hyperframes/tree/main/skills/hyperframes-registry) | HeyGen | Ready-made HyperFrames blocks (transitions, titles, captions, charts), so the agent reuses them instead of building each effect by hand. |
| [`find-skills`](https://github.com/vercel-labs/skills/tree/main/skills/find-skills) | Vercel Labs | When I ask how to do something, the agent searches for an existing skill that covers it and can install it, instead of starting from scratch. |
| [`handhold`](./skills/handhold/SKILL.md) | me | Walks me from requirements to a plan, then makes one tested change at a time and explains it before the next, so I approve every step. `orchestrator` is the same flow with subagents. |
| [`incremental-simplify`](./skills/incremental-simplify/SKILL.md) | me | Cleans up code one small edit at a time, deleting what isn't needed and checking every comment's claim against a real measurement, so the result is code I can verify by reading. |
| [`ipynb-explainer`](./skills/ipynb-explainer/SKILL.md) | me | Builds a Jupyter notebook that traces one claim step by step, so I can run it myself and see exactly where a value goes wrong. |
| [`writing-bicep-modules`](./skills/writing-bicep-modules/SKILL.md) | me | Keeps Azure Bicep modules small, named from the plan docs, wired through outputs instead of hardcoded IDs, and on the latest stable API versions, checked with the Bicep linter. |
| [`drawio`](./skills/drawio/SKILL.md) | me | Draws draw.io diagrams by my rules: one-way arrows from caller to callee, no overlapping lines or labels, only claims backed by the source, a fixed colour scheme, grid-aligned layout with stable ids, and an overlap check plus a rendered preview before handing over. |

```bash
just install global-skills          # pick which to install
just install global-skills --all    # install them all
```

## Claude Code

| Skill | Why I use it |
|---|---|
| [`orchestrator`](./claude/skills/orchestrator/SKILL.md) | Walks me from requirements to a plan, hands each change to a subagent, then reviews, commits and explains it before starting the next, so I approve every change and the main thread stays small. |

It uses Claude Code's subagents, so it installs for Claude Code only.

```bash
just install claude    # installs from GitHub, so push first
```

## Pi

### `command-gate`

A [Pi](https://github.com/earendil-works/pi) extension that makes the agent ask me before it runs a dangerous shell command. Before each `bash` tool call it looks for any phrase from [`restricted-commands.json`](./pi/extensions/command-gate/restricted-commands.json) in the command (`rm -r`, `git push -f`, `sudo` and so on), ignoring case and extra spaces.

- **On a match** it asks me to confirm. With no one to ask, such as in a headless run, it blocks the command.
- **If the list is missing or broken** it blocks every `bash` call until the file is fixed.
- **It only matches text**, so it catches mistakes rather than stopping a determined agent: a command split with quotes (`r''m -rf`) or hidden in a variable (`bash -c "$CMD"`) gets through.

```bash
just install pi                                # pick command-gate in the list, then /reload in Pi
pi -e ./pi/extensions/command-gate/index.ts    # or try it for one session only
```

Inside Pi:

| Command | Does |
|---|---|
| `/restricted-cmds` or `/restricted-cmds list` | Show the phrases |
| `/restricted-cmds status` | Say whether the gate is on |
| `/restricted-cmds off` / `on` | Turn the gate off or on for the current session branch |
| `/restricted-cmds add <phrase>` / `remove <phrase>` | Edit `restricted-commands.json` in this checkout, so the change shows up in `git status` |

### Pi packages I use

Third-party Pi add-ons, listed in [`manifests/pi.json`](./manifests/pi.json) next to `command-gate`. `just install pi` lists all three so I can pick any of them.

| Package | By | Why I use it |
|---|---|---|
| [`@ff-labs/pi-fff`](https://github.com/dmtrKovalenko/fff.nvim) | Dmitriy Kovalenko | Fast file finder that ranks files I open often and recently first. |
| [`tools.ts`](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/examples/extensions/tools.ts) | Pi | A `/tools` page to turn tools on and off, remembered for each session branch. |

```bash
just install pi          # pick from command-gate, pi-fff and tools.ts
just install pi --all    # install all three
```

To work on `command-gate`: `npm install`, then `npm run check` to typecheck and run the tests.

## Rex

My [Rex](https://www.superlogical.com/rex) config, [`rex/init.lua`](./rex/init.lua), adds a tmux-style `ctrl+b` prefix on top of Rex's own `cmd` shortcuts: split, resize, zoom, reload and a repeat mode. [`rex/README.md`](./rex/README.md) lists every binding.

```bash
just install rex    # install the agents first: rex-skill sets Rex up in the agents it finds
```

## Herdr

Skills I wrote for working inside [Herdr](https://herdr.dev/) panes. I use Herdr where I can't install Rex; they do the same job. Each one checks it is running in Herdr (`HERDR_ENV=1`) and stops with a clear message if not.

| Skill | Why I use it |
|---|---|
| [`sidetrack`](./herdr/skills/sidetrack/SKILL.md) | Opens a fresh Claude Code in a side pane, primed with this conversation, so I can ask side questions without filling up the main thread. |
| [`second-opinion`](./herdr/skills/second-opinion/SKILL.md) | Has a different agent in a side pane review each commit read-only and write its findings to a file. |
| [`herdr-trackstatus`](./herdr/skills/herdr-trackstatus/SKILL.md) | Keeps a live status table in a pane below the agent, so I can see progress without scrolling the conversation. |

```bash
just install herdr    # pick which to install (installs from GitHub, so push first)
```

The one Herdr setting I change from its defaults is `agent_panel_sort = "priority"` in `~/.config/herdr/config.toml`, which lists agents waiting on me first.
