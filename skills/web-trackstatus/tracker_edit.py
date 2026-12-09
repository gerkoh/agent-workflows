#!/usr/bin/env python3
"""Edit a tracker's status table safely, by item id, and keep its canvas board in step.

    tracker_edit.py set   <tracker.md> <item> <status> [ref] [--note <text>]
    tracker_edit.py skip  <tracker.md> <item> [--note <text>]   (same as set <item> skipped)
    tracker_edit.py add   <tracker.md> <item> <what> <status> [ref] [--note <text>]
    tracker_edit.py note  <tracker.md> <text>             ("C: ..." also goes into box C's details)
    tracker_edit.py box   <tracker.md> <id> key=value|key+=value ...   (edit one canvas box)
    tracker_edit.py log   <tracker.md>                    (the user's canvas changes since the last call)
    tracker_edit.py check <tracker.md>
    tracker_edit.py sync  <tracker.md>                    (rebuild the canvas board from the table)

Rows are found by their Item cell, never by matching row text, and new rows go
inside the table: a blank line ends a markdown table, so a row added after one
would show as plain text.

Rows stay grouped by status in flow order (to do, in progress, awaiting review,
done, skipped); a row that changes status goes to the end of its new group.

set, skip, add and sync also keep the status board on the canvas beside the
tracker (<tracker name>.canvas.json): one box per row, with the row's item as its
id, in one column per status under a header box. A box that changes status moves
to the end of its new column and loses its x/y, so the page stacks it under the
header. Boxes that are not rows (diagrams, comparisons) are left alone, and so
are a box's title, summary and details once it exists. --note adds "<item>: text"
under Notes and the text to the row's box details, in the same call.
"""
import json
import os
import re
import sys
from pathlib import Path

STATUSES = ["proposed", "todo", "in progress", "AWAITING REVIEW", "done", "skipped"]
# The board's columns, in flow order: (header box id, title, statuses it holds).
COLUMNS = [("col-todo", "To do", ["proposed", "todo"]),
           ("col-progress", "In progress", ["in progress"]),
           ("col-review", "Awaiting review", ["AWAITING REVIEW"]),
           ("col-done", "Done", ["done"]),
           ("col-dropped", "Dropped", ["skipped"])]
GROUP = {s: i for i, (_, _, ss) in enumerate(COLUMNS) for s in ss}


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]



def table_span(lines):
    """(header index, index after the last contiguous table row)."""
    for i, line in enumerate(lines):
        if line.startswith("|") and i + 1 < len(lines) and set(lines[i + 1].replace("|", "").strip()) <= set("-: "):
            end = i + 2
            while end < len(lines) and lines[end].startswith("|"):
                end += 1
            return i, end
    sys.exit("tracker: no status table found")


def row(item, what, status, ref):
    return f"| {item} | {what} | {status} | {ref} |"


def check_status(status):
    if status not in STATUSES:
        sys.exit(f"tracker: unknown status {status!r}; use one of: {', '.join(STATUSES)}")


def problems(lines):
    out = []
    head, end = table_span(lines)
    width = len(cells(lines[head]))
    ids = set()
    for n in range(head + 2, end):
        c = cells(lines[n])
        if len(c) != width:
            out.append(f"line {n + 1}: {len(c)} cells, expected {width}: {lines[n]}")
        elif c[2] not in STATUSES:
            out.append(f"line {n + 1}: unknown status {c[2]!r}")
        if c and c[0] in ids and c[0] != "-":
            out.append(f"line {n + 1}: duplicate item {c[0]!r}")
        ids.add(c[0] if c else "")
    for n in range(end, len(lines)):
        if lines[n].startswith("|"):
            out.append(f"line {n + 1}: table row outside the table (after a blank line?): {lines[n]}")
    return out



def group_rows(lines, head, end, moved=None):
    """Keep table rows grouped by status in flow order; the moved row goes last in its group."""
    body = lines[head + 2:end]
    if moved is not None:
        body.append(body.pop(moved))
    key = lambda r: GROUP.get((cells(r) + ["", "", ""])[2], 0)
    lines[head + 2:end] = sorted(body, key=key)


