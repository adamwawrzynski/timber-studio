import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const srcDir = resolve("src");

const allowed = (path: string) =>
  path.endsWith("styles/tokens.css") ||
  path.endsWith("viewport/sceneTheme.ts") ||
  /\.test\.tsx?$/.test(path);

describe("colour literals", () => {
  it("[WEB-FRONTEND-017.S2] no hex literals outside tokens.css and sceneTheme.ts", () => {
    const offenders = readdirSync(srcDir, { recursive: true, encoding: "utf8" })
      .filter((path) => /\.(css|tsx?)$/.test(path) && !allowed(path))
      .filter((path) => /#[0-9a-fA-F]{3,8}\b/.test(readFileSync(resolve(srcDir, path), "utf8")));
    expect(offenders).toEqual([]);
  });
});
