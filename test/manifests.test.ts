// Every group file in manifests/ is what `just install <group>` reads, so check its shape,
// and that the scripts it runs from this repo exist and are executable.
import { access, constants, readdir, readFile } from "node:fs/promises";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const repoRoot = new URL("..", import.meta.url).pathname;
const dir = join(repoRoot, "manifests");

describe("manifests", async () => {
  const files = (await readdir(dir)).filter((f) => f.endsWith(".json"));

  it("has a file for each install group", () => {
    expect(files.sort()).toEqual(["claude.json", "global-skills.json", "herdr.json", "pi.json", "rex.json"]);
  });

  it.each(files)("%s lists items with a name, source, role and install command", async (file) => {
    const items = JSON.parse(await readFile(join(dir, file), "utf8"));
    expect(Array.isArray(items) && items.length > 0).toBe(true);
    const names = new Set<string>();
    for (const item of items) {
      expect(Object.keys(item).sort(), JSON.stringify(item)).toEqual(["install", "name", "role", "source"]);
      for (const value of Object.values(item)) expect(typeof value === "string" && value.trim() !== "").toBe(true);
      expect(item.role, item.name).not.toContain("\t");
      expect(names.has(item.name), `duplicate ${item.name}`).toBe(false);
      names.add(item.name);
    }
  });

  it("scripts run from this repo exist and are executable", async () => {
    for (const file of files) {
      for (const { install } of JSON.parse(await readFile(join(dir, file), "utf8"))) {
        const script = /^bash (\S+\.sh)$/.exec(install)?.[1];
        if (script) await access(join(repoRoot, script), constants.X_OK);
      }
    }
  });
});
