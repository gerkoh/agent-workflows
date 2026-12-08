---
name: second-opinion
description: 'Use when the user asks for an outside reviewer, a second opinion, or "have Copilot/Codex/another agent review this commit" — a different coding agent in a sibling Herdr pane reviews each commit read-only and writes its findings to a file. Used by handhold and orchestrator when the user asks for it. Never start it unprompted. Requires HERDR_ENV=1.'
compatibility: Requires Herdr (herdr agent start/prompt/wait) and a second coding-agent CLI that Herdr can start (e.g. GitHub Copilot CLI, Codex, Claude Code).
---

# Second opinion

A different agent reviews your commits from a pane beside yours. It reads and reports; it never edits. You act on what it finds.

Use it only when the user explicitly asks. Once asked, review every later commit in the session with it too, until the user says stop.

## Which reviewer

Take the reviewer from the user's instructions or memory if they name one: the agent kind, model, and any flags. Otherwise ask once, with a recommendation, and offer to save the answer to memory. Example setting:

```
second-opinion reviewer: kind=copilot, args="--model <model> --autopilot --allow-all", prompt prefix "/autopilot "
```

A reviewer different from yourself (another vendor's model) catches more than a copy of you.

## Open it once

In a Herdr pane beside yours, to the right by default (left only if the user asks). Reuse the pane for every later review.

```bash
id=$(herdr pane split --current --direction right --cwd "$PWD" --no-focus \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['result']['pane']['pane_id'])")
# left instead: herdr pane swap --source-pane "$id" --target-pane "$HERDR_PANE_ID"
herdr pane rename "$id" "reviewer: <kind>"
herdr agent start reviewer --kind <kind> --pane "$id" -- <args>
```

If a prompt returns `agent_not_found` (the user quit the reviewer), start it again in the same pane with the same arguments.

## Brief it

Write the brief to a numbered file in the scratchpad (`review-request-<n>.md`), never inline:

- **Read-only:** no edits, staging, commits, pushes or network calls (offline tests and lint are fine). If its flags let it run anything, say this every time.
- The commit to review and its parent. Review it whole and from scratch, assuming a first pass misses things.
- The intent, and what is deliberate: intended behaviour changes and decisions the user already made ("do not re-report these").
- What to check for this change, e.g. every caller of a changed function, whether each docstring or comment claim is true, tests that would also pass on the parent.
- **Output:** a findings table in `review-findings-<n>.md` (`file:line | problem | why, with evidence | suggested fix`, most serious first), then one line on hunks checked and whether it ran the suite. Then reply with only the path.

Send it, with the reviewer's prompt prefix if it has one:

```bash
herdr agent prompt reviewer "<prefix>Read <request file> and carry it out exactly. Read-only: no edits, no commits."
```

If it is still busy with an outdated review, `herdr agent send-keys reviewer esc` first, and say in the prompt that the earlier commit was amended.

## Wait on the file, not the state

Some agents report `idle` while still working. Run a background loop until the findings file exists, then `herdr agent wait reviewer`. Read only the findings file, not the pane.

## Act on the findings

- Fix what is clearly wrong: amend the unpushed commit, rerun the suite and hooks.
- Put judgement calls to the user with your recommendation.
- Record the review and its outcome in the tracker's Notes.
- When the user asks for a recheck, send a new numbered brief.

## Red flags

| Thought or situation | Do instead |
|---|---|
| "A second opinion would help here" (user never asked) | Only when the user asks. |
| Reviewer shows `idle` | Wait for the findings file. |
| Brief pasted inline into the prompt | Numbered file in the scratchpad. |
| Reviewer edited a file | Revert its edit, re-brief with the read-only rule first. |
