import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";

const captures = [
  {
    name: "ble_20261230_1.jpg",
    bytes: 86708,
    width: 480,
    height: 368,
    kind: "ble",
    taken_at: "2026-12-30 08:00:00",
  },
  {
    name: "fullres_20261230_2.jpg",
    bytes: 1613945,
    width: 3000,
    height: 2250,
    kind: "fullres",
    taken_at: "2026-12-30 08:01:00",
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
        kinds: { ble: 1, fullres: 1 },
        captures_dir: "D:/captures",
      })),
      queryGlassCaptures: vi.fn(async () => ({
        captures,
        total: captures.length,
        shown: captures.length,
        kinds: { ble: 1, fullres: 1 },
        captures_dir: "D:/captures",
      })),
      wifiStatus: vi.fn(async () => ({
        cards: [],
        glasses: {
          interface: "WLAN",
          ssid: "",
          ip: "",
          ap_host: "",
          connected: false,
          bluetooth_connected: false,
        },
        glasses_connected: false,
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

describe("the pictures of the glasses", () => {
  it("say when the picture was taken", async () => {
    renderGlasses();

    await screen.findByText("ble_20261230_1.jpg");

    expect(screen.getByText("2026-12-30 08:00:00")).toBeTruthy();
  });

  it("say what kind of picture it is", async () => {
    renderGlasses();

    await screen.findByText("ble_20261230_1.jpg");

    expect(screen.getByText("BLE")).toBeTruthy();
  });

  it("can be walked through, one after the other", async () => {
    renderGlasses();

    await screen.findByText("ble_20261230_1.jpg");
    fireEvent.click(screen.getByAltText("ble_20261230_1.jpg"));

    // The picture that is open is the real one.
    const opened = await screen.findByRole("dialog");
    await waitFor(() => {
      expect(opened.querySelector("img")?.getAttribute("src")).toContain("full=1");
    });

    // 次の絵へ進める。
    fireEvent.click(screen.getByLabelText("次の絵"));
    await waitFor(() => {
      expect(screen.getByRole("dialog").querySelector("img")?.getAttribute("src")).toContain(
        "fullres_20261230_2.jpg"
      );
    });
  });

  it("can be closed with the escape key", async () => {
    renderGlasses();

    await screen.findByText("ble_20261230_1.jpg");
    fireEvent.click(screen.getByAltText("ble_20261230_1.jpg"));
    await waitFor(() => expect(screen.getByRole("dialog")).toBeTruthy());

    fireEvent.keyDown(window, { key: "Escape" });

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
  });
});
