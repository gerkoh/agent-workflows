// Runs the skills' shell and Python helpers for real. CI runs this on Linux and macOS,
// so a Linux-only command (realpath -m, stat -c, date -d, setsid) fails here first.
import { execFile } from "node:child_process";
import { readdir, readFile } from "node:fs/promises";
import { join } from "node:path";
import { promisify } from "node:util";
import { describe, expect, it } from "vitest";

const run = promisify(execFile);
const repoRoot = new URL("..", import.meta.url).pathname;
async function filesEndingWith(ext: string): Promise<string[]> {
  const found: string[] = [];
  for (const top of ["claude", "herdr"]) {
    for (const entry of await readdir(join(repoRoot, top), { recursive: true })) {
      if (entry.endsWith(ext)) found.push(join(repoRoot, top, entry));
    }
  }
  return found;
}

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
