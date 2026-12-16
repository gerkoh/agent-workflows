---
name: drawio
description: Use when creating or editing a draw.io (.drawio) diagram — data flow, architecture, network or security diagrams, or redrawing an image of one as draw.io.
---

# draw.io diagrams

## Arrows

- One-way only, from the caller to the callee. Where data goes both ways, write `(r/w)` in the
  label; never draw a double-headed arrow.
- No two arrows share a line segment: two one-way arrows on one line read as a double-headed arrow.
  Give each its own lane.
- No arrow passes through a box.
- Give every edge fixed points (`edgeStyle=none` with explicit points and exit/entry constraints),
  so draw.io draws exactly the route you checked.

## Labels

- Nothing overlaps a box: labels stay off boxes, group borders and other arrows.
- Every label is a claim. Put on the diagram only what the source (code, config, docs or the
  user) shows, using its exact names rather than a paraphrase or a better-known term. Leave out
  anything you can't substantiate, and say what you left out.
- No working notes on the diagram (which repo or branch it was checked against, dates, "not
  inspected live"): diagrams go into official documents. Report provenance in chat instead.

## Colours

| Element | Style |
|---|---|
| External systems and actors | grey `#f5f5f5` / `#666666`, bold text |
| Services and processes | blue rounded `#dae8fc` / `#6c8ebf` |
| Data stores | yellow cylinders `#fff2cc` / `#d6b656` |
| Other internal systems | green `#d5e8d4` / `#82b366` |
| Groups and boundaries | dashed containers, one stroke colour per kind of group |
| Arrows | grey `#666666` |

Use the same style for the same kind of element everywhere. If the diagram uses more than one kind
of group, add a legend.

## Layout

- Place every box on a 10 px grid with explicit geometry, so the file looks the same wherever it
  opens.
- Give cells stable, meaningful ids (`api`, `orders-db`, `api-to-orders-db`), so a later edit
  changes only what it means to change.

## Before handing over

1. Check by script that no arrow crosses a box, no two arrows share a segment, and no label
   overlaps a box, a border or another label.
2. Render a PNG preview (the draw.io CLI `drawio -x -f png`, or Pillow when it isn't installed),
   look at it, and fix what you see.
3. Confirm the file parses as XML.
