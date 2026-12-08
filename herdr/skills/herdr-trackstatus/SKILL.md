---
name: herdr-trackstatus
description: 'Use when the user invokes /herdr-trackstatus or explicitly asks for the status tracker in a Herdr pane ("track the status in a pane", "open a pane to show progress", "track status in herdr"). Not the default tracker for /handhold or /orchestrator (that is web-trackstatus), and not for Herdr mentioned for other work such as panes, tabs or other agents. Optional arg: tracker file path and/or the items to track.'
compatibility: Requires Herdr (HERDR_ENV=1), bash, python3 and less. macOS and Linux.
---

# Herdr Track Status

`<skill-dir>` below is the folder holding this SKILL.md (the plugin, `npx skills` and Pi all install it in different places). The scripts run on macOS and Linux and need only `bash` and `python3`.

Show a plain-text status table in a sibling Herdr pane and keep it current as you work, so the user can glance at progress without scrolling the conversation.

The pane shows the tracker file in `less`, so the user can scroll it (arrows, PgUp/PgDn, `g`/`G`, `/` to search). It reloads by itself within about 2 seconds of the file changing, keeping the user's scroll position. **Editing the file is the only update mechanism**: there is nothing to send to the pane.

## Start

1. Verify Herdr: `test "${HERDR_ENV:-}" = 1`. If that fails, say you are not inside Herdr, give the user `less <tracker>` to run themselves (`R` reloads it), and keep the file updated anyway.
2. Pick the tracker path: the user's argument if given, else `<scratchpad>/<topic>-tracker.md` (scratchpad from the system prompt), else `${TMPDIR:-/tmp}/<topic>-tracker.md`.
3. Write the tracker (format below) with every item from the agreed plan, current wording, not an older draft.
4. Open the pane. It always opens below the current pane (never right or left), reuses the pane on a second call, and prints the pane id:
   ```bash
   <skill-dir>/trackstatus.sh open <tracker.md> "<title>"
   ```
5. Tell the user the pane id and where it is.

## Tracker format

```
<TITLE>  -  <branch / context>
Flow: <the per-item steps, e.g. test -> fix -> suite -> commit -> REVIEW>

| Item | What changes                         | Status          | Ref     |
|------|--------------------------------------|-----------------|---------|
| A    | <one line, plain words>              | in progress     | -       |
| B    | <long text wraps onto a second row   | todo            | -       |
|      |  with empty other cells>             |                 |         |

Status: todo / in progress / AWAITING REVIEW / done / skipped

Notes
- A: <what was verified: test counts, hashes, anything changed from the plan>
```

- Keep every line under the pane width (about 130 columns). Pad cells so columns line up.
- `Ref` holds the commit hash, PR, or file once there is one.

## Keep it current

Update the file at each status change, before telling the user about it:

| Event | Change |
|---|---|
| Start an item | `in progress` |
| Item committed, ready for the user | `AWAITING REVIEW` + hash in `Ref` + a Notes line with the evidence |
| User approves | `done` |
| User asks for changes | `in progress`; the follow-up commit's hash goes in `Ref` |
| Plan changes | Reword, add or mark `skipped` rows so the table matches the plan |

## Finish

If the user quits `less` (`q`), run `open` again: it restarts the viewer in the same pane.

Leave the pane open. Close it only when the user asks:
`<skill-dir>/trackstatus.sh close <tracker.md>`.
Never close panes the script did not open.
