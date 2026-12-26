// Runs the skills' shell and Python helpers for real. CI runs this on Linux and macOS,
// so a Linux-only command (realpath -m, stat -c, date -d, setsid) fails here first.
import { execFile } from "node:child_process";
import { mkdtemp, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import { afterEach, describe, expect, it } from "vitest";

const run = promisify(execFile);
const repoRoot = new URL("..", import.meta.url).pathname;
const tempDirs: string[] = [];

async function sandbox(): Promise<string> {
  const dir = await mkdtemp(join(tmpdir(), "skill-scripts-"));
  tempDirs.push(dir);
  return dir;
}
async function filesEndingWith(ext: string): Promise<string[]> {
  const found: string[] = [];
  for (const top of ["skills", "claude", "herdr"]) {
    for (const entry of await readdir(join(repoRoot, top), { recursive: true })) {
      if (entry.endsWith(ext)) found.push(join(repoRoot, top, entry));
    }
  }
  return found;
}

afterEach(async () => {
  await Promise.all(tempDirs.splice(0).map((d) => rm(d, { recursive: true, force: true })));
});

describe("skill scripts", () => {
  it("every shell script parses with bash, and none calls a Linux-only form without a fallback", async () => {
    const scripts = await filesEndingWith(".sh");
    expect(scripts.length).toBeGreaterThan(0);
    for (const script of scripts) {
      await run("bash", ["-n", script]);
      const text = await readFile(script, "utf8");
      expect(text, script).not.toMatch(/realpath -m|stat -c|^\s*setsid /m);
    }
  });

  it("every Python helper parses", async () => {
    for (const file of await filesEndingWith(".py")) {
      await run("python3", ["-c", "import ast,sys; ast.parse(open(sys.argv[1]).read())", file]);
    }
  });

  it("web tracker starts, serves the page, takes a canvas edit, is reused, and stops", async () => {
    const dir = await sandbox();
    const tracker = join(dir, "demo-tracker.md");
    await writeFile(tracker, "Demo\n\n| Item | Status |\n|---|---|\n| A | done |\n", "utf8");
    const script = join(repoRoot, "skills", "web-trackstatus", "webtrack.sh");
    const env = { ...process.env, NO_BROWSER: "1", PORT: "0" };

    const url = (await run("bash", [script, "open", tracker, "Demo"], { env })).stdout.trim();
    try {
      expect(url).toMatch(/^http:\/\/localhost:\d+\/$/);
      expect(await (await fetch(url)).text()).toContain("<title>demo-tracker</title>");

      const posted = await fetch(`${url}api/canvas`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ op: "upsert_node", node: { id: "a", title: "A" } }),
      });
      expect(posted.status).toBe(204);
      const canvas = JSON.parse(await readFile(join(dir, "demo-tracker.canvas.json"), "utf8"));
      expect(canvas.nodes).toEqual([{ id: "a", title: "A" }]);

      expect((await run("bash", [script, "open", tracker], { env })).stdout.trim()).toBe(url);
    } finally {
      await run("bash", [script, "close", tracker], { env });
    }
    await new Promise((r) => setTimeout(r, 300));
    await expect(fetch(url)).rejects.toThrow();
  });

  it("tracker set, skip and add keep the table grouped by status and the canvas board in step", async () => {
    const dir = await sandbox();
    const tracker = join(dir, "plan-tracker.md");
    const canvasPath = join(dir, "plan-tracker.canvas.json");
    await writeFile(tracker, "Plan\n\n| Item | What | Status | Ref |\n|---|---|---|---|\n"
      + "| A | one | todo | - |\n| B | two | todo | - |\n| C | three | todo | - |\n\nNotes\n", "utf8");
    const diagram = { id: "api", title: "presign()", x: 5, y: 7 };
    await writeFile(canvasPath, JSON.stringify({ nodes: [diagram], edges: [] }), "utf8");
    const script = join(repoRoot, "skills", "web-trackstatus", "webtrack.sh");
    const items = async () => (await readFile(tracker, "utf8")).match(/^\| [A-Z] \|.*$/gm)!.map((r) => r.slice(2, 3) + ":" + r.split("|")[3].trim());
    const nodes = async () => JSON.parse(await readFile(canvasPath, "utf8")).nodes as Array<Record<string, unknown>>;

    await run("bash", [script, "sync", tracker]);
    const synced = await nodes();
    expect(synced[0]).toEqual(diagram);                                  // diagrams are left alone
    expect(synced.filter((n) => String(n.id).startsWith("col-")).map((n) => n.title))
      .toEqual(["To do", "In progress", "Awaiting review", "Done", "Dropped"]);
    expect(synced.find((n) => n.id === "A")).toMatchObject({ title: "A. one", column: "col-todo", status: "todo" });

    await writeFile(canvasPath, JSON.stringify({ nodes: (await nodes()).map((n) => (n.id === "A" ? { ...n, x: 1, y: 2 } : n)), edges: [] }));
    const done = await run("bash", [script, "set", tracker, "A", "done", "abc123"]);
    expect(done.stdout.trim()).toBe("A -> Done");
    const a = (await nodes()).find((n) => n.id === "A")!;
    expect(a).toMatchObject({ column: "col-done", status: "done", kind: "Done" });
    expect(a.x).toBeUndefined();                                         // the page stacks it under Done

    await run("bash", [script, "skip", tracker, "B"]);
    await run("bash", [script, "add", tracker, "D", "four", "in progress"]);
    expect(await items()).toEqual(["C:todo", "D:in progress", "A:done", "B:skipped"]);
    expect((await nodes()).find((n) => n.id === "B")).toMatchObject({ column: "col-dropped", kind: "Dropped" });
    expect((await run("bash", [script, "check", tracker])).stdout).toContain("tracker: ok");
  });

  it("tracker --note, note and box write a row's words to its canvas box without a canvas read", async () => {
    const dir = await sandbox();
    const tracker = join(dir, "t-tracker.md");
    const canvasPath = join(dir, "t-tracker.canvas.json");
    await writeFile(tracker, "T\n\n| Item | What | Status | Ref |\n|---|---|---|---|\n| A | one | todo | - |\n\nNotes\n", "utf8");
    const script = join(repoRoot, "skills", "web-trackstatus", "webtrack.sh");
    const boxA = async () => JSON.parse(await readFile(canvasPath, "utf8")).nodes.find((n: { id: string }) => n.id === "A");

    await run("bash", [script, "set", tracker, "A", "AWAITING REVIEW", "abc", "--note", "suite 9/9"]);
    await run("bash", [script, "note", tracker, "A: ![after](shots/a.png)"]);
    expect(await readFile(tracker, "utf8")).toContain("- A: suite 9/9\n- A: ![after](shots/a.png)\n");
    expect((await boxA()).details).toBe("suite 9/9\n\n![after](shots/a.png)");

    const edited = await run("bash", [script, "box", tracker, "A", "title=A. renamed", "details+=more", "summary="]);
    expect(edited.stdout.trim()).toBe("box A: title, details+, summary");
    expect(await boxA()).toMatchObject({ title: "A. renamed", details: "suite 9/9\n\n![after](shots/a.png)\n\nmore" });
    await expect(run("bash", [script, "box", tracker, "A", "x=5"])).rejects.toThrow();
  });

  it("tracker log prints the user's canvas changes once, collapsing a drag", async () => {
    const dir = await sandbox();
    const tracker = join(dir, "l-tracker.md");
    await writeFile(tracker, "L\n\n| Item | What | Status | Ref |\n|---|---|---|---|\n", "utf8");
    const lines = [
      { t: "10:00:01", by: "user", op: "move", id: "A", x: 1, y: 1 },
      { t: "10:00:02", by: "user", op: "move", id: "A", x: 9, y: 9 },
      { t: "10:00:03", by: "user", op: "upsert_node", node: { id: "B", title: "New" } },
      { t: "10:00:04", by: "user", op: "add_edge", from: "A", to: "B", label: "calls" },
    ];
    await writeFile(join(dir, "l-tracker.canvas.json.log.jsonl"), lines.map((l) => JSON.stringify(l)).join("\n") + "\n");
    const script = join(repoRoot, "skills", "web-trackstatus", "webtrack.sh");

    expect((await run("bash", [script, "log", tracker])).stdout.trim().split("\n")).toEqual([
      "10:00:02 moved A", "10:00:03 edited box B: title='New'", "10:00:04 added arrow A -> B 'calls'"]);
    expect((await run("bash", [script, "log", tracker])).stdout).toContain("no changes by the user");
  });

  it("tracker page loads its CDN libraries at package.json's major and sanitizes every markdown render", async () => {
    // package.json lists the page's libraries so Renovate watches them; this keeps
    // the page's <script> tags on the same major when Renovate moves one.
    const page = await readFile(join(repoRoot, "skills", "web-trackstatus", "trackweb.html"), "utf8");
    const dev = JSON.parse(await readFile(join(repoRoot, "package.json"), "utf8")).devDependencies;
    for (const lib of ["marked", "dompurify"]) {
      const major = String(dev[lib]).match(/\d+/)![0];
      expect(page, `trackweb.html: load ${lib}@${major} from the CDN, to match package.json`)
        .toMatch(new RegExp(`cdn\\.jsdelivr\\.net/npm/${lib}@${major}/`));
    }
    expect(page.match(/marked\.parse\(/g)).toHaveLength(1);
    expect(page).toMatch(/DOMPurify\.sanitize\(marked\.parse\(/);
  });

  it("status line renders context, cache time and usage", async () => {
    const now = Math.floor(Date.now() / 1000);
    const input = JSON.stringify({
      workspace: { current_dir: "/tmp" },
      model: { display_name: "Opus" },
      context_window: { used_percentage: 42, total_input_tokens: 84000, context_window_size: 200000 },
      prompt_cache: { caching_observed: true, warm: true, expires_at: now + 600, ttl: "1h" },
      rate_limits: { five_hour: { used_percentage: 75, resets_at: now + 3700 } },
    });
    const child = execFile("bash", [join(repoRoot, "claude", "statusline-command.sh")]);
    child.stdin!.end(input);
    let out = "";
    let err = "";
    child.stdout!.on("data", (d) => (out += d));
    child.stderr!.on("data", (d) => (err += d));
    await new Promise((r) => child.on("close", r));
    const plain = out.replace(/\x1b\[[0-9;]*m/g, "");
    expect(err).toBe("");
    expect(plain).toContain("[🤖 Opus]");
    expect(plain).toContain("84k/200k");
    expect(plain).toMatch(/cache till \d\d:\d\d/);
    expect(plain).toMatch(/5h .* 75%/);
  });

  it("status line wraps to the pane width instead of running past it", async () => {
    const now = Math.floor(Date.now() / 1000);
    const input = JSON.stringify({
      workspace: { current_dir: "/tmp" },
      model: { display_name: "Opus 5.5" },
      context_window: { used_percentage: 16, total_input_tokens: 64000, context_window_size: 1000000 },
      prompt_cache: { caching_observed: true, warm: true, expires_at: now + 600, ttl: "1h" },
      rate_limits: {
        five_hour: { used_percentage: 42, resets_at: now + 7000 },
        seven_day: { used_percentage: 75, resets_at: now + 90000 },
      },
    });
    // Columns a line takes on screen: colour codes take none, these emoji take two.
    const columns = (line: string) =>
      [...line.replace(/\x1b\[[0-9;]*m/g, "")].reduce((n, c) => n + (/[🧠🤖⚡❄]/u.test(c) ? 2 : 1), 0);

    const render = (cols: string) =>
      new Promise<string[]>((done) => {
        const child = execFile("bash", [join(repoRoot, "claude", "statusline-command.sh")], {
          env: { ...process.env, COLUMNS: cols },
        });
        let out = "";
        child.stdout!.on("data", (d) => (out += d));
        child.on("close", () => done(out.trimEnd().split("\n")));
        child.stdin!.end(input);
      });

    const narrow = await render("60");
    expect(narrow.length).toBeGreaterThan(2);
    for (const line of narrow) expect(columns(line), line).toBeLessThanOrEqual(56);
    expect(narrow.join(" ")).toMatch(/7d .* 75%/);

    // A pane narrower than one piece (e.g. a long hostname): the piece is cut to fit.
    const tiny = await render("20");
    for (const line of tiny) expect(columns(line), line).toBeLessThanOrEqual(16);
    expect(tiny.join(" ")).toContain("…");

    // Wide pane: where you are, then every stat on one line.
    expect(await render("200")).toHaveLength(2);
  });

  it("status line copes with Windows paths and jq's CRLF line ends (Git Bash)", async () => {
    // Stand-ins on PATH for what Git Bash has: a jq that ends lines with \r\n, and cygpath -m.
    const bin = await mkdtemp(join(tmpdir(), "statusline-win-"));
    const realJq = (await promisify(execFile)("bash", ["-c", "command -v jq"])).stdout.trim();
    await writeFile(join(bin, "jq"), `#!/bin/bash\n"${realJq}" "$@" | sed $'s/$/\\r/'\n`, { mode: 0o755 });
    await writeFile(
      join(bin, "cygpath"),
      '#!/bin/bash\np=${2//\\\\//}; case $p in /c/*) p="C:${p#/c}";; esac; echo "$p"\n',
      { mode: 0o755 },
    );
    const input = JSON.stringify({
      workspace: { current_dir: "C:\\Users\\me\\proj" },
      model: { display_name: "Opus" },
      context_window: { used_percentage: 42, total_input_tokens: 84000, context_window_size: 200000 },
    });
    const { USER: _user, ...env } = process.env;
    const child = execFile("bash", [join(repoRoot, "claude", "statusline-command.sh")], {
      env: { ...env, USERNAME: "me", HOME: "/c/Users/me", PATH: `${bin}:${process.env.PATH}`, COLUMNS: "200" },
    });
    child.stdin!.end(input);
    let out = "";
    let err = "";
    child.stdout!.on("data", (d) => (out += d));
    child.stderr!.on("data", (d) => (err += d));
    await new Promise((r) => child.on("close", r));
    const plain = out.replace(/\x1b\[[0-9;]*m/g, "");
    expect(err).toBe("");
    expect(plain).not.toContain("\r");
    expect(plain).toMatch(/^me@[^:]+:~\/proj$/m);
    expect(plain).toContain("84k/200k");
  });

  it("Herdr-only scripts stop with a clear message outside Herdr", async () => {
    const env = { ...process.env, HERDR_ENV: "" };
    for (const [script, args] of [
      ["herdr/skills/herdr-trackstatus/trackstatus.sh", ["open", "/tmp/x.md"]],
      ["herdr/skills/sidetrack/sidetrack.sh", ["open"]],
    ] as const) {
      await expect(run("bash", [join(repoRoot, script), ...args], { env })).rejects.toMatchObject({
        stderr: expect.stringContaining("not running inside a Herdr pane"),
      });
    }
  });
});
