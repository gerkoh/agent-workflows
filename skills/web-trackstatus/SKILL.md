---
name: web-trackstatus
description: 'Use when the user invokes /web-trackstatus, when /handhold or /orchestrator needs its status tracker, or when the user asks to "track the status", "show progress in the browser", "open the tracker page", wants screenshots or videos as evidence next to a status table, or wants a kanban board of the tracker or a shared diagram they and the agent can both edit live. Also when they ask to see the tracker on their phone (opt-in mirror to a private claude.ai Artifact). Optional arg: tracker file path and/or the items to track.'
---

# Web Track Status

`<skill-dir>` below is the folder holding this SKILL.md (the plugin, `npx skills` and Pi all install it in different places). The scripts run on macOS and Linux and need only `bash` and `python3`.

A status table, with screenshots and videos, on a local web page the user keeps open while you work. It also has a **Canvas** tab that you and the user both edit: a kanban board of the tracker's rows, plus any diagrams that help explain the work. The page updates by itself within about a second of a file changing; nothing is ever sent to the page.

Files, all in one folder:

| File | Who writes it | What it is |
|---|---|---|
| `<topic>-tracker.md` | you | the status table (format below) |
| `<topic>-tracker.canvas.json` | you and the user | the canvas (format below) |
| `<topic>-tracker.canvas.json.log.jsonl` | the server | one line per change the user made on the canvas |
| `shots/` | you | screenshots and videos the tracker or canvas shows |

## Start

1. Tracker path: the user's argument if given, else `<scratchpad>/<topic>-tracker.md` (scratchpad from the system prompt).
2. Write the tracker (format below) with every item from the agreed plan, in its current wording.
3. Start the page. It reuses a running server for the same tracker, and opens the browser only the first time:
   ```bash
   <skill-dir>/webtrack.sh open <tracker.md> "<title>"
   ```
4. Tell the user the URL it prints, in one line.

## Tracker format

```
<TITLE>  -  <branch / context>
Flow: <the per-item steps, e.g. test -> fix -> suite -> commit -> REVIEW>

| Item | What changes                         | Status          | Ref     |
|------|--------------------------------------|-----------------|---------|
| A    | <one line, plain words>              | in progress     | -       |

Status: proposed / todo / in progress / AWAITING REVIEW / done / skipped

Notes
- A: <what was verified: test counts, hashes, anything changed from the plan>
- A: ![after the fix](shots/a-after.png)
```

- The `Status` column is coloured by its value; use the exact words above.
- `Ref` holds the commit hash, PR, or file once there is one.
- Media: save it under `shots/` beside the tracker and link it with a relative path. `![alt](shots/x.png)` shows an image; the same syntax on `.mp4`/`.webm`/`.mov` shows a video player. Files outside the tracker's folder are not served.

## Keep it current

Update the tracker at each status change, before telling the user about it. The canvas status board (below) follows in the same step: the tracker and the canvas must never disagree.

| Event | Tracker | And the row's canvas box |
|---|---|---|
| Start an item | `in progress` | moves to In progress (the script does it) |
| Item committed, ready for the user | `AWAITING REVIEW` + hash in `Ref` + a Notes line with the evidence (and a screenshot if the change is visible) | moves to Awaiting review; the evidence in `details` |
| User approves | `done` | moves to Done |
| User asks for changes | `in progress`; the follow-up commit's hash goes in `Ref` | moves back to In progress |
| Plan changes | Reword, add or `skip` rows so the table matches the plan | title, summary and details to match; a skipped row's box moves to Dropped |
| A finding, test result or recommendation ("drop this") | a Notes line | in the box's `details` (and `summary` if it changes the point) |

Change rows with the script, never by search-and-replace on row text:

```bash
<skill-dir>/webtrack.sh set   <tracker.md> C "AWAITING REVIEW" 4a4fafb
<skill-dir>/webtrack.sh skip  <tracker.md> D
<skill-dir>/webtrack.sh add   <tracker.md> J "Enter between brackets indents 4 spaces" "in progress"
<skill-dir>/webtrack.sh note  <tracker.md> "C: :w formats x=[1,2] to x = [1, 2]"
<skill-dir>/webtrack.sh check <tracker.md>
<skill-dir>/webtrack.sh sync  <tracker.md>
```

