// Only file besides styles/tokens.css allowed to hold colour literals (WEB-FRONTEND-017). Mirrors the viewport tokens.
export const sceneTheme = {
  grid: "#D9D2C3",
  gridSection: "#C4BBA8",
  selection: "#1F5C3F",
  hover: "#729581", // --hover (selection green at 60%) over the viewport background
  lock: "#5C5347",
} as const;
