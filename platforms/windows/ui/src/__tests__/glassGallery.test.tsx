import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";
import { api } from "../api/client";

const captures = [
  {
    name: "fullres_x.jpg",
    bytes: 1573945,
    width: 3000,
    height: 2250,
    kind: "fullres",
  },
  {
    name: "ble_x.jpg",
    bytes: 86708,
    width: 480,
    height: 368,
    kind: "ble",
  },
];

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
      glassCaptures: vi.fn(async () => ({
        captures,
        total: captures.length,
        shown: captures.length,
        kinds: { fullres: 1, ble: 1 },
        captures_dir: "D:/captures",
      })),
      queryGlassCaptures: vi.fn(async () => ({
        captures,
        total: captures.length,
        shown: captures.length,
        kinds: { fullres: 1, ble: 1 },
        captures_dir: "D:/captures",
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

describe("the list of the pictures", () => {
  it("can be refreshed", async () => {
    renderGlasses();

    const button = await screen.findByText("リストを更新");
    fireEvent.click(button);

    await waitFor(() => {
      expect(api.queryGlassCaptures).toHaveBeenCalled();
    });
  });

  it("shows the real size of every picture", async () => {
    renderGlasses();

    await screen.findByText("fullres_x.jpg");

    expect(screen.getByText("3000×2250")).toBeTruthy();
    expect(screen.getByText("480×368")).toBeTruthy();
  });

  it("does not cut the picture, so the whole one is seen", async () => {
    renderGlasses();

    const image = await screen.findByAltText("fullres_x.jpg");

    // The picture keeps its own proportions, so nothing is cut off.
    expect(image.getAttribute("style") ?? "").toContain("3000 / 2250");
  });
});
