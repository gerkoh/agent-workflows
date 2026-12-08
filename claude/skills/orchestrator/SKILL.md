---
name: orchestrator
description: 'Use when the user invokes /orchestrator or says "you are the orchestrator", "spawn subagents to do the work", "delegate everything to subagents", or wants the handhold workflow (requirements, plan, one reviewed change at a time) carried out by subagents instead of a single agent. Optional arg: requirements, a plan file and/or a tracker path.'
compatibility: Written for Claude Code (Agent tool with general-purpose, Explore and Plan subagents, SendMessage, worktree isolation). Other harnesses with subagents can adapt it.
---

# Orchestrator

The handhold workflow with workers. You walk the user from requirements to finished work, and every change is explained so they understand it on first read and approve it before the next. Subagents do the work; you plan, brief, review, commit, record and talk to the user.

Optional argument: requirements, a plan file and/or a tracker path. Read them first.

## Hard rules

- **Workers do the work.** Anything that edits files, runs builds or tests, or investigates is a subagent's job. You may do light read-only inspection to review a result (`git status`, `git diff`, reading a changed file) and edit the tracker.
- **Worker model:** the one the user's instructions or memory name for workers (e.g. "orchestrator workers: sonnet"), set as `model` on every Agent call; otherwise the harness default. A model the user names for one task wins for that task. When a worker model is set, never use `subagent_type: "fork"` (forks ignore the model). `general-purpose` for work that edits or runs commands; `Explore` or `Plan` for read-only research.
- **Per item: work > commit > explain > wait.** Do not start new items after explaining one until the user approves it. If the user approves a batch up front ("do 1, 2, 3"), run the batch, commit each item separately, then explain them together.
- **Never push.** Merging, releasing, deploying, changing cloud state, deleting resources and sending messages need the user's explicit go-ahead, each time, and are never delegated without passing that go-ahead on by name.
- **Always open a new branch for the work**, named as in "Branch and commit names" below unless the repo has its own convention, created from the branch the user is on. When one fix spans several repos, use **the same branch name in every repo**. Never commit on `main`.
- Repo instructions and the user's memory win over this skill where they are stricter (e.g. a read-only repo, no live calls).

## 1. Requirements

Read what the user gave you; send an `Explore` worker for anything that needs digging.

1. Restate the goal in 2-4 plain lines.
2. For a bug: get the exact cause first, as a short numbered chain, with how sure it is: *confirmed* (log, reproduction) or *inferred* (from code), and what is already fixed where.
3. Other problems found along the way: a table, Issue | Effect | Status.
4. Ask only the questions that block the plan, in one batch, each with your recommendation first.

## 2. Plan, then iterate on it

Show independent chunks, each reviewable and committable on its own:

| Chunk | What changes (plain words) | Repo | Size | Runs with |
|---|---|---|---|---|

`Runs with` says which chunks can go to workers in parallel (different files or repos) and which must wait. Under the table: **Decisions needed** (one concrete question each) and **Order**.

The user reshapes it; re-show the whole current table after each change. Save lasting decisions to memory. Start only when the user says go.

## 3. Track status

**Which tracker:**
- **Default: web-trackstatus** (REQUIRED SUB-SKILL), a page in the browser.
- **herdr-trackstatus** instead (if installed), only when the user asks for the tracker or status *in a Herdr pane* ("track status in herdr", "show the tracker in a pane").
- Herdr mentioned for anything else (managing panes or tabs, starting or reading other agents, an outside reviewer) leaves the tracker on the web.

Open it once the plan is agreed, with the plan's current wording, and tell the user the URL (or pane id) in one line. With web-trackstatus, ask workers to save screenshots or videos of visible changes into the tracker's `shots/` folder, and use the canvas when a diagram would explain the work better than words. Update the tracker at every status change (dispatched, worker done, verified, committed, awaiting review, done), before telling the user.

## 4. Each chunk

