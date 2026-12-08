---
name: sidetrack
description: 'Use when the user invokes /sidetrack or asks to "sidetrack", "open a side pane to ask questions", "branch off to ask something without polluting this thread", or wants a separate Herdr pane to dig into context about the current work. Opens a fresh Claude in a sibling Herdr pane, primed with the most recent turn in full plus trimmed earlier context, so side questions never enter the main thread. Optional arg: what they want to look into. Requires HERDR_ENV=1.'
compatibility: Requires Herdr (HERDR_ENV=1) and Claude Code (reads its session transcript and starts claude in the side pane). macOS and Linux.
---

# Sidetrack

`<skill-dir>` below is the folder holding this SKILL.md (the plugin, `npx skills` and Pi all install it in different places). The scripts run on macOS and Linux and need only `bash` and `python3`.

Open a side Claude session in a new Herdr pane. It starts primed with this conversation's context (the most recent completed turn in full detail, earlier turns as prompt + reply only), so the user can ask questions there without growing the main thread's context.

The script does all the work. Do not summarise the conversation yourself, read the transcript, or paste context into the call: that would cost the main thread the context this skill exists to save.

## Steps

1. Run one command (scratchpad from the system prompt as the brief dir; pass the user's argument, if any, as `--focus`, verbatim):
   ```bash
   <skill-dir>/sidetrack.sh open --brief-dir <scratchpad> [--focus "<user's arg>"] [--direction right|down|tab]
   ```
   Pass `--direction` only if the user named one. By default it splits right when this pane is at least 160 columns wide, else down. With `--focus`, the script submits it as the side session's first prompt once Claude there is ready; without it, the session waits idle.
2. Reply with one line: the pane id, and that focus moved there. If the output has `question=submitted`, say their question was submitted there; if `question=not sent (...)`, say it was not sent and why, so they ask it in that pane. If the output says `state=waiting on a startup dialog`, add that Claude in that pane is asking something on startup (e.g. folder trust) for them to answer. Never answer it yourself. Nothing else, and continue any work that was in progress.

If `HERDR_ENV` is not 1, say you are not in Herdr and stop.

## What the side session gets

- A system-prompt brief (`--append-system-prompt-file`): read and answer freely, but do not edit files, commit, push, deploy or change cloud state unless the user asks there; do not control the main pane.
- The path to the full transcript JSONL, so it can grep older history on demand.
- The same cwd, so the project's CLAUDE.md, memory and settings apply.

## Afterwards

The side session is separate: nothing from it comes back here. If the user brings a conclusion back, treat it like any other user message.
Close the pane only when the user asks: `<skill-dir>/sidetrack.sh close <pane_id>`.