`set` finds the row by its Item cell and keeps its other cells; `skip` is `set <item> skipped`; `add` inserts inside the table. Rows stay grouped by status in flow order (to do, in progress, awaiting review, done, skipped), and a row that changes status goes to the end of its group. A blank line ends a markdown table, so a row written after one shows as plain text, and a replace that matches the wrong text silently leaves a stale status. `set`, `add` and `note` report any such problem; after editing the file by hand, run `check`, then `sync`. To rewrite the table wholesale, write the whole file from the current state, then `sync`.

## Canvas

The canvas supports the tracker. It always holds a **status board**, a kanban of the tracker, and may hold supporting diagrams.

**Status board (always).** One box per tracker row, with the row's item as its `id`, in one column per status under a header box: To do (`proposed`, `todo`) → In progress → Awaiting review → Done, and Dropped (`skipped`) at the side. `open`, `set`, `skip`, `add` and `sync` keep it in step with the table: they add missing boxes and headers, and move a box whose status changed to the end of its new column, where the page stacks it under the header with no overlaps. Your part is the words: when a row is reworded, re-scoped or gets a finding, update its box's `title`, `summary` and `details`.

**Supporting diagrams (when they help).** When the user asks you to explain something technical, or a drawing would explain it better than words (how parts of a system connect, the flow a change touches, a comparison), add boxes and arrows for it beside the board. Give them ids that are not row items, leave out `column`, and give every box of one diagram the same `section`, a short label such as `"Workflow 1: a tool call"`. The page draws a dashed frame around each section and around the board ("Tracker"), and lays the sections out top to bottom, left of the board.

```json
{"nodes": [{"id": "api", "title": "presign()", "kind": "API", "summary": "one line",
            "details": "markdown; may embed ![shot](shots/x.png)", "status": "done", "x": 0, "y": 0}],
 "edges": [{"id": "e1", "from": "api", "to": "s3", "label": "PUT"}]}
```

Only `id` is required. Leave out `x`/`y` on new boxes and the page lays them out; keep the user's `x`/`y` as they are. `kind` sets the box's colour (the board uses the column's name); `status` uses the tracker's words. `column` names the header box a box stacks under; `section` names the diagram a box belongs to.

The user edits the same file from the page, so:
- **Read the canvas file right before each edit**, and change only what you mean to change. Never rewrite it from memory.
- **The log shows what the user did** (moves, renames, new boxes and arrows, deletions), with times. When the user says "check the canvas", or before you change it, read the log lines added since you last looked and say in one line what they changed.
- If the page shows "not valid JSON", your last write broke the file; fix it.

## Phone mirror (opt-in only)

Only when the user asks to see the tracker on their phone or while away from the laptop: read [the phone mirror guide](references/phone-mirror.md) and follow it. It needs claude.ai's Artifact tools. Never open a public tunnel instead (ngrok, cloudflared): the page has no login, and its canvas writes files on the user's machine.

## Finish

Leave the server running. Stop it only when the user asks:
`<skill-dir>/webtrack.sh close <tracker.md>`.

## Common mistakes

| Mistake | Instead |
|---|---|
| Telling the user before updating the tracker | Update the file first; the page follows. |
| Updating the tracker but not the canvas | Update both, every time: the row and its box. Use `webtrack.sh`, then fix the box's words. |
| Marking an item skipped but leaving it among the to-dos | `webtrack.sh skip`: the row goes to the bottom of the table and its box to Dropped. |
| A canvas with diagrams but no status board | The board is always there; run `webtrack.sh sync`. |
| Diagram boxes without a `section` | Give each diagram's boxes one `section`, so it gets its own labelled frame. |
| Patching rows with sed or string replace | `webtrack.sh set` / `add`; then `check`. |
| Adding a row after the blank line below the table | `webtrack.sh add` puts it inside the table. |
| Linking a screenshot outside the tracker's folder | Copy it into `shots/` beside the tracker. |
| Writing the canvas from an old copy | Re-read the file; the user may have moved or edited boxes. |
| Answering "check the canvas" from the JSON alone | Read the log for what changed and say so. |
| Mirroring to a claude.ai Artifact because it seems handy | Only when the user asks to see it on their phone. |
| Republishing the phone page to change a status | Update its rows with `ArtifactData`. |