def canvas_of(tracker):
    return tracker.with_name(tracker.stem + ".canvas.json")


def load_canvas(canvas):
    try:
        data = json.loads(canvas.read_text()) if canvas.exists() else {}
    except ValueError:
        print(f"canvas: {canvas.name} is not valid JSON; fix it, then run sync", file=sys.stderr)
        return None
    data.setdefault("nodes", []), data.setdefault("edges", [])
    return data


def save_canvas(canvas, data):
    tmp = canvas.with_name(canvas.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, canvas)


def add_text(box, key, text):
    box[key] = f"{box[key]}\n\n{text}" if box.get(key) else text


def sync_board(tracker, lines, moved=None, note=None):
    """Make the canvas board match the table. moved: the item just changed; note: text for its box."""
    canvas = canvas_of(tracker)
    data = load_canvas(canvas)
    if data is None:
        return
    nodes = data["nodes"]
    head, end = table_span(lines)
    rows = [c for c in (cells(lines[n]) for n in range(head + 2, end))
            if len(c) > 2 and c[0] not in ("", "-") and c[2] in GROUP]
    if not rows:
        return
    before = json.dumps(data, sort_keys=True)
    byid = {n.get("id"): n for n in nodes}
    for hid, title, _ in COLUMNS:
        if hid not in byid:
            byid[hid] = {"id": hid, "title": title, "kind": title}
            nodes.append(byid[hid])
    for item, what, status, *_ in rows:
        hid, title, _ = COLUMNS[GROUP[status]]
        box = byid.get(item)
        if box is None:
            box = byid[item] = {"id": item, "title": f"{item}. {what}"}
            nodes.append(box)
        if box.get("column") != hid:
            nodes.remove(box); nodes.append(box)              # last in its new column
            box.pop("x", None); box.pop("y", None)            # the page stacks it under the header
            box.update(column=hid, kind=title)
        box["status"] = status
        if item == moved:
            where = title
            if note:
                add_text(box, "details", note)
    if json.dumps(data, sort_keys=True) != before:
        save_canvas(canvas, data)
    if moved is not None:
        print(f"{moved} -> {where}")


def note_to_box(tracker, text):
    """A note "C: ..." also goes into box C's details, if there is a box C."""
    m = re.match(r"([\w.-]+):\s+(.+)", text, re.S)
    canvas = canvas_of(tracker)
    data = load_canvas(canvas) if m and canvas.exists() else None
    box = next((n for n in data["nodes"] if n.get("id") == m[1]), None) if data else None
    if box:
        add_text(box, "details", m[2])
        save_canvas(canvas, data)


BOX_KEYS = {"title", "summary", "details", "kind", "section", "column", "status"}


def edit_box(tracker, bid, pairs):
    """box <id> key=value ... : set (key=), append (key+=) or remove (key= with no value) fields."""
    canvas = canvas_of(tracker)
    data = load_canvas(canvas)
    if data is None:
        return 1
    box = next((n for n in data["nodes"] if n.get("id") == bid), None)
    if box is None:
        box = {"id": bid}
        data["nodes"].append(box)
    for pair in pairs:
        key, sep, value = pair.partition("=")
        append = key.endswith("+")
        key = key.rstrip("+")
        if not sep or key not in BOX_KEYS:
            sys.exit(f"canvas: expected key=value or key+=value, key one of {', '.join(sorted(BOX_KEYS))}: {pair!r}")
        if append:
            add_text(box, key, value)
        elif value:
            box[key] = value
        else:
            box.pop(key, None)
    save_canvas(canvas, data)
    print(f"box {bid}: {', '.join(p.partition('=')[0] for p in pairs)}")
    return 0


