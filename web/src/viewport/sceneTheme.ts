// Only file besides styles/tokens.css allowed to hold colour literals (WEB-FRONTEND-017). Mirrors the viewport tokens.
export const sceneTheme = {
  grid: "#D9D2C3",
  gridSection: "#C4BBA8",
  selection: "#1F5C3F",
  hover: "#729581", // --hover (selection green at 60%) over the viewport background
  lock: "#5C5347",
  dimension: "#B4531A",
  // diff overlay colours, keyed by their tokens.css custom property
  diff: { "--diff-added": "#1B6B41", "--diff-removed": "#A8231B", "--diff-modified": "#9A6200" } as Record<string, string>,
} as const;
