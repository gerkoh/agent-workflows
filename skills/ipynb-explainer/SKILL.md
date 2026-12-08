---
name: ipynb-explainer
description: Use when the user asks to explore, reproduce, or experiment with an issue, API, dataset or calculation and wants to run it and inspect each intermediate state themselves, or asks for a Jupyter notebook (.ipynb) that shows what APIs or functions return in a dataframe-like, organised format.
---

# ipynb-explainer

## Overview

The deliverable is a notebook **the user runs**, so they can check every claim against live state themselves,
not take your word for it. Each step shows its raw input, a flattened table, and the named variable that holds it.
The last step reproduces the figure in question with an explicit MATCH or MISMATCH.

## Scope: prove one claim, nothing else

The notebook contains **only** the steps that prove or disprove the claim currently being debugged.

- **Decompose the claim into small steps that follow the code path.** One section per step: the input to that
  step, the exact lines that run (copied, with `file.py:line` in a comment), and the state they produce. The reader
  should be able to see where the value first goes wrong. When the bug is in a function, step *through* it rather
  than only calling it.
- **Leave out everything unrelated.** No other issues found along the way, no other ticket findings, no
  "while we're here" reconciliations. If the user is debugging a pandas index bug, the notebook is about that bug.
  A related finding belongs in its own notebook, made only when the user asks.
- **No tooling chatter.** No git calls or repo state (branch, HEAD, `git diff --stat`, `git show` to load old
  code), no "no credentials are read" banners, no file counts, no environment printouts unless the notebook
  actually calls a service. To show the buggy behaviour, run the buggy lines inline, next to the fixed lines.
- Each step should be small enough that its output can be read in one screen.

## Notebook contract (cells, in order)

1. **Title (markdown):**
   - What question this answers.
   - A table `Section | Source/API | What it answers`.
   - **Quick check:** the 2–3 variables that prove or disprove the claim (e.g. `verdict`, `skipped`).
   - A data warning: `Outputs contain <PII/secrets>; clear outputs before committing`.
2. **Parameters (code):** every input the user might change, at the top: IDs, date range, the expected figures,
   `SHOW_DETAIL = False`, and the credential blocks. **Every assumption also goes here as a named constant with a
   comment**, e.g. `COUNTED_STATUSES = {"APPROVED"}  # confirm with <owner>`. That way the user can flip it and re-run.
3. **Environment check (code), only when the notebook calls a service:** read each service only from its own
   named block, with no fallback to the active values (template `env_block`). Print `KEY set` or `KEY MISSING`, and
   each host beside the active `.env` host. **Never values.** A notebook that reads local files or traces code skips
   this cell entirely; its setup cell is just imports and path setup.
4. **Helpers (code):**
   - `show(title, df)`: prints the title and row count, then displays the frame.
   - `show_json(title, obj)`: pretty JSON, trimmed of protocol noise and long lists.
   - `fetch_all(label, ...)`: handles paging, raises on HTTP errors, and prints `<label>: N items over P page(s)`.
5. **One section per step** of the code path being traced, or **per source** when the claim is about data from
   several sources (markdown + code), each with:
   - Markdown: what one record represents, and its field quirks. Tag each quirk **seen live (<date>)** or
     **unverified (<source>)**. Never state an unobserved quirk as fact.
   - Raw: `show_json` of one record per distinct value of the field that changes parsing (e.g. each `type`,
     each `status`).
   - A flattened DataFrame, one row per natural unit (day, order, line), with derived columns made explicit
     (`hours = end − start`, `counts`). Always build it as `pd.DataFrame(rows, columns=[...])`, so an empty response
     gives an empty table, not a crash.
   - At most one summary view per source, and only if it shows a fact the flat table doesn't (a calendar,
     a skipped-rows table). Anything else goes behind `if SHOW_DETAIL:`.
   - Results kept in clearly named globals so later cells and the user can inspect them.
6. **Verdict (markdown + code):**
   - State the formula and print the computed inputs (`n_items = 20, n_skipped = 2: [...]`).
   - Show `verdict` with columns `kind | item | formula | computed | expected | result` (template pattern), plus
     `N of M MATCH`.
   - Out-of-scope rows have no `expected` and are not judged.
   - A code in no known list is `unclassified`, never defaulted into the in-scope kind.

## Building it

- Generate the `.ipynb` from a builder script kept in the scratchpad (template: `notebook_builder.py` in this skill's
  folder). It writes plain JSON with **no outputs**. To change the notebook, edit the builder and regenerate; never
  hand-edit the JSON.
- Location: wherever the user asks. Otherwise use the repo's `docs/` or `notebooks/` folder, named
  `<topic>_explorer.ipynb`. Resolve repo files from `Path.cwd()` or its parent.
- Credentials come from the project's config. For `#! <name>` blocks in `.env`, use the template's `env_block`,
  not a hand-rolled parser.
- Call services directly with `requests` when the app's clients route through infrastructure the notebook can't
  reach. Mirror the app's real query (filters, paging, expansions) and name the function it mirrors.
  - If that query has a known gap, widen it behind a parameter whose off value is the app's behaviour
    (`LOOKBACK_DAYS = 31  # 0 = app`), and say so.
  - Prefer query shapes proven live over new ones. Mark any new field or parameter as unverified.

## Verifying before hand-off

1. Compile every code cell together.
2. Dry-run on stubs with `dryrun_harness.py` (this folder). Stub every record type and code you expect live, not just
   the happy path: null fields, missing keys, numbers as strings, codes the verdict doesn't use, an active `.env`
   block for the wrong environment.
3. If the user said not to run anything, stop here.
4. Otherwise run the code cells live **only for calls the user has already approved**, through the harness, with
   outputs printed to stdout and never saved into the notebook.
5. If a live call is blocked or denied, hand the user the exact command or cell to run. Don't work around it.

## Hand-off message (to the user)

1. Path to the notebook, and how to run it: open it in VS Code or Jupyter, pick the project's `.venv` kernel, Run All.
   Say where it must run from (VPN or VNet), if the hosts are private.
2. Which parameters to change.
3. One line per section: what it shows, and the variable to inspect.
4. The quick-check variables, and what values prove or disprove the claim.
5. Findings, each marked **live** or **stub-only**. A stub run proves the code works, not the claim. Also list the
   open assumptions and the credential blocks used.

## Common mistakes

| Mistake | Fix |
|---|---|
| Assuming a field is populated | Show the raw record first, and derive values from fields you actually saw |
| Quirk written as seen when it wasn't | Tag it seen live / unverified |
| Credentials silently fall back to another environment's block | `env_block` per service, and print the host beside the active one |
| A copied code list misses codes seen live | Unknown codes become `unclassified`; stub every code you expect |
| Every source gets every view; the notebook doubles in length | One summary only if it adds a fact; the rest goes behind `SHOW_DETAIL` |
| Silent `except` hides a failed source | Raise and show the HTTP status |
| Notebook covers every finding from the investigation | Only the claim being debugged; other findings get their own notebook on request |
| git / repo-state / environment cells in a code-tracing notebook | Drop them; run the buggy lines inline beside the fixed ones |
| Calling the buggy function as a black box | Step through its lines, one small section per step, citing `file.py:line` |
