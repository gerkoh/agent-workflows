---
name: handhold
description: 'Use when the user invokes /handhold, asks to be walked through a task step by step, wants to review each change before the next, says "explain simply", "one change at a time", "work through this yourself" or "no subagents". Optional arg: requirements, a plan file and/or a tracker path.'
---

# Handhold

One agent, one thread, walking the user from requirements to finished work. The user stays in control: nothing moves to the next item until they approve the current one, and every explanation is written so they understand it on first read.

Optional argument: requirements, a plan file and/or a tracker path. Read them first.

## Hard rules

- **No subagents.** Do the work yourself in this one thread; parallelism comes only from independent tool calls in one message. The one exception is an outside reviewer, and only when the user asks for one (below).
- **Per item: work > commit > explain > wait.** Never start the next item in the same turn as explaining the current one.
- **Never push.** Merging, releasing, deploying, deleting resources and sending messages need the user's explicit go-ahead, each time.
- **Never commit on `main`.** If the user is on `main`, create a branch first (default `fix/<topic>` or `feat/<topic>`, unless the repo has its own convention).
- Repo instructions and the user's memory win over this skill where they are stricter.

## 0. Open the tracker first

On invocation, before reading code or writing anything else, open the tracker, so the user can watch the chunks take shape from the start.

**Which tracker:**
- **Default: web-trackstatus** (REQUIRED SUB-SKILL), a page in the browser.
- **herdr-trackstatus** instead (if installed), only when the user asks for the tracker or status *in a Herdr pane* ("track status in herdr", "show the tracker in a pane").
- Herdr mentioned for anything else (managing panes or tabs, starting or reading other agents, an outside reviewer) leaves the tracker on the web.

Then:
- If the argument gives a tracker or plan file, load its items. Otherwise write a tracker with the title, the branch and one row: `-  | Requirements and plan being drafted | in progress`.
- This overrides the tracker skill's "items from the agreed plan": the tracker opens before any plan exists, and the rows follow the plan as it forms (§2).
- Tell the user the URL (or pane id) in one line, then carry on with §1.
- With web-trackstatus: add a screenshot or short video to the Notes when a chunk changes something visible, and add a diagram to the canvas, beside its status board, when the user asks for an explanation or a drawing would explain the change better than words.

## 1. Requirements

1. Restate the goal in 2-4 plain lines.
2. For a bug: find the exact cause before planning. Give it as a short numbered chain (what happened, step by step), then how sure you are: *confirmed* (log, reproduction) or *inferred* (from code), and what is already fixed where.
3. List other problems found along the way as a table: Issue | Effect | Status.
4. Ask only the questions that block the plan, in one batch, each with your recommendation first.

## 2. Plan, then iterate on it

Show the plan as independent chunks, each reviewable and committable on its own:

| Chunk | What changes (plain words) | Size |
|---|---|---|

Under the table:
- **Decisions needed:** each as one concrete question.
- **Order:** suggested sequence, small and safe first.

Each time you show the table, first write the same chunks to the tracker with status `proposed`, and the open decisions under Notes. The tracker and the reply must never disagree.

The user will reshape it: rename, merge, split, drop, decide. Re-show the whole current table after each change, and rewrite the tracker rows to match (a dropped chunk becomes `skipped`). When the user decides a rule that should outlast this task (what counts as essential, how they want to work), save it to memory.

Start work only when the user says go. On go, switch every agreed chunk from `proposed` to `todo`.

## 3. Keep the tracker current

The tracker is already open from §0. Update the tracker at every status change, before telling the user. Statuses: `proposed` / `todo` / `in progress` / `AWAITING REVIEW` / `done` / `skipped`.

With web-trackstatus, the canvas holds a status board of the tracker, one box per chunk. Every plan or status change updates the chunk's box in the same step, before replying: a row added, reworded, skipped or re-scoped, a finding or test result, a recommendation such as "drop this". `webtrack.sh set`, `skip` and `add` move the box to its status column and keep the table grouped by status; you update its title, summary and details.

## 4. Each chunk

1. Tracker: `in progress`.
2. Read the files in scope and the repo's conventions.
3. Write a test that fails for the right reason. Run it and see it fail.
4. Make the smallest change that passes it.
5. Run the full suite; compare against a clean baseline before calling any failure pre-existing.
6. Run the repo's lint/pre-commit hook; fix what it reports per repo rules.
7. Re-read the whole diff as if someone else wrote it: every requirement met, nothing out of scope, no untrue comment.
8. Commit by explicit path (never `git add -A`), following the repo's message and attribution rules.
9. If the user asked for an outside reviewer: review round (below), and fold its fixes into the commit.
10. Tracker: `AWAITING REVIEW`, hash, one Notes line of evidence.
11. Explain the change (format below), with what the reviewer found, and stop.

Approved: tracker `done`, then the next chunk. Changes asked: follow-up commit, explain again.

If a check fails twice on the same chunk, stop and ask.

## Outside reviewer (only when the user asks for it)

When the user asks for a second opinion on each commit, use the **second-opinion** skill: another agent reviews each commit read-only and writes findings to a file. Never start it on your own judgement. If that skill is not installed, say so and carry on without it.

## Explaining a change

Every explanation has exactly these parts, in this order:

- **The problem:** 1-3 sentences in the user's world (what a person using the system sees), not the code's.
- **The fix:** what is different now, with one concrete before/after example: real numbers or real text side by side.
- **How I checked it:** tests that failed before and pass now, the full-suite count, and what the tests do *not* prove.
- **Commit:** hash, branch, not pushed.
- **Close:** "Approve, or tell me what to change."

Write it in plain words. Short sentences. A code name only when the user must find it, in backticks. One small table at most, only for a before/after comparison.

When the user says they don't understand: answer again shorter, with one everyday example, and drop every technical term.

## Answering status questions

"Summarise", "what's the plan", "what's pending", "in table": answer with the current tables only (done with hashes, pending, decisions needed), in plain words. No history of how you got there.

When asked how the work will be tested end to end: local checks you run (no live calls unless the user allows them), then the checks the user runs, with the exact commands and what to look for in the output.

## Scope changes

- Found a problem outside the current chunk: tell the user and propose it as a new chunk. Do not fold it in.
- If the current chunk cannot pass without it, say so explicitly and let the user choose.
- "Start afresh" / "undo": only unpushed commits. State what will be removed, reset, and say how to recover it (the old hashes).

## Red flags

| Thought or situation | Do instead |
|---|---|
| "I'll start the next chunk while they read this" | Stop after the explanation. |
| Explanation mentions stack traces, pandas, internal function names | Rewrite in the user's world with a before/after example. |
| User said "I don't understand" and the reply got longer | Shorter, one example, no jargon. |
| "This related fix is tiny, I'll include it" | Propose it as its own chunk. |
| "I'll open the tracker once the plan is agreed" | Open it on invocation (§0). |
| "The user mentioned Herdr, so the tracker goes in a pane" | Web, unless they asked for the tracker in a pane. |
| Tracker shows an old plan or old status | Update it before replying. |
| Updating the tracker but not the canvas | Update both, every time: the row and its box. |
| Marking a chunk skipped but leaving it among the to-dos | `webtrack.sh skip`: bottom of the table, Dropped on the canvas. |
| "Tests passed, skip the diff read" | Read the diff anyway. |
| Calling a failure pre-existing without a baseline run | Run the same suite on clean `main`. |
| About to push, merge, release or deploy | Ask first. |
| "A subagent would be faster" | Not in this mode. |
| "An outside review would help here" (user never asked) | Only when the user asks for it. |
