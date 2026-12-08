import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createCommandGate } from "../pi/extensions/command-gate/index.ts";

type Handler = (event: unknown, context: unknown) => Promise<unknown>;
type RegisteredCommand = {
  description: string;
  getArgumentCompletions?: (
    prefix: string,
  ) => Array<{ value: string; label: string }> | null;
  handler: (args: string, context: unknown) => Promise<void>;
};

interface BranchEntry {
  type: string;
  customType?: string;
  data?: unknown;
}

const temporaryDirectories: string[] = [];

async function setup(
  restrictedCommands?: string[],
  options: { defaultEnabled?: boolean } = {},
) {
  const directory = await mkdtemp(join(tmpdir(), "command-gate-"));
  temporaryDirectories.push(directory);
  const configPath = join(directory, "restricted-commands.json");
  if (restrictedCommands) {
    await writeFile(
      configPath,
      `${JSON.stringify({ restrictedCommands }, null, 2)}\n`,
      "utf8",
    );
  }

  const handlers = new Map<string, Handler>();
  const commands = new Map<string, RegisteredCommand>();
  const persistedEntries: BranchEntry[] = [];

  const pi = {
    on: vi.fn((event: string, handler: Handler) =>
      handlers.set(event, handler),
    ),
    registerCommand: vi.fn((name: string, command: RegisteredCommand) =>
      commands.set(name, command),
    ),
    appendEntry: vi.fn((customType: string, data: unknown) => {
      persistedEntries.push({ type: "custom", customType, data });
    }),
  };

  createCommandGate(pi as unknown as ExtensionAPI, {
    configPath,
    defaultEnabled: options.defaultEnabled,
  });

  return {
    configPath,
    directory,
    persistedEntries,
    sessionStart: handlers.get("session_start")!,
    sessionTree: handlers.get("session_tree")!,
    toolCall: handlers.get("tool_call")!,
    restrictedCmds: commands.get("restricted-cmds")!,
  };
}

function context(
  options: {
    hasUI?: boolean;
    confirmed?: boolean;
    branchEntries?: BranchEntry[];
  } = {},
) {
  return {
    hasUI: options.hasUI ?? true,
    sessionManager: options.branchEntries
      ? {
          getBranch: () => options.branchEntries!,
        }
      : undefined,
    ui: {
      confirm: vi.fn().mockResolvedValue(options.confirmed ?? false),
      notify: vi.fn(),
    },
  };
}

afterEach(async () => {
  await Promise.all(
    temporaryDirectories
      .splice(0)
      .map((directory) => rm(directory, { recursive: true, force: true })),
  );
});

describe("command matching", () => {
  it("passes through non-bash and unmatched bash calls", async () => {
    const { toolCall } = await setup(["sudo"]);
    const ctx = context();

    await expect(
      toolCall({ toolName: "read", input: { path: "README.md" } }, ctx),
    ).resolves.toBeUndefined();
    await expect(
      toolCall({ toolName: "bash", input: { command: "npm test" } }, ctx),
    ).resolves.toBeUndefined();
    expect(ctx.ui.confirm).not.toHaveBeenCalled();
  });

  it("matches literal phrases case-insensitively with normalized whitespace", async () => {
    const { toolCall } = await setup(["git reset --hard"]);
    const ctx = context();

    await expect(
      toolCall(
        { toolName: "bash", input: { command: "GIT   RESET\t\n--HARD HEAD~1" } },
        ctx,
      ),
    ).resolves.toEqual({
      block: true,
      reason: 'Command containing "git reset --hard" blocked by user.',
    });
  });

  it("catches POSIX backslash-newline continuations splitting tokens or flags", async () => {
    const { toolCall } = await setup(["git reset --hard", "sudo"]);
    const ctx = context();

    await expect(
      toolCall(
        {
          toolName: "bash",
          input: { command: "git \\\n  reset \\\r\n  --hard HEAD~1" },
        },
        ctx,
      ),
    ).resolves.toMatchObject({ block: true });

    await expect(
      toolCall(
        { toolName: "bash", input: { command: "su\\\ndo rm file.txt" } },
        ctx,
      ),
    ).resolves.toMatchObject({ block: true });
  });

  it("blocks matched commands without prompting in headless mode", async () => {
    const { toolCall } = await setup(["sudo"]);
    const ctx = context({ hasUI: false });

    await expect(
      toolCall(
        { toolName: "bash", input: { command: "sudo npm install" } },
        ctx,
      ),
    ).resolves.toEqual({
      block: true,
      reason:
        '⚠️ Command containing "sudo" blocked: confirmation requires an interactive UI.',
    });
    expect(ctx.ui.confirm).not.toHaveBeenCalled();
  });

  it("allows a matched command only after explicit confirmation", async () => {
    const { toolCall } = await setup(["rm -r"]);
    const event = { toolName: "bash", input: { command: "rm -rf build" } };
    const allowed = context({ confirmed: true });

    await expect(toolCall(event, allowed)).resolves.toBeUndefined();
    expect(allowed.ui.confirm).toHaveBeenCalledWith(
      "Restricted command detected",
      expect.stringContaining("Matched phrase: rm -r"),
    );
  });

  it.each([
    ["missing", undefined],
    ["malformed", "{"],
    ["wrong shape", JSON.stringify({ restrictedCommands: [42] })],
    ["blank phrase", JSON.stringify({ restrictedCommands: ["   "] })],
  ])("fails closed for a %s configuration", async (_case, contents) => {
    const setupResult = await setup();
    if (contents !== undefined) {
      await writeFile(setupResult.configPath, contents, "utf8");
    }

    const result = await setupResult.toolCall(
      { toolName: "bash", input: { command: "echo safe" } },
      context(),
    );

    expect(result).toMatchObject({ block: true });
    expect((result as { reason: string }).reason).toContain(
      "Command gate configuration error:",
    );
    expect((result as { reason: string }).reason).toContain(
      `Ask the user to repair the restricted commands file at ${setupResult.configPath}.`,
    );
    expect((result as { reason: string }).reason).toContain(
      "Do not retry bash until they confirm that file is valid.",
    );
  });
});

