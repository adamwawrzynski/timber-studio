import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const tokensCss = readFileSync(resolve("src/styles/tokens.css"), "utf8");

const tokens = Object.fromEntries(
  [...tokensCss.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2]!.trim()]),
);

describe("design tokens", () => {
  it("[WEB-FRONTEND-017.S1] tokens match the design system", () => {
    expect(tokens).toMatchObject({
      "--canvas": "#F6F2EA",
      "--surface": "#FFFFFF",
      "--surface-sunken": "#ECE7DC",
      "--ink": "#1F1B16",
      "--ink-muted": "#5C5347",
      "--placeholder": "#7A7064",
      "--line": "#E4DDD0",
      "--line-control": "#8A8072",
      "--primary": "#1F5C3F",
      "--primary-hover": "#17492F",
      "--primary-tint": "#E3F3EA",
      "--oak": "#B98A4E",
      "--status-pass-text": "#1B6B41",
      "--status-pass-tint": "#E3F3EA",
      "--status-fail-text": "#A8231B",
      "--status-fail-tint": "#FBE5E3",
      "--status-warning-text": "#7A4E00",
      "--status-warning-tint": "#FFF1D6",
      "--status-not-evaluated-text": "#5C5347",
      "--status-not-evaluated-tint": "#ECE7DC",
      "--status-inconclusive-text": "#53479A",
      "--status-inconclusive-tint": "#ECE9F7",
      "--status-stale-text": "#35617F",
      "--status-stale-tint": "#E4EEF5",
      "--diff-added": "#1B6B41",
      "--diff-removed": "#A8231B",
      "--diff-modified": "#9A6200",
      "--topbar-height": "56px",
      "--chat-width": "440px",
    });
  });
});
