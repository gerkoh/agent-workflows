"""Template builder for an explorer notebook. Copy to the scratchpad, fill in the sections, run:

    uv run python -I notebook_builder.py <output.ipynb>

Writes plain nbformat-4 JSON with no outputs (so the file holds no data and needs no nbformat package).
Edit this script and regenerate; do not hand-edit the .ipynb. Cell sources are r''' strings: write the code
exactly as it should appear in the notebook.
"""

import json
import sys

cells = []


def md(src: str) -> None:
    cells.append({"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)})


def code(src: str) -> None:
    cells.append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
                  "source": src.strip("\n").splitlines(keepends=True)})


# ── 1. Title ────────────────────────────────────────────────────────────────
md(r'''
# <Topic> explorer

<One sentence: the question this notebook answers.>

| Section | Source / API | What it answers |
|---|---|---|
| 1 | <source A> | <...> |
| 2 | Verdict | <the figure being reproduced> |

**Quick check:** `verdict` (section 2), `<other deciding variable>` (section 1).

> **Outputs contain <personal data / secrets>.** Clear all outputs before committing this notebook.
''')

# ── 2. Parameters ───────────────────────────────────────────────────────────
code(r'''
# ── Parameters ───────────────────────────────────────────────────────────────
SUBJECT_ID = "<id>"
FROM_DATE = "YYYY-MM-DD"
TO_DATE = "YYYY-MM-DD"
EXPECTED = {"<item>": 0.0}          # the figures the user reported
SHOW_DETAIL = False                 # extra raw dumps and summaries
ENV_BLOCKS = {"svc": "<Service (Prod)>"}  # service -> '#! <name>' block in .env; only that block is read
LOOKBACK_DAYS = 0                   # widen the app's query; 0 = the app's behaviour
ASSUMED_CODES = {"<X>"}             # assumption: confirm with <owner>
''')

# ── 3. Imports + environment check ──────────────────────────────────────────
code(r'''
import io
import json
import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
from dotenv import dotenv_values
from IPython.display import Markdown, display

pd.set_option("display.max_rows", 200)
pd.set_option("display.max_columns", 50)
pd.set_option("display.width", 250)

ENV_PATH = next(p / ".env" for p in (Path.cwd(), Path.cwd().parent) if (p / ".env").exists())
ACTIVE = dotenv_values(ENV_PATH)  # top-level values: used only to show which environment is active


def env_block(name: str) -> dict:
    """KEY=value lines under '#! <name>' (commented ones un-commented; active lines win). Raises if absent."""
    active, commented, inside, found = [], [], False, False
    for line in ENV_PATH.read_text().splitlines():
        s = line.strip()
        if s.startswith("#!"):
            inside = s[2:].strip() == name
            found = found or inside
        elif inside and re.match(r"#?\s*[A-Za-z_]\w*\s*=", s):
            (commented if s.startswith("#") else active).append(s.lstrip("#").strip())
    if not found:
        raise KeyError(f"no '#! {name}' block in {ENV_PATH}")
    parse = lambda ls: dotenv_values(stream=io.StringIO("\n".join(ls)))  # noqa: E731
    return {**parse(commented), **parse(active)}


def host(url) -> str:
    return urlparse(url or "").hostname or "-"


CFG = {svc: env_block(block) for svc, block in ENV_BLOCKS.items()}
REQUIRED = {"svc": ("<SVC_URL>", "<SVC_USER>", "<SVC_SECRET>")}  # URL key first
for svc, keys in REQUIRED.items():
    print(f"[{ENV_BLOCKS[svc]}]")
    for key in keys:
        print(f"  {key:20s} {'set' if CFG[svc].get(key) else 'MISSING'}")  # never print values
    print(f"  host: {host(CFG[svc].get(keys[0]))}   (active .env: {host(ACTIVE.get(keys[0]))})")
''')