describe("/restricted-cmds management & live toggling", () => {
  it("supports add, list, and remove phrase management", async () => {
    const { configPath, restrictedCmds, toolCall } = await setup([]);
    const ctx = context();

    await restrictedCmds.handler("add sudo", ctx);
    await expect(
      toolCall(
        { toolName: "bash", input: { command: "sudo npm install" } },
        ctx,
      ),
    ).resolves.toMatchObject({ block: true });
    await restrictedCmds.handler("list", ctx);
    await restrictedCmds.handler("remove sudo", ctx);
    await restrictedCmds.handler("", ctx);

    expect(ctx.ui.notify.mock.calls).toEqual([
      ['Added "sudo" to restricted commands.', "info"],
      ["Restricted commands:\n- sudo", "info"],
      ['Removed "sudo" from restricted commands.', "info"],
      ["No restricted commands configured.", "info"],
    ]);
    expect(JSON.parse(await readFile(configPath, "utf8"))).toEqual({
      restrictedCommands: [],
    });
  });

  it("toggles enforcement off and back on mid-session and persists branch state", async () => {
    const {
      persistedEntries,
      restrictedCmds,
      sessionStart,
      sessionTree,
      toolCall,
    } = await setup(["rm -rf"]);
    const ctx = context();

    await restrictedCmds.handler("status", ctx);
    await restrictedCmds.handler("off", ctx);
    await restrictedCmds.handler("status", ctx);
    await restrictedCmds.handler("list", ctx);

    // While disabled, destructive commands pass without confirmation
    await expect(
      toolCall({ toolName: "bash", input: { command: "rm -rf build" } }, ctx),
    ).resolves.toBeUndefined();
    expect(ctx.ui.confirm).not.toHaveBeenCalled();

    // Re-enabling restores enforcement immediately
    await restrictedCmds.handler("on", ctx);
    await expect(
      toolCall({ toolName: "bash", input: { command: "rm -rf build" } }, ctx),
    ).resolves.toMatchObject({ block: true });

    expect(persistedEntries).toEqual([
      {
        type: "custom",
        customType: "command-gate-state",
        data: { enabled: false },
      },
      {
        type: "custom",
        customType: "command-gate-state",
        data: { enabled: true },
      },
    ]);

    // Navigating to a session branch where gate was turned off restores disabled state
    await sessionTree(
      {},
      context({
        branchEntries: [
          {
            type: "custom",
            customType: "command-gate-state",
            data: { enabled: false },
          },
        ],
      }),
    );
    await expect(
      toolCall({ toolName: "bash", input: { command: "rm -rf build" } }, ctx),
    ).resolves.toBeUndefined();

    // Starting a fresh branch with no entries falls back to defaultEnabled (true)
    await sessionStart({}, context({ branchEntries: [] }));
    await expect(
      toolCall({ toolName: "bash", input: { command: "rm -rf build" } }, ctx),
    ).resolves.toMatchObject({ block: true });
  });

  it("deduplicates phrases by normalized value", async () => {
    const { restrictedCmds } = await setup(["git reset --hard"]);
    const ctx = context();

    await restrictedCmds.handler("add GIT   RESET --HARD", ctx);

    expect(ctx.ui.notify).toHaveBeenCalledWith(
      '"GIT RESET --HARD" is already restricted.',
      "info",
    );
  });

  it("reports missing phrases and invalid actions with /restricted-cmds usage", async () => {
    const { configPath, restrictedCmds } = await setup(["sudo"]);
    const ctx = context();

    await restrictedCmds.handler("add", ctx);
    await restrictedCmds.handler("remove", ctx);
    await restrictedCmds.handler("remove rm -r", ctx);
    await restrictedCmds.handler("unknown-subcommand", ctx);

    expect(ctx.ui.notify.mock.calls).toEqual([
      ["Usage: /restricted-cmds add <literal phrase>", "error"],
      ["Usage: /restricted-cmds remove <literal phrase>", "error"],
      ['"rm -r" is not restricted.', "error"],
      [
        "Usage: /restricted-cmds [status | on | off | list | add <literal phrase> | remove <literal phrase>]",
        "error",
      ],
    ]);
    expect(JSON.parse(await readFile(configPath, "utf8"))).toEqual({
      restrictedCommands: ["sudo"],
    });
  });

  it("provides autocomplete suggestions for subcommands", async () => {
    const { restrictedCmds } = await setup([]);
    expect(restrictedCmds.getArgumentCompletions?.("o")).toEqual([
      { value: "on", label: "on" },
      { value: "off", label: "off" },
    ]);
    expect(restrictedCmds.getArgumentCompletions?.("zzz")).toBeNull();
  });
});
