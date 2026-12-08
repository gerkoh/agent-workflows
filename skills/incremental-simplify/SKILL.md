---
name: incremental-simplify
description: Work through a file or change one edit at a time, simplifying and grounding every claim in a measurement. Use when the user says "step by step", "one by one", "go slowly", "incrementally", "let's go through this file", or when cleaning up a large AI-generated edit, an over-engineered abstraction, speculative configuration, or comments and docstrings that may no longer be true. Also use when the user wants to make code readable and verifiable rather than merely working.
---

# Incremental simplify

Small, verified steps. Each step is one idea, checked against reality, with every
caller and test brought along in the same step.

The goal is not code that works — it is code a human can verify by reading it. The
user is that reader, and they review between steps. Everything below serves that:
names in their vocabulary, claims they can re-measure, and small enough diffs to
hold in your head at once.

## The loop

1. **One change per turn.** One function, one constant, one concern. Show the new
   text and say what changed and why. Then stop.

   Two asks in one message is still two turns. When the user says "X is wrong, and
   also change Y", do X, report it, and name Y as the next step — do not bundle them
   because both look small and you have the measurements for each. The point of
   stopping is that they review between steps, and a two-concern diff denies them
   that. Measuring both at once is fine and often cheaper; *shipping* both is not.
2. **Verify before restating.** If the code or a comment makes a factual claim,
   check it before you rewrite it. Most stale comments were true once.
3. **Simplify by deleting.** Remove the cap, the parameter, the branch. Add it back
   when a real run proves it is needed — not on speculation.
4. **Chase the removal.** Callers, tests, prompts, docs, exports — in the same step.
   Never leave a dangling reference for the next turn.
5. **Run the tests. Report the number.** Then `git add` the touched files if the
   user asked for that.

## Verify before you restate

A comment saying "comfortably clear of the largest tab" is a measurement someone
did once. Re-do it. Write a throwaway script in the scratchpad, run it against real
data, and put the number in the comment.

When the measurement contradicts the comment, say so plainly and correct it. That
finding is usually worth more than the edit you were asked for.

Applies equally to the user's premises and your own earlier statements. If the user
says "the rules already reference the tab" or "we're on model X", check. Being wrong
about the premise makes every downstream decision wrong. Correct it in a sentence,
with the evidence, and carry on.

**Make comments falsifiable.** State the number *and* how to regenerate it:

```python
# Measured over the four reference workbooks, this reads all but four tabs in one
# call. Re-measure with len(_tab_body(_retained(df))).
```

A reader can now prove this wrong. That is the point.

**Two lines, not ten.** A measurement earns a comment the size of the decision, not
the size of the investigation. You will have measured three alternatives and found a
vivid worst case; the comment gets the chosen number and the re-measure expression.
The rejected options, the runner-up numbers and the anecdote all go in the message to
the user, which they read once, rather than in the file, which they read forever.

If the constant is obvious once you know one fact, state that fact and stop:

```python
# The cap only clips outliers — 40 of the 45 tabs in the two sample
# spreadsheets are under it. Re-measure with sorted(len(_opening_text(df)) for df in tabs).
```

Not the same thing at four times the length: which caps you tried, what each cost,
which tab was worst and by how much, and a second paragraph justifying the first.
When a comment reaches a blank `#` line, it has become a report — cut it back.

## Simplify by deleting

Default to removing:

- caps, limits and `max_*` parameters whose value nobody can justify
- the flags and `break`s that exist only to service those caps
- optional parameters with one caller that always passes the default
- a docstring paragraph explaining machinery that could just be deleted
- unverifiable justifications ("~15k tokens", "should be enough")

Before removing a guard, measure what it was guarding against, and state the new
worst case. "Unbounded" is fine if the bound is the input itself and the input is
known-small; say which.

Removing behaviour is not a readability edit. Confirm it, or a stated user
preference covers it ("simplify first, add back when I hit issues").

## Naming: speak the reviewer's language

The reader is a human verifying this by eye. Names should be the words they already
use for the thing — the domain's vocabulary, not the implementation's. A name that
needs its docstring to be understood is the wrong name.

Listen for the user's own words, in this conversation and in the surrounding code
and prompts, and use exactly those. If they say "tab", never write "sheet".

- **the domain noun the user says out loud** — a workbook has tabs, so `list_tabs`,
  `read_tab`, `search_tabs`; not `tab_index`, `tab_to_text`
- **what it returns**, not what it does to it — `_cell_text` over `_clean`
- **verbs for transforms** — `_drop_empty` over `_retained`
- **the output format** — `_as_tsv` over `_tab_body`
- **the caller's vocabulary** — `read_tab` when the tool calling it is
  `summarise_workbook`

Implementation words that leak into names are a smell: `_retained` describes what
the function did to the frame internally, `_drop_empty` describes it in the reader's
terms. Same for `index`, `body`, `handle`, `process`, `data`, `info`, `helper`.

Renaming is a real change: update every import, `__all__`, test and caller in the
same step, then run the tests.

## Docstrings and comments

- one line for what it actually does; a short paragraph only for the non-obvious part
- explain the surprising thing, not the mechanism the reader can see
- no restating the signature in prose
- keep the concrete oddity ("the `Unnamed: 3` placeholders pandas invents") and cut
  the general theory
- examples earn their place when they show behaviour a sentence cannot

**Describe the function, not its callers.** A shared helper must not encode one
caller's policy or one dataset's numbers. Negative example:

```python
"""Parse every tab of an XLSX given as bytes.

Slow — ~2s for the 32-tab sample workbook — so callers hold the
result for a whole request rather than re-parsing per tool call.
"""
```

Three faults: it names a private file the reader has never seen, it pins a number
to that one file, and "hold the result for a whole request" is the caller's
lifecycle, which this function knows nothing about. Rewritten:

```python
"""Parse an XLSX into one DataFrame per tab, keyed by tab name.

Every tab is parsed eagerly, which is the expensive part — seconds for a
workbook with dozens of tabs. Parse once and keep the result.
"""
```

Same warning, now true of any workbook, and the caching policy stays at the call
site where it is decided.

**Where measurements belong.** This does not contradict grounding claims in numbers
— it locates them. Put the measurement where the *decision* lives:

- a constant, a threshold, or a deliberate omission (no cap, no retry) is a
  decision — justify it with real numbers, and say how to re-measure
- the ambient cost of a generic operation is not a decision — describe it in terms
  that survive a new dataset ("scales with tab count"), not "2s for <our file>"

**Never rewrite hand-written prose without asking.** Module docstrings and long
comments are often the author's. Improve the code around them; ask before touching
the voice. If the user says they wrote it, restore their text verbatim.

## Working with a red test suite

Many repos have pre-existing failures. Establish a baseline before believing you
broke something:

```bash
git stash -q && <test command>; git stash pop -q
```

Same failure count before and after means those failures are not yours. Say that
explicitly rather than reporting a scary number.

## What to raise, not fix

While editing you will find real problems outside the current step — a dead config
path, an unreachable branch, a dangling external reference. Note it in one line at
the end of the step and let the user choose. Do not silently expand the change.

If they decline a suggestion, drop it and do not re-raise.