# ── 4. Helpers ──────────────────────────────────────────────────────────────
code(r'''
def trim(obj, n=2):
    """Display only: drop OData noise, cut long lists."""
    if isinstance(obj, dict):
        return {k: trim(v, n) for k, v in obj.items()
                if k != "__metadata" and not (isinstance(v, dict) and "__deferred" in v)}
    if isinstance(obj, list):
        return [trim(v, n) for v in obj[:n]] + ([f"... {len(obj) - n} more"] if len(obj) > n else [])
    return obj


def show(title: str, df: pd.DataFrame) -> None:
    display(Markdown(f"**{title}** — {len(df)} rows"))
    display(df)


def show_json(title: str, obj) -> None:
    text = json.dumps(trim(obj), indent=2, default=str)[:4000]
    display(Markdown(f"**{title}**\n```json\n{text}\n```"))


def fetch_all(label: str, url: str, params: dict, **kwargs) -> list[dict]:
    """<Mirror of app function X>: GET with paging; raises on HTTP errors."""
    items, pages = [], 0
    while url and pages < 100:
        pages += 1
        r = requests.get(url, params=params, timeout=60, **kwargs)
        r.raise_for_status()
        body = r.json()
        items.extend(body.get("<results_key>", []))
        url, params = body.get("<next_link_key>"), None
    print(f"{label}: {len(items)} items over {pages} page(s)")
    return items
''')

# ── 5. One section per source ───────────────────────────────────────────────
md(r'''
## 1. <Source A>

One record = <what it represents>. Field quirks:
- `<field>` is null; derive from `<other fields>` (**seen live <date>**)
- `<field>` may be missing on <case> (**unverified**, <source>)
''')

code(r'''
raw_a = fetch_all("<Source A>", "<url>", {"<param>": SUBJECT_ID})
for value in sorted({r.get("<parsing_field>") for r in raw_a}, key=str):
    show_json(f"Raw: <parsing_field> = {value}", next(r for r in raw_a if r.get("<parsing_field>") == value))
''')

code(r'''
A_COLUMNS = ["<unit>", "<field>", "<derived>"]
a_df = pd.DataFrame([{
    "<unit>": r.get("<unit_field>"),
    "<field>": r.get("<field>"),
    "<derived>": None,  # make derivations explicit columns
} for r in raw_a], columns=A_COLUMNS)
show("<Source A>, one row per <unit>", a_df)
if SHOW_DETAIL:
    show("<Source A>: <status_field> counts",
         a_df["<field>"].value_counts(dropna=False).rename_axis("value").reset_index(name="rows"))
''')

# ── 6. Verdict ──────────────────────────────────────────────────────────────
md(r'''
## 2. Verdict

`<formula>`, where `<input>` comes from section 1. Rows without an expected figure are shown but not judged.
''')

code(r'''
def row(kind, item, formula, computed, expected=None):
    ok = expected is not None and computed is not None and abs(computed - expected) < 0.005
    return {"kind": kind, "item": item, "formula": formula, "computed": computed, "expected": expected,
            "result": "-" if expected is None else ("MATCH" if ok else "MISMATCH")}


x, a, b = 0.0, 1, 0  # inputs from the sections above
verdict = pd.DataFrame([
    row("in scope", "<item>", f"{x:g} × ({a} − {b}) / {a}", round(x * (a - b) / a, 2), EXPECTED["<item>"]),
    # out-of-scope / unclassified rows: no expected, so they show but are not judged
], columns=["kind", "item", "formula", "computed", "expected", "result"])
show("Verdict", verdict)
print(f"{(verdict['result'] == 'MATCH').sum()} of {verdict['expected'].notna().sum()} MATCH")
''')

nb = {
    "cells": cells,
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                 "language_info": {"name": "python"}},
    "nbformat": 4,
    "nbformat_minor": 5,
}
for i, c in enumerate(nb["cells"]):
    c["id"] = f"cell-{i:02d}"
with open(sys.argv[1], "w") as fh:
    json.dump(nb, fh, indent=1)
    fh.write("\n")
print("wrote", sys.argv[1], len(cells), "cells")
