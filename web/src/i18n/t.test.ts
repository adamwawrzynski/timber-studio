import { afterEach, describe, expect, it, vi } from "vitest";
import { setCatalog, t } from "./t";

afterEach(() => {
  setCatalog({});
  vi.restoreAllMocks();
});

describe("t()", () => {
  it("[WEB-FRONTEND-016.S1] strings come from the catalog and can be overridden", () => {
    expect(t("composer.send")).toBe("Send");
    setCatalog({ "composer.send": "Wyślij" });
    expect(t("composer.send")).toBe("Wyślij");
  });

  it("[WEB-FRONTEND-016.S2] a missing key returns the key and warns once in development", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    expect(t("does.not.exist")).toBe("does.not.exist");
    expect(t("does.not.exist")).toBe("does.not.exist");
    expect(warn).toHaveBeenCalledTimes(1);
  });

  it("interpolates {n}-style params", () => {
    expect(t("run.title", { n: 3 })).toBe("Run #3");
  });
});
