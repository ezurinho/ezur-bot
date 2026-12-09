import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

// The panels and the command palette are user copy. A Spanish word hidden
// in a footer is as visible as one in a heading.
const BANNED = /\b(abrir|mover|experimento|experimentos|operativa|bloqueado|determinista|ventana|tope|frenos|rachas|cuenta)\b/i;

function sources(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      return entry.name === "__tests__" ? [] : sources(full);
    }
    return /\.(ts|tsx)$/.test(entry.name) ? [full] : [];
  });
}

describe("user copy", () => {
  it("has no Spanish words in the shipped source", () => {
    const hits: string[] = [];
    for (const file of sources(path.resolve(__dirname, ".."))) {
      const lines = fs.readFileSync(file, "utf8").split("\n");
      lines.forEach((line, index) => {
        const match = line.match(BANNED);
        if (match) hits.push(`${path.relative(process.cwd(), file)}:${index + 1}: ${match[0]}`);
      });
    }
    expect(hits).toEqual([]);
  });
});
