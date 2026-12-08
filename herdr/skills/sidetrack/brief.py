#!/usr/bin/env python3
"""Build a sidetrack context brief from a Claude Code session transcript.

    brief.py <transcript.jsonl> <out.md> [--main-pane ID] [--focus TEXT]
             [--turns N] [--budget CHARS]

The most recent *completed* turn goes in at full detail (user prompt, assistant
text, each tool call with a trimmed input and result). Earlier turns go in as
user prompt + assistant text only, newest first, until --budget runs out. A last
turn that is just the sidetrack request is dropped.
"""
import argparse
import json
import re
import sys

p = argparse.ArgumentParser()
p.add_argument("transcript")
p.add_argument("out")
p.add_argument("--main-pane", default="?")
p.add_argument("--focus", default="")
p.add_argument("--turns", type=int, default=8, help="earlier turns to summarise")
p.add_argument("--budget", type=int, default=40000, help="chars for earlier turns")
a = p.parse_args()

NOISE = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def clip(s, n):
    s = s.strip()
    return s if len(s) <= n else s[:n] + f"\n…[+{len(s) - n} chars]"


def text_of(content):
    if isinstance(content, str):
        return content
    out = []
    for c in content:
        if c.get("type") == "text":
            out.append(c["text"])
        elif c.get("type") == "tool_result":
            out.append(text_of(c.get("content") or ""))
    return "\n".join(out)


# --- split the transcript into turns: a turn starts at a real user prompt ---
turns, compact = [], None
for line in open(a.transcript, encoding="utf-8"):
    try:
        d = json.loads(line)
    except ValueError:
        continue
    if d.get("isSidechain") or d.get("type") not in ("user", "assistant"):
        continue
    m, content = d["message"], d["message"]["content"]
    if d.get("isCompactSummary"):
        compact, turns = text_of(content), []
        continue
    if d["type"] == "user":
        is_result = isinstance(content, list) and any(c.get("type") == "tool_result" for c in content)
        if is_result:
            if turns:
                for c in content:
                    if c.get("type") == "tool_result":
                        turns[-1]["events"].append(("result", text_of(c.get("content") or "")))
            continue
        if d.get("isMeta"):
            continue
        prompt = NOISE.sub("", text_of(content)).strip()
        if prompt:
            turns.append({"prompt": prompt, "events": []})
    elif turns:
        for c in content if isinstance(content, list) else []:
            if c.get("type") == "text" and c["text"].strip():
                turns[-1]["events"].append(("text", c["text"]))
            elif c.get("type") == "tool_use":
                turns[-1]["events"].append(("tool", f"{c['name']} {json.dumps(c.get('input', {}))}"))

# Drop the turn that asked for the sidetrack (a short request naming it, or the
# /sidetrack command); any other in-progress turn is real context and stays.
if turns and (
    "<command-name>/sidetrack" in turns[-1]["prompt"]
    or (re.search(r"side ?track", turns[-1]["prompt"], re.I) and len(turns[-1]["prompt"]) < 400)
):
    turns.pop()

# --- write ---
out = [
    "# Sidetrack session",
    "",
    f"You are a SIDETRACK of a Claude Code session running in Herdr pane {a.main_pane}.",
    "The user opened you to ask side questions or dig into context WITHOUT adding to",
    "the main thread. Rules:",
    "- Answer the user's questions about the work below. Read files, grep, query docs freely.",
    "- Do NOT edit files, commit, push, deploy or change cloud state unless the user",
    "  explicitly asks you to here. The main thread owns the work in progress.",
    "- Do not message or control the main pane.",
    f"- Need more history? The full transcript is {a.transcript}",
    "  (JSONL; grep it rather than reading it whole).",
    "",
]
if not turns and not compact:
    out += ["(No earlier conversation yet.)", ""]
if a.focus:
    out += ["## What the user wants to look into", "", a.focus, ""]

last = turns[-1] if turns else None
if last:
    out += ["## Most recent turn (full detail)", "", "<user>", last["prompt"], "</user>", ""]
    for kind, body in last["events"]:
        if kind == "text":
            out += ["<assistant>", body.strip(), "</assistant>", ""]
        elif kind == "tool":
            out += [f"- tool call: `{clip(body, 600)}`"]
        else:
            out += ["  result:", "  ```", clip(body, 2500), "  ```"]
    out.append("")

earlier, used = [], 0
for t in reversed(turns[:-1][-a.turns:]):
    said = "\n\n".join(b.strip() for k, b in t["events"] if k == "text")
    block = f"<user>\n{clip(t['prompt'], 2000)}\n</user>\n<assistant>\n{clip(said, 4000) or '(tool work only)'}\n</assistant>\n"
    if used + len(block) > a.budget:
        break
    earlier.insert(0, block)
    used += len(block)
if earlier:
    out += ["## Earlier turns (oldest first, prompts + replies only)", ""] + earlier
if compact:
    out += ["## Summary of the conversation before that", "", clip(compact, 12000), ""]

open(a.out, "w", encoding="utf-8").write("\n".join(out) + "\n")
print(f"brief: {len(turns)} turn(s), {sum(map(len, out))} chars -> {a.out}", file=sys.stderr)
