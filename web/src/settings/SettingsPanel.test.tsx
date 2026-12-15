import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import type { Config } from "../api/types";
import type { SettingsApi } from "./api";
import { SettingsPanel } from "./SettingsPanel";
import type { ModelCatalog, RuntimeSettings } from "./types";

const settings: RuntimeSettings = {
  provider: "anthropic",
  model: "claude-sonnet-5-5",
  max_iterations: 8,
  max_tool_calls: 40,
  max_context_turns: 8,
  max_context_tokens: 60000,
  autonomy: "agentic",
  detail_level: "basic",
  keys: { anthropic: "memory", openai: "none" },
  key_status: "unverified",
  ceilings: { max_iterations: 64, max_tool_calls: 200, max_context_turns: 64, max_context_tokens: 1000000 },
};
const catalog: ModelCatalog = {
  defaults: { anthropic: "claude-sonnet-5-5", openai: "gpt-4.1-mini" },
  providers: {
    anthropic: [{ id: "claude-sonnet-5-5", label: "Claude Sonnet 5.5", vision: true, tool_calling: true, approx_usd_per_iteration: 0.04 }],
    openai: [{ id: "gpt-4.1-mini", label: "GPT-4.1 mini", vision: false, tool_calling: true, approx_usd_per_iteration: 0.005 }],
  },
};
const config: Config = {
  provider: "anthropic",
  has_key: true,
  key_storage: "memory",
  capabilities: { live_agent: true, byok: true, custom_code: true },
};

function fakeApi(over: Partial<SettingsApi> = {}): SettingsApi {
  return {
    get: vi.fn().mockResolvedValue(settings),
    patch: vi.fn().mockResolvedValue(settings),
    putKey: vi.fn().mockResolvedValue(undefined),
    deleteKey: vi.fn().mockResolvedValue(undefined),
    test: vi.fn().mockResolvedValue({ ok: true }),
    models: vi.fn().mockResolvedValue(catalog),
    raiseBudget: vi.fn(),
    grantApproval: vi.fn(),
    ...over,
  };
}

function setup(over: { api?: Partial<SettingsApi>; config?: Config; onChanged?: () => void } = {}) {
  const api = fakeApi(over.api);
  const onBack = vi.fn();
  const onChanged = over.onChanged ?? vi.fn();
  render(<SettingsPanel api={api} settings={settings} catalog={catalog} config={over.config ?? config} onBack={onBack} opener={null} onChanged={onChanged} />);
  return { api, onBack, onChanged };
}

