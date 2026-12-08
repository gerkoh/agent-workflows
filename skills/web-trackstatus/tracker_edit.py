#!/usr/bin/env python3
"""Edit a tracker's status table safely, by item id.

    tracker_edit.py set   <tracker.md> <item> <status> [ref]
    tracker_edit.py add   <tracker.md> <item> <what> <status> [ref]
    tracker_edit.py note  <tracker.md> <text>
    tracker_edit.py check <tracker.md>

Rows are found by their Item cell, never by matching row text, and new rows go
directly after the last table row: a blank line ends a markdown table, so a row
added after one would show as plain text.
"""
import sys
from pathlib import Path

STATUSES = ["proposed", "todo", "in progress", "AWAITING REVIEW", "done", "skipped"]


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


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    cmd, path = argv[1], Path(argv[2])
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
                break
        else:
            sys.exit(f"tracker: no row with item {item!r}")
    elif cmd == "add" and len(argv) in (6, 7):
        item, what, status = argv[3], argv[4], argv[5]
        check_status(status)
        if any(cells(lines[n])[0] == item for n in range(head + 2, end)):
            sys.exit(f"tracker: item {item!r} already exists; use set")
        lines.insert(end, row(item, what, status, argv[6] if len(argv) == 7 else "-"))
    elif cmd == "note" and len(argv) == 4:
        while lines and lines[-1] == "":
            lines.pop()
        lines.append(f"- {argv[3]}")
        lines.append("")
    elif cmd == "check" and len(argv) == 3:
        found = problems(lines)
        print("\n".join(found) if found else "tracker: ok")
        return 1 if found else 0
    else:
        sys.exit(__doc__)

    path.write_text("\n".join(lines))
    found = problems(lines)
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
