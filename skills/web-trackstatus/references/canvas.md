# Canvas: diagrams and hand edits

Read this before you draw a diagram or edit `<topic>-tracker.canvas.json` yourself. For the words in one box, `webtrack.sh box` is enough.

## Format

```json
{"nodes": [{"id": "api", "title": "presign()", "kind": "API", "summary": "one line",
            "details": "markdown; may embed ![shot](shots/x.png)", "status": "done",
            "section": "Workflow 1: upload", "x": 0, "y": 0}],
 "edges": [{"id": "e1", "from": "api", "to": "s3", "label": "PUT"}]}
```

- Only `id` is required. Leave out `x`/`y` on new boxes and the page lays them out; keep the user's `x`/`y` as they are.
- `kind` sets the box's colour; `status` uses the tracker's words.
- `column` names the header box a box stacks under. Only the status board uses it, and `webtrack.sh` maintains it: leave board boxes (`col-*` and the row ids) to the script.
- `section` names the diagram a box belongs to. The page draws a dashed, labelled frame around each section and around the board ("Tracker"), and stacks sections top to bottom, left of the board.

## Diagrams

Draw one when the user asks you to explain something technical, or when a picture explains it better than words: how parts of a system connect, the flow a change touches, a comparison. Give its boxes ids that are not row items, one shared `section` (a short label such as `"Workflow 1: a tool call"`), and no `column`. Write the whole diagram in one edit of the file.

## Editing the file by hand

The user edits the same file from the page, so:
- Run `webtrack.sh log <tracker.md>` first and say in one line what the user changed, then read the file, and change only what you mean to change. Never rewrite it from memory.
- If the page shows "not valid JSON", your last write broke the file; fix it.