describe("settings panel", () => {
  it("[SETTINGS-007.S1] shows current values and the capability notes of the selected model", () => {
    setup();
    expect(screen.getByLabelText("Provider")).toHaveValue("anthropic");
    expect(screen.getByLabelText("Model")).toHaveValue("claude-sonnet-5-5");
    expect(screen.getByLabelText("Max iterations")).toHaveValue(8);
    expect(screen.getByLabelText("Max tool calls")).toHaveValue(20);
    expect(screen.getByRole("radio", { name: "Agentic" })).toBeChecked();
    expect(screen.getByLabelText("Detail level")).toHaveValue("basic");
    const notes = screen.getByRole("list", { name: "Model capabilities" });
    expect(within(notes).getByText("Vision")).toBeInTheDocument();
    expect(within(notes).getByText("Tool calling")).toBeInTheDocument();
    expect(screen.getByText(/Estimated cost per run: up to about \$0\.32 \(estimate\)/)).toBeInTheDocument();
    expect(screen.getByLabelText("API key")).toHaveValue("");
  });

  it("[SETTINGS-007.S2] saving sends one patch and one key request, then clears the key field", async () => {
    const { api, onChanged } = setup();
    const limit = screen.getByLabelText("Max iterations");
    await userEvent.clear(limit);
    await userEvent.type(limit, "12");
    await userEvent.click(screen.getByRole("radio", { name: "Ask before changes" }));
    await userEvent.type(screen.getByLabelText("API key"), "sk-ant-NEW-KEY");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(api.patch).toHaveBeenCalledTimes(1);
    expect(api.patch).toHaveBeenCalledWith({ max_iterations: 12, autonomy: "ask" });
    expect(api.putKey).toHaveBeenCalledTimes(1);
    expect(api.putKey).toHaveBeenCalledWith("anthropic", "sk-ant-NEW-KEY");
    expect(screen.getByLabelText("API key")).toHaveValue("");
    expect(onChanged).toHaveBeenCalled();
  });

  it("shows the context window limits and sends only the changed one", async () => {
    const { api } = setup();
    expect(screen.getByLabelText("Trim history after turns")).toHaveValue(8);
    expect(screen.getByLabelText("Trim history after tokens")).toHaveValue(60000);
    const tokens = screen.getByLabelText("Trim history after tokens");
    await userEvent.clear(tokens);
    await userEvent.type(tokens, "30000");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(api.patch).toHaveBeenCalledWith({ max_context_tokens: 30000 });
  });

  it("[SETTINGS-007.S3] a rejected key is an inline alert tied to the key field", async () => {
    setup({ api: { putKey: vi.fn().mockRejectedValue(new ApiError(422, "api_key: must start with sk-ant-")) } });
    await userEvent.type(screen.getByLabelText("API key"), "abc");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("api_key: must start with sk-ant-");
    const field = screen.getByLabelText("API key");
    expect(field.getAttribute("aria-describedby")?.split(" ")).toContain(alert.id);
    expect(field).toHaveAttribute("aria-invalid", "true");
  });

  it("[SETTINGS-007.S4] the storage sentence follows key_storage and claims nothing when unknown", () => {
    const sentences = [
      ["memory", "Your key is kept in the backend's memory and is never written to disk."],
      ["environment", "The key comes from the server environment."],
    ] as const;
    for (const [storage, text] of sentences) {
      const { unmount } = render(
        <SettingsPanel api={fakeApi()} settings={settings} catalog={catalog} config={{ ...config, key_storage: storage }} onBack={vi.fn()} opener={null} onChanged={vi.fn()} />,
      );
      expect(screen.getByText(text)).toBeInTheDocument();
      unmount();
    }
    render(<SettingsPanel api={fakeApi()} settings={settings} catalog={catalog} config={{ ...config, key_storage: null }} onBack={vi.fn()} opener={null} onChanged={vi.fn()} />);
    expect(screen.queryByText(/never written to disk|server environment|never saved/i)).toBeNull();
  });

  it("[SETTINGS-007.S5] test connection reports the reason and never shows the key", async () => {
    const { api } = setup({ api: { test: vi.fn().mockResolvedValue({ ok: false, reason: "invalid_key" }) } });
    await userEvent.type(screen.getByLabelText("API key"), "sk-ant-TYPED-SECRET");
    await userEvent.click(screen.getByRole("button", { name: "Test connection" }));
    expect(await screen.findByRole("status")).toHaveTextContent("The provider rejected this key.");
    expect(api.test).toHaveBeenCalled();
    expect(document.body.innerHTML).not.toContain("sk-ant-TYPED-SECRET");
  });

  it("[SETTINGS-009.S2] byok off hides the key field and explains that the server manages the key", () => {
    setup({ config: { ...config, capabilities: { live_agent: true, byok: false, custom_code: true } } });
    expect(screen.queryByLabelText("API key")).toBeNull();
    expect(screen.getByText("The API key is managed by the server in this deployment.")).toBeInTheDocument();
  });

  it("[SETTINGS-009.S3] custom code off is stated", () => {
    setup({ config: { ...config, capabilities: { live_agent: true, byok: true, custom_code: false } } });
    expect(screen.getByText("Custom code: off in this deployment")).toBeInTheDocument();
  });

  it("returns to the chat", async () => {
    const { onBack } = setup();
    await userEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(onBack).toHaveBeenCalled();
  });
});
