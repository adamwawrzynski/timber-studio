import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { referencesApi } from "./api";
import { ReferencesPanel } from "./ReferencesPanel";
import type { Reference } from "./types";

const base: Reference = {
  id: "REF-001",
  kind: "url",
  url: "https://shop.example.com/table",
  filename: null,
  media_type: "text/html",
  use_for: "style",
  status: "fetched",
  blocked_reason: null,
  untrusted: true,
  facts: [
    { label: "Title", value: "Oak trestle table" },
    { label: "Size", value: "1200 bytes" },
  ],
  interpretation: { text: "Looks like ash, matte oil", confidence: 0.7 },
  created_at: "2026-12-15T08:00:00Z",
};

const actions = () => ({ addUrl: vi.fn().mockResolvedValue(undefined), upload: vi.fn().mockResolvedValue(undefined), remove: vi.fn().mockResolvedValue(undefined) });

function panel(references: Reference[], extra: Partial<Parameters<typeof ReferencesPanel>[0]> = {}) {
  return render(
    <ReferencesPanel
      references={references}
      actions={actions()}
      imageUrl={(id) => `/img/${id}`}
      onBack={() => {}}
      opener={null}
      error={null}
      busy={false}
      {...extra}
    />,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("ReferencesPanel", () => {
  it("[REFERENCES-008.S1] shows facts and the agent interpretation as separate sections with a confidence label", () => {
    panel([base]);
    const facts = screen.getByRole("region", { name: "Facts" });
    const interpretation = screen.getByRole("region", { name: "Agent interpretation" });
    expect(within(facts).getByText("Oak trestle table")).toBeInTheDocument();
    expect(within(facts).queryByText(/ash, matte oil/)).toBeNull();
    expect(within(interpretation).getByText(/ash, matte oil/)).toBeInTheDocument();
    expect(within(interpretation).getByText("70% — medium confidence")).toBeInTheDocument();
  });

  it("[REFERENCES-008.S2] marks fetched web content as untrusted with an icon", () => {
    panel([base]);
    const badge = screen.getByText("Untrusted web content");
    expect(badge.closest(".reference__badge")?.querySelector("svg")).not.toBeNull();
  });

  it("[REFERENCES-008.S3] shows a blocked link's reason and offers a screenshot upload that opens the file picker", async () => {
    const click = vi.spyOn(HTMLInputElement.prototype, "click");
    panel([{ ...base, id: "REF-002", status: "blocked", url: "http://127.0.0.1/", facts: [], interpretation: null, blocked_reason: "Links to this computer are not allowed." }]);
    expect(screen.getByText("Links to this computer are not allowed.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Upload a screenshot of the page instead" }));
    expect(click).toHaveBeenCalled();
  });

  it("[REFERENCES-008.S4] adds a URL with its tag and uploads a PNG as base64", async () => {
    const a = actions();
    panel([], { actions: a });
    await userEvent.type(screen.getByLabelText("Link"), "https://shop.example.com/t");
    await userEvent.selectOptions(screen.getByLabelText("Use for"), "style");
    await userEvent.click(screen.getByRole("button", { name: "Add link" }));
    expect(a.addUrl).toHaveBeenCalledWith("https://shop.example.com/t", "style");

    const file = new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "table.png", { type: "image/png" });
    await userEvent.upload(screen.getByLabelText("Image file"), file);
    expect(a.upload).toHaveBeenCalledWith(file, "style");

    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ...base, kind: "image" }), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    await referencesApi.addUrl("p1", "https://shop.example.com/t", "style");
    await referencesApi.uploadImage("p1", file, "style");
    vi.unstubAllGlobals();
    const [link, image] = fetchMock.mock.calls.map((c) => JSON.parse((c[1] as RequestInit).body as string));
    expect(link).toEqual({ url: "https://shop.example.com/t", use_for: "style" });
    expect(image).toEqual({ filename: "table.png", media_type: "image/png", data_base64: "iVBORw==", use_for: "style" });
  });

  it("[REFERENCES-008.S5] goes back to the chat and returns focus to the opener", async () => {
    const opener = document.createElement("button");
    document.body.append(opener);
    const onBack = vi.fn();
    panel([], { onBack, opener });
    await userEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(onBack).toHaveBeenCalled();
    expect(opener).toHaveFocus();
    opener.remove();
  });
});