def describe(o):
    op = o.get("op")
    if op == "move":
        return f"moved {o['id']}"
    if op == "layout":
        return "reset the layout"
    if op == "upsert_node":
        n = o.get("node", {})
        fields = ", ".join(f"{k}={str(v)[:60]!r}" for k, v in n.items() if k not in ("id", "x", "y"))
        return f"edited box {n.get('id')}: {fields}" if fields else f"added box {n.get('id')}"
    if op == "delete_node":
        return f"deleted box {o['id']}"
    if op == "add_edge":
        return f"added arrow {o['from']} -> {o['to']}" + (f" {o['label']!r}" if o.get("label") else "")
    if op == "update_edge":
        return f"relabelled arrow {o['id']} to {o.get('label', '')!r}"
    if op == "delete_edge":
        return f"deleted arrow {o['id']}"
    return json.dumps(o)


def new_log(tracker):
    """What the user changed on the canvas since the last call, one short line each."""
    log = canvas_of(tracker).with_name(canvas_of(tracker).name + ".log.jsonl")
    seen = log.with_name(log.name + ".seen")
    lines = log.read_text().splitlines() if log.exists() else []
    start = int(seen.read_text() or 0) if seen.exists() else 0
    if start > len(lines):
        start = 0                                          # the log was replaced
    out = []
    for line in lines[start:]:
        try:
            o = json.loads(line)
        except ValueError:
            continue
        text = f"{o.get('t', '')} {describe(o)}"
        if out and o.get("op") == "move" and out[-1].endswith(f" moved {o['id']}"):
            out[-1] = text                                 # a drag in steps: keep the last
        else:
            out.append(text)
    seen.write_text(str(len(lines)))
    print("\n".join(out) if out else "canvas: no changes by the user since the last look")
    return 0


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    note = None
    if "--note" in argv[3:]:
        k = argv.index("--note", 3)
        if k + 1 >= len(argv):
            sys.exit("tracker: --note needs a text")
        note, argv = argv[k + 1], argv[:k] + argv[k + 2:]
    cmd, path = argv[1], Path(argv[2])
    if cmd == "skip" and len(argv) == 4:
        cmd, argv = "set", [*argv[:3], argv[3], "skipped"]
    if cmd == "box" and len(argv) >= 5:
        return edit_box(path, argv[3], argv[4:])
    if cmd == "log" and len(argv) == 3:
        return new_log(path)
    lines = path.read_text().split("\n")
    head, end = table_span(lines)

    if cmd == "set" and len(argv) in (5, 6):
        item, status = argv[3], argv[4]
        check_status(status)
        for n in range(head + 2, end):
            c = cells(lines[n])
            if c[0] == item:
                ref = argv[5] if len(argv) == 6 else c[3] if len(c) > 3 else "-"
                lines[n] = row(item, c[1], status, ref)
                old = c[2] if len(c) > 2 else ""
                group_rows(lines, head, end, n - head - 2 if GROUP.get(old) != GROUP[status] else None)
                break
        else:
            sys.exit(f"tracker: no row with item {item!r}")
    elif cmd == "add" and len(argv) in (6, 7):
        item, what, status = argv[3], argv[4], argv[5]
        check_status(status)
        if any(cells(lines[n])[0] == item for n in range(head + 2, end)):
            sys.exit(f"tracker: item {item!r} already exists; use set")
        lines.insert(end, row(item, what, status, argv[6] if len(argv) == 7 else "-"))
        group_rows(lines, head, end + 1)
    elif cmd == "note" and len(argv) == 4:
        note = argv[3]
    elif cmd == "check" and len(argv) == 3:
        found = problems(lines)
        print("\n".join(found) if found else "tracker: ok")
        return 1 if found else 0
    elif cmd == "sync" and len(argv) == 3:
        sync_board(path, lines)
        return 0
    else:
        sys.exit(__doc__)

    if note is not None:
        while lines and lines[-1] == "":
            lines.pop()
        lines.append(f"- {note}" if cmd == "note" else f"- {argv[3]}: {note}")
        lines.append("")
    path.write_text("\n".join(lines))
    if cmd in ("set", "add"):
        sync_board(path, lines, moved=argv[3], note=note)
    elif cmd == "note":
        note_to_box(path, note)
    found = problems(lines)
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
