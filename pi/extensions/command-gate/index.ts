import {
  isToolCallEventType,
  type ExtensionAPI,
  type ExtensionContext,
} from "@earendil-works/pi-coding-agent";
import { readFile, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const extensionDir =
  import.meta.dirname ?? dirname(fileURLToPath(import.meta.url));

const DEFAULT_CONFIG_FILE = join(extensionDir, "restricted-commands.json");
const STATE_ENTRY_TYPE = "command-gate-state";
const COMMAND_ACTIONS = ["status", "on", "off", "list", "add", "remove"] as const;

export type CommandGateOptions = {
  configPath?: string;
  defaultEnabled?: boolean;
};

interface CommandGateState {
  enabled: boolean;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function normalizePhrase(value: string): string {
  return value.trim().replace(/\s+/g, " ").toLowerCase();
}

export function normalizeCommand(value: string): string {
  return value
    .replace(/\\\r?\n/g, "")
    .trim()
    .replace(/\s+/g, " ")
    .toLowerCase();
}

export function parseRestrictedCommands(text: string): string[] {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch (error) {
    throw new Error("Restricted commands file is not valid JSON.", {
      cause: error,
    });
  }

  if (
    parsed === null ||
    typeof parsed !== "object" ||
    !("restrictedCommands" in parsed) ||
    !Array.isArray(parsed.restrictedCommands) ||
    !parsed.restrictedCommands.every(
      (command) => typeof command === "string" && normalizePhrase(command) !== "",
    )
  ) {
    throw new Error(
      'Restricted commands file must contain a "restrictedCommands" string array.',
    );
  }

  return parsed.restrictedCommands;
}

function serializeRestrictedCommands(commands: string[]): string {
  return `${JSON.stringify({ restrictedCommands: commands }, null, 2)}\n`;
}

async function loadRestrictedCommands(configPath: string): Promise<string[]> {
  let text: string;
  try {
    text = await readFile(configPath, "utf8");
  } catch (error) {
    throw new Error(`Unable to read restricted commands at ${configPath}.`, {
      cause: error,
    });
  }
  return parseRestrictedCommands(text);
}

async function saveRestrictedCommands(
  configPath: string,
  commands: string[],
): Promise<void> {
  await writeFile(configPath, serializeRestrictedCommands(commands), "utf8");
}

export function findMatchingPhrase(
  command: string,
  restrictedCommands: readonly string[],
): string | undefined {
  const normalizedCommand = normalizeCommand(command);
  return restrictedCommands.find((phrase) =>
    normalizedCommand.includes(normalizePhrase(phrase)),
  );
}

export function createCommandGate(
  pi: ExtensionAPI,
  options: CommandGateOptions = {},
): void {
  const configPath = options.configPath ?? DEFAULT_CONFIG_FILE;
  const defaultEnabled = options.defaultEnabled ?? true;
  let enabled = defaultEnabled;

  function persistState(): void {
    pi.appendEntry?.<CommandGateState>(STATE_ENTRY_TYPE, { enabled });
  }

  function restoreFromBranch(ctx: ExtensionContext): void {
    const branchEntries = ctx?.sessionManager?.getBranch?.();
    if (!Array.isArray(branchEntries)) {
      enabled = defaultEnabled;
      return;
    }

    let savedEnabled: boolean | undefined;
    for (const entry of branchEntries) {
      if (entry.type === "custom" && entry.customType === STATE_ENTRY_TYPE) {
        const data = entry.data as CommandGateState | undefined;
        if (typeof data?.enabled === "boolean") {
          savedEnabled = data.enabled;
        }
      }
    }

    enabled = savedEnabled ?? defaultEnabled;
  }

  pi.on("session_start", async (_event, ctx) => {
    restoreFromBranch(ctx);
  });

  pi.on("session_tree", async (_event, ctx) => {
    restoreFromBranch(ctx);
  });

  pi.on("tool_call", async (event, ctx) => {
    if (!enabled) return undefined;
    if (!isToolCallEventType("bash", event)) return undefined;

    let restrictedCommands: string[];
    try {
      restrictedCommands = await loadRestrictedCommands(configPath);
    } catch (error) {
      return {
        block: true,
        reason: [
          `Command gate configuration error: ${errorMessage(error)}`,
          `Ask the user to repair the restricted commands file at ${configPath}.`,
          "Do not retry bash until they confirm that file is valid.",
        ].join(" "),
      };
    }

    const matchedPhrase = findMatchingPhrase(
      event.input.command,
      restrictedCommands,
    );
    if (!matchedPhrase) return undefined;

    if (!ctx.hasUI) {
      return {
        block: true,
        reason: `⚠️ Command containing "${matchedPhrase}" blocked: confirmation requires an interactive UI.`,
      };
    }

    const confirmed = await ctx.ui.confirm(
      "Restricted command detected",
      [
        `Matched phrase: ${matchedPhrase}`,
        "",
        event.input.command,
        "",
        "Allow this command once?",
      ].join("\n"),
    );

    if (!confirmed) {
      return {
        block: true,
        reason: `Command containing "${matchedPhrase}" blocked by user.`,
      };
    }

    return undefined;
  });

  pi.registerCommand("restricted-cmds", {
    description: "Manage or toggle restricted bash commands",
    getArgumentCompletions: (prefix) => {
      const filtered = COMMAND_ACTIONS.filter((action) =>
        action.startsWith(prefix),
      ).map((action) => ({ value: action, label: action }));
      return filtered.length > 0 ? filtered : null;
    },
    handler: async (args, ctx) => {
      const parts = args.trim().split(/\s+/).filter(Boolean);
      const action = parts[0];
      const phrase = parts.slice(1).join(" ").trim();

      try {
        if (action === "status") {
          ctx.ui.notify(
            enabled ? "Command gate is enabled." : "Command gate is disabled.",
            "info",
          );
          return;
        }

        if (action === "on") {
          enabled = true;
          persistState();
          ctx.ui.notify("Command gate enabled.", "info");
          return;
        }

        if (action === "off") {
          enabled = false;
          persistState();
          ctx.ui.notify(
            "Command gate disabled for this session. Run /restricted-cmds on to re-enable.",
            "info",
          );
          return;
        }

        if (!action || action === "list") {
          const commands = await loadRestrictedCommands(configPath);
          const statusSuffix = enabled
            ? ""
            : "\n(Command gate is currently disabled — run /restricted-cmds on to enforce.)";

          if (commands.length === 0) {
            ctx.ui.notify(
              `No restricted commands configured.${statusSuffix}`,
              "info",
            );
            return;
          }

          ctx.ui.notify(
            `Restricted commands:\n- ${commands.join("\n- ")}${statusSuffix}`,
            "info",
          );
          return;
        }

        if (action === "add") {
          if (!phrase) {
            ctx.ui.notify(
              "Usage: /restricted-cmds add <literal phrase>",
              "error",
            );
            return;
          }

          const commands = await loadRestrictedCommands(configPath);
          if (
            commands.some(
              (command) => normalizePhrase(command) === normalizePhrase(phrase),
            )
          ) {
            ctx.ui.notify(`"${phrase}" is already restricted.`, "info");
            return;
          }

          commands.push(phrase);
          await saveRestrictedCommands(configPath, commands);
          ctx.ui.notify(`Added "${phrase}" to restricted commands.`, "info");
          return;
        }

        if (action === "remove") {
          if (!phrase) {
            ctx.ui.notify(
              "Usage: /restricted-cmds remove <literal phrase>",
              "error",
            );
            return;
          }

          const commands = await loadRestrictedCommands(configPath);
          const index = commands.findIndex(
            (command) => normalizePhrase(command) === normalizePhrase(phrase),
          );
          if (index === -1) {
            ctx.ui.notify(`"${phrase}" is not restricted.`, "error");
            return;
          }

          commands.splice(index, 1);
          await saveRestrictedCommands(configPath, commands);
          ctx.ui.notify(
            `Removed "${phrase}" from restricted commands.`,
            "info",
          );
          return;
        }

        ctx.ui.notify(
          "Usage: /restricted-cmds [status | on | off | list | add <literal phrase> | remove <literal phrase>]",
          "error",
        );
      } catch (error) {
        ctx.ui.notify(errorMessage(error), "error");
      }
    },
  });
}

export default function commandGate(pi: ExtensionAPI): void {
  createCommandGate(pi);
}
