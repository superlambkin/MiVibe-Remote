import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";
import { api } from "../api/client";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      glassConfig: vi.fn(async () => ({ config: { glasses: {}, wifi: {}, hotkeys: {} } })),
      glassSchema: vi.fn(async () => ({ groups: [], fields: {}, source: "local" })),
      glassCaptures: vi.fn(async () => ({ captures: [], directory: "" })),
      tryGlass: vi.fn(async (way: string) => ({
        ok: true,
        name: way === "wifi" ? "fullres_x.jpg" : "ble_x.jpg",
        answer: way === "agent" ? "ミウミウです。" : "",
        seconds: 1.2,
        error: "",
      })),
    },
  };
});

function renderGlasses() {
  return render(
    <I18nProvider>
      <GlassSection notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the things of the glasses", () => {
  it("can be tried from the screen", async () => {
    renderGlasses();

    await screen.findByText("BLE 撮影を試す");
    expect(screen.getByText("Wi-Fi 撮影を試す")).toBeTruthy();
    expect(screen.getByText("音声エージェントを試す")).toBeTruthy();
  });

  it("takes a picture over BLE when it is asked", async () => {
    renderGlasses();

    const button = await screen.findByText("BLE 撮影を試す");
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.tryGlass).toHaveBeenCalledWith("ble", "");
    });
  });

  it("takes a picture over Wi-Fi when it is asked", async () => {
    renderGlasses();

    const button = await screen.findByText("Wi-Fi 撮影を試す");
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.tryGlass).toHaveBeenCalledWith("wifi", "");
    });
  });

  it("asks the agent when it is asked", async () => {
    renderGlasses();

    const button = await screen.findByText("音声エージェントを試す");
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.tryGlass).toHaveBeenCalledWith("agent", expect.any(String));
    });
  });
});
