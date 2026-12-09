---
name: web-trackstatus
description: 'Use when the user invokes /web-trackstatus, when /handhold or /orchestrator needs its status tracker, or when the user asks to "track the status", "show progress in the browser", "open the tracker page", wants screenshots or videos next to a status table, a kanban board of it, or a shared diagram they and the agent both edit live. Also to see the tracker on their phone (opt-in claude.ai Artifact mirror). Optional arg: tracker file path and/or the items to track.'
---

# Web Track Status

A status table, with screenshots and videos, on a local web page the user keeps open while you work. Its **Canvas** tab, which the user edits too, holds a kanban board of the table's rows and any diagrams that help explain the work. The page follows the files within a second.

`<skill-dir>` is the folder holding this SKILL.md. The scripts need only `bash` and `python3`. Files sit beside the tracker: `<topic>-tracker.md` (the table), `<topic>-tracker.canvas.json` (the canvas) and `shots/` (images and videos).

## Start

1. Tracker path: the user's argument, else `<scratchpad>/<topic>-tracker.md`.
2. Write the tracker (format below) with every item of the agreed plan.
3. `<skill-dir>/webtrack.sh open <tracker.md> "<title>"`: starts or reuses the page and builds the board.
4. Tell the user the URL it prints, in one line.

## Tracker format

```
<TITLE>  -  <branch / context>
Flow: <the per-item steps, e.g. test -> fix -> suite -> commit -> REVIEW>

| Item | What changes            | Status      | Ref |
|------|-------------------------|-------------|-----|
| A    | <one line, plain words> | in progress | -   |

Status: proposed / todo / in progress / AWAITING REVIEW / done / skipped

Notes
- A: <what was verified: test counts, hashes, changes from the plan>
- A: ![after the fix](shots/a-after.png)
```

Use the exact status words. `Ref` holds the commit hash, PR or file. Media go in `shots/` with a relative link; `![alt](…)` on `.mp4`/`.webm`/`.mov` shows a player. Files outside the tracker's folder are not served.

## Keep it current

Update the tracker before telling the user anything. Always through the script, so the table and the canvas board change in the same step:

```bash
W=<skill-dir>/webtrack.sh
$W set  <tracker.md> C "AWAITING REVIEW" 4a4fafb --note "suite 212/212; :w formats x=[1,2] to x = [1, 2]"
$W skip <tracker.md> D --note "dropped: the user prefers E"
$W add  <tracker.md> J "Enter between brackets indents 4 spaces" todo
$W note <tracker.md> "C: ![after](shots/c-after.png)"
$W box  <tracker.md> C title="C. Format on save" summary="now also on :x" details+="reviewer: fine"
```

| Event | Command |
|---|---|
| Start an item | `set <item> "in progress"` |
| Committed, ready for the user | `set <item> "AWAITING REVIEW" <hash> --note "<evidence>"`, a screenshot if visible |
| Approved / changes asked | `set <item> done` / `set <item> "in progress" <new hash>` |
| Plan changes | `add`, `skip`, and `box` for a reworded or re-scoped row |
| A finding, test result or recommendation | `note "<item>: …"` (or `--note` on the `set`) |

What the script does for you:
- `set` finds the row by its Item cell; rows stay grouped by status (to do, in progress, awaiting review, done, skipped), and a row that changes status goes last in its group, so a skipped row sinks to the bottom.
- The canvas board has one box per row (its id is the item) in columns To do → In progress → Awaiting review → Done, and Dropped. `set`, `skip` and `add` move the row's box to its column.
- `--note` and `note "C: …"` write the Notes line and the same text into box C's details. `box` edits one box's words (`key+=` appends) without reading the canvas.
- It prints problems a markdown table hides, such as a row after a blank line. After editing the tracker by hand, run `check`, then `sync`.

## Canvas

The board is always there and the script keeps it. When the user asks you to explain something technical, or a drawing explains it better than words, add a diagram beside the board: read [the canvas guide](references/canvas.md) first. When the user says "check the canvas", run `$W log <tracker.md>` and say in one line what they changed.

## Phone mirror (opt-in only)

Only when the user asks to see the tracker on their phone or while away: follow [the phone mirror guide](references/phone-mirror.md). It needs claude.ai's Artifact tools. Never open a public tunnel (ngrok, cloudflared): the page has no login and its canvas writes files on the user's machine.

## Finish

Leave the server running; stop it only when asked: `$W close <tracker.md>`.

## Common mistakes

| Mistake | Instead |
|---|---|
| Editing rows with sed, string replace or a rewrite | `set` / `skip` / `add`; they also move the canvas box. |
| Updating the tracker but not the canvas | Use the script, then `box` for changed words. |
| Marking an item skipped but leaving it among the to-dos | `skip`: bottom of the table, Dropped on the canvas. |
| Reading the whole canvas to change one box | `box <id> key=value`. |
| Answering "check the canvas" from the JSON | `log` shows what the user changed. |
| A screenshot outside the tracker's folder | Copy it into `shots/`. |
| Mirroring to the phone because it seems handy | Only when the user asks. |
