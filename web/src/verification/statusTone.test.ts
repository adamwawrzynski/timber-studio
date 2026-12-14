import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

// vitest runs with `css: false`, so `?raw` CSS imports come back empty: read the files directly.
const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");
const chatCss = read("../components/Chat/Chat.css");
const tokensCss = read("../styles/tokens.css");

describe("verdict tone classes", () => {
  it("[WEB-FRONTEND-031.S3] tone classes are backed by the design tokens", () => {
    for (const tone of ["inconclusive", "stale"]) {
      const rule = new RegExp(`\\.status--${tone}\\s*\\{([^}]*)\\}`).exec(chatCss)?.[1] ?? "";
      for (const part of ["text", "tint"]) {
        expect(rule).toContain(`var(--status-${tone}-${part})`);
        expect(tokensCss).toMatch(new RegExp(`--status-${tone}-${part}:`));
      }
    }
  });
});
