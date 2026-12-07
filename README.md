# Agent Workflows

Skills, configs and workflows I use with coding agents.

## Prerequisites

| Tool | Used for |
|---|---|
| [`just`](https://github.com/casey/just) | Runs the recipes in the [`justfile`](./justfile) (`just` lists them) |
| [`jq`](https://jqlang.org) | Reads [`manifest.json`](./manifest.json) |
| [Node.js](https://nodejs.org) (`npx`) | Installs skills with `npx skills add` |

```bash
brew install just jq node                 # macOS
sudo apt install just jq nodejs npm       # Ubuntu
```

## Skills I use

Third-party skills I rely on, grouped by where they work. They are listed in [`manifest.json`](./manifest.json) and installed from their own repositories, so they stay up to date and keep their authors' licences.

**`global-skills`** (work in any agent):

| Skill | By | Why I use it |
|---|---|---|
| [`socratic-tutor`](https://github.com/janestreet/agent_skills) | Jane Street | Teaches by asking questions instead of handing over answers, so I actually learn the concept. |
| [`extract-taste`](https://github.com/ibelick/skills/tree/main/skills/extract-taste) | ibelick | Turns a website, image or app into a canvas of its colours, fonts and type in real code, so I can build in that style. |
| [`no-comments`](https://github.com/cursor/plugins/tree/main/pstack/skills/no-comments) | Cursor | Strips comments that only restate the code, and turns comments that state a rule into a test or type check instead. |

```bash
just install global-skills          # pick which to install
just install global-skills --all    # install them all
```
