# Phone mirror (opt-in, claude.ai only)

Needs claude.ai's Artifact tools (`Artifact`, `ArtifactData`); without them, say the phone view is unavailable. `<skill-dir>` is the web-trackstatus folder.

The local page only answers on `localhost`, so a phone can't reach it. When the user asks to see the tracker on their phone, mirror it into a private claude.ai Artifact. **Never set this up unprompted:** every mirror write is an extra tool call and an approval, so it costs time and tokens. Offer it in one line at most, and only when the user mentions their phone or being away from the laptop. Never open a public tunnel instead (ngrok, cloudflared): the page has no login, and its canvas writes files on the user's machine.

**Set up** (once per tracker):
1. `Artifact` `action: "quickstart"`, `intent: "other"`, then publish `<skill-dir>/phone-tracker.html` (change its `<title>` to the work's name first) with `icon: "checklist"` and `capabilities: {"db": {"rules": [{"path": "meta", "read": "view", "write": "admin"}, {"path": "items", "read": "view", "write": "admin"}]}, "assets": {}}`. Only the owner and editors can write; anyone the user later shares it with can only read.
2. Seed it with one `ArtifactData` `batch`:
   - `meta/info`: `{title, context, flow, updated, notes: [strings]}`
   - `items/<id>`, one per row: `{order, item, what, status, ref, detail: [strings], shots: [{id, name, caption}]}`. The page lists rows by `order`. A `detail` line that starts `Current:`, `To be:`, `How:`, `Test:` or `Decision:` shows that word as a label. Text in backticks shows as code.
3. Put the URL in the tracker's header line (`... - <branch> - phone: <url>`), so a later session updates that page instead of making a new one.

**Keep it current:** at every change in "Keep it current" above, write the same change to the mirror in the same response: one `ArtifactData` `update` (or a `batch` for several rows), pinned with `if_version` from the last result. Never republish the page for a data change; open pages refresh by themselves. Republish only when the page's code changes.

**Proof images:** upload a screenshot or video with `Artifact` `action: "publish"`, `url`, `asset: true`, `file_paths: [...]`, then put each returned id in the row's `shots` (`name` keeps the file extension, so a `.mp4`/`.webm` shows as a video). For test-only work, render the test output as an image: `uv run --with pillow python <skill-dir>/render_log.py shots/x.png "<title>" < output.txt` (lines with FAIL/ERROR show red, OK green).

**Limits:** the canvas stays on the local page. It is read-only on the phone; letting the user change statuses there would need write controls added to the page, and the agent reading the rows back before each update.