1. Tracker: `in progress`. Dispatch a worker with the prompt below, `run_in_background: true`. Independent chunks: one message, several Agent calls.
2. When it reports, read the diff yourself. For non-trivial work, send a fresh verifier (same worker model) the brief and the claims (not the worker's conclusions) to re-run the checks.
3. Wrong or incomplete: SendMessage the same worker with what is wrong and the evidence. After about 2 failed rounds, stop and ask the user.
4. Commit it yourself (below). If the user asked for an outside reviewer: review round (below); brief a worker with the fixes, amend.
5. Tracker: `AWAITING REVIEW`, hash, one Notes line of evidence.
6. Explain it (format below), with what the reviewer found, and stop.

Approved: tracker `done`, next chunk. Changes asked: brief a worker (SendMessage if it still has context), follow-up commit, explain again.

## Outside reviewer (only when the user asks for it)

When the user asks for a second opinion on each commit, use the **second-opinion** skill: another agent reviews each commit read-only and writes findings to a file. Never start it on your own judgement. Its fixes go to a worker, never into your own edits. If that skill is not installed, say so and carry on without it.

## Worker prompt

Workers start with zero context; every prompt stands alone.

```
Goal: <what to achieve and why it matters>
Repo root: <absolute path>    Branch: <name> (already checked out; do not switch)
Files in scope: <exact paths>

Background:
- <decisions already made, including the user's>
- <conventions from AGENTS.md / CLAUDE.md / memory that apply>

Method:
- Write a test that fails for the right reason first and run it; then the smallest change that passes.
- Run the full suite and compare against a clean baseline before calling any failure pre-existing.
- Run the repo's lint/pre-commit hook and fix what it reports per repo rules.

Constraints:
- Never stage, commit, amend, push, or create/switch/merge branches.
- No live calls and no cloud/state changes unless named here: <explicit authorization or "none">.
- Do not touch: <files, areas>. Do not spawn subagents.

Report back with:
1. What you did   2. Files changed   3. Commands run and their ACTUAL output
4. Deviations from this brief   5. Open questions
Report failures honestly; never claim a check you did not see pass.
```

## Commits and branches

- You commit, workers never do. One commit per chunk, after review; stage by explicit path (never `git add -A`); in a shared tree use `git commit -- <paths>`. Follow the repo's attribution and pre-commit rules, name the commit as below, and confirm the commit landed before updating the tracker.
- Parallel workers on the same repo: give each `isolation: "worktree"`, or keep their files disjoint and run them one after another.
- You own every branch operation. When the user says go, create the work branch in each repo the plan touches (same name everywhere; name it in the plan table). All of the work's commits go there; merge a worker worktree's verified commit back with `git merge --ff-only`. Merging the work branch anywhere else needs the user's go-ahead.

### Branch and commit names

Use these unless the repo already has its own convention (check recent branches and `git log`); the repo's wins.

**Branch: `<type>/<description>`** (Conventional Branch)
- `type` is one of `feature/` (or `feat/`) new feature, `bugfix/` (or `fix/`) fix, `hotfix/` urgent fix, `release/` release prep, `chore/` non-code work such as dependencies or docs. Nothing else (no `docs/`, `refactor/`, `test/`); those go under `chore/` or the closest type. `ai/` or `claude/` instead only when the user or repo wants agent-made branches marked that way.
- `description`: lowercase letters, digits, hyphens between words, and dots (mostly for versions). No uppercase, spaces, underscores or slashes; no doubled, leading or trailing hyphen or dot.
- Short and specific; include the ticket number if there is one, lowercased: `feat/proj-123-csv-export`.
- Examples: `feat/add-login-page`, `fix/header-overflow`, `hotfix/security-patch`, `release/v1.2.0`, `chore/upgrade-node-v20.11`. Wrong: `Feature/Add-Login`, `fix/header_bug`, `feat/new--login`.
- `main`, `master` and `develop` take no prefix, and you never commit on them.

**Commit: `<type>[(scope)][!]: <description>`** (Conventional Commits)
- `type`: `feat` new feature, `fix` bug fix; also `docs`, `test`, `refactor`, `perf`, `style`, `build`, `ci`, `chore`, `revert`. Pick the one that says what the commit is for.
- `scope` (optional): a noun for the part of the code, in parentheses: `fix(parser): …`.
- `description`: straight after `: `, a short imperative summary, no full stop: `fix(api): retry requests that time out`.
- Body (optional): one blank line after the description; why the change was made and what it affects.
- Footers (optional): one blank line after the body, `Token: value`, tokens with `-` for spaces (`Refs: #123`, `Reviewed-by: …`), plus any attribution lines the repo or harness requires.
- Breaking change: `!` before the colon (`feat(api)!: drop v1 endpoints`) and/or a `BREAKING CHANGE: <what breaks and what to do>` footer, uppercase. Any type can be breaking.
- A branch has one type; its commits can mix types (`feat/csv-export` may hold `feat:`, `test:` and `docs:` commits).

## Explaining a change

Every explanation has exactly these parts, in this order:

- **The problem:** 1-3 sentences in the user's world (what a person using the system sees), not the code's.
- **The fix:** what is different now, with one concrete before/after example: real numbers or real text side by side.
- **How it was checked:** tests that failed before and pass now, the full-suite count, and what the tests do *not* prove.
- **Commit:** hash, branch, not pushed.
- **Close:** "Approve, or tell me what to change."

Plain words, short sentences. A code name only when the user must find it, in backticks. One small table at most, only for a before/after comparison. When the user says they don't understand: answer again shorter, with one everyday example, and no technical terms.

## Status questions and scope

- "Summarise", "what's the plan", "what's pending", "in table": the current tables only (done with hashes, in flight, pending, decisions needed), in plain words.
- A problem found outside a chunk: tell the user and propose it as a new chunk; never fold it in. If a chunk cannot pass without it, say so and let the user choose.
- "Start afresh" / "undo": unpushed commits only; say what is removed and how to recover it (the old hashes).

## Red flags

| Thought or situation | Do instead |
|---|---|
| "I'll just quickly edit this myself" | Brief a worker. |
| Agent call without the worker model the user set | Add it. Never fork when a worker model is set. |
| One-line worker prompt | Use the full template. |
| "The worker said it passed" | Read the diff; verify non-trivial work. |
| Worker told to commit, push or switch branch | Never. You commit; push needs the user. |
| Starting the next chunk while the user reads an explanation | Stop after the explanation. |
| Explanation full of code terms | Rewrite in the user's world with a before/after example. |
| Tracker shows an old plan or status | Update it before replying. |
| "The user mentioned Herdr, so the tracker goes in a pane" | Web, unless they asked for the tracker in a pane. |
| Branch or commit name made up on the spot | Follow "Branch and commit names"; the repo's own convention wins. |
| Worker failed twice on the same chunk | Stop and ask the user. |
| "An outside review would help here" (user never asked) | Only when the user asks for it. |
