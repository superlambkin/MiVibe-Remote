import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GlassSection } from "../sections/GlassSection";
import { I18nProvider } from "../i18n";

const wifiStatus = vi.fn(async (..._args: unknown[]) => ({
  cards: [],
  glasses: {
    interface: "WLAN",
    ssid: "",
    ip: "",
    ap_host: "",
    connected: false,
    bluetooth_connected: false,
  },
}));

const saveGlassConfig = vi.fn(async (...args: unknown[]) => ({
  config: args[0],
  available: true,
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      glassConfig: vi.fn(async () => ({
        config: {
          glasses: {
            name: "HS600",
            address: "C3:01:05:00:0A:9F",
            scan_timeout_sec: 8,
            sleep_minutes: 10,
            voice_wake_phrases: ["みゅうみゅう"],
          },
        },
        captures_dir: "",
        available: true,
      })),
      glassSchema: vi.fn(async () => ({
        groups: ["glasses"],
        fields: {
          glasses: [
            {
              key: "voice_wake_phrases",
              label_ja: "ウェイク言葉",
              label_zh: "唤醒词",
              label_en: "Wake phrases",
              kind: "list",
              help_ja: "",
              help_zh: "",
              help_en: "",
              choices: [],
              choices_from: "",
              minimum: null,
              maximum: null,
              step: null,
              unit: "",
              secret: false,
              readonly: false,
            },
            {
              key: "sleep_minutes",
              label_ja: "スリープ時間",
              label_zh: "睡眠时间",
              label_en: "Sleep time",
              kind: "number",
              help_ja: "",
              help_zh: "",
              help_en: "",
              choices: [],
              choices_from: "",
              minimum: 1,
              maximum: 240,
              step: 1,
              unit: "分",
              secret: false,
              readonly: false,
            },
          ],
        },
        source: "local",
      })),
      glassCaptures: vi.fn(async () => ({
        captures: [],
        total: 0,
        shown: 0,
        kinds: {},
        captures_dir: "",
      })),
      queryGlassCaptures: vi.fn(async () => ({
        captures: [],
        total: 0,
        shown: 0,
        kinds: {},
        captures_dir: "",
      })),
      wifiStatus: (...args: unknown[]) => wifiStatus(...(args as [])),
      saveGlassConfig: (...args: unknown[]) => saveGlassConfig(...(args as [])),
      glassInterfaces: vi.fn(async () => ({ interfaces: [] })),
    },
  };
});

function renderGlass() {
  return render(
    <I18nProvider>
      <GlassSection notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the settings of the glasses are saved", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("tells the bridge that the screen is watching", async () => {
    // The screen asks every ten seconds.  Without the hint the bridge
    // would wait for the sleep time, and the screen would say "not
    // connected" for half an hour while the glasses are in fact there.
    renderGlass();

    await waitFor(() => {
      expect(wifiStatus).toHaveBeenCalled();
    });
    const arg = wifiStatus.mock.calls[0][0] as { watch?: boolean } | undefined;
    expect(arg?.watch).toBe(true);
  });

  it("saves the number when Enter is pressed", async () => {
    renderGlass();

    const box = await screen.findByDisplayValue("10");
    fireEvent.change(box, { target: { value: "30" } });
    fireEvent.keyDown(box, { key: "Enter" });

    await waitFor(() => {
      expect(saveGlassConfig).toHaveBeenCalled();
    });
    const sent = (saveGlassConfig.mock.calls[0]?.[0] ?? {}) as {
      glasses?: { sleep_minutes?: number };
    };
    expect(sent.glasses?.sleep_minutes).toBe(30);
  });

  it("can type into the list field and save it", async () => {
    // The list field of the wake phrases had no onChange, so React
    // made it read-only: the list could not be changed at all.
    renderGlass();

    const box = (await screen.findAllByRole("textbox"))[0] as HTMLInputElement;
    fireEvent.change(box, { target: { value: "みゅうみゅう, hello" } });
    fireEvent.blur(box);

    await waitFor(() => {
      expect(saveGlassConfig).toHaveBeenCalled();
    });
    const sent = (saveGlassConfig.mock.calls[0]?.[0] ?? {}) as {
      glasses?: { voice_wake_phrases?: string[] };
    };
    expect(sent.glasses?.voice_wake_phrases).toEqual(["みゅうみゅう", "hello"]);
  });

  it("keeps the first change when two are saved quickly", async () => {
    // The save used a stale snapshot of the config, so a quick second
    // save sent the first field back to its old value.
    const holder: { release?: () => void } = {};
    saveGlassConfig.mockImplementationOnce(
      (...args: unknown[]) =>
        new Promise((resolve) => {
          holder.release = () => resolve({ config: args[0], available: true });
        }),
    );

    renderGlass();

    const number = await screen.findByDisplayValue("10");
    fireEvent.change(number, { target: { value: "30" } });
    fireEvent.blur(number);

    const list = (await screen.findAllByRole("textbox"))[0] as HTMLInputElement;
    fireEvent.change(list, { target: { value: "hello" } });
    fireEvent.blur(list);

    await waitFor(() => {
      expect(saveGlassConfig.mock.calls.length).toBe(2);
    });
    const second = (saveGlassConfig.mock.calls[1]?.[0] ?? {}) as {
      glasses?: { sleep_minutes?: number; voice_wake_phrases?: string[] };
    };
    expect(second.glasses?.sleep_minutes).toBe(30);
    expect(second.glasses?.voice_wake_phrases).toEqual(["hello"]);
    holder.release?.();
  });

  it("shows the saved value again when the number is cleared", async () => {
    // Clearing the field left the draft empty for good, and the field
    // no longer showed what is saved.
    renderGlass();

    const number = await screen.findByDisplayValue("10");
    fireEvent.change(number, { target: { value: "" } });
    fireEvent.blur(number);

    await waitFor(() => {
      expect((screen.getByRole("spinbutton") as HTMLInputElement).value).toBe("10");
    });
  });

  it("has a save button next to the number", async () => {
    renderGlass();

    const box = await screen.findByDisplayValue("10");
    fireEvent.change(box, { target: { value: "45" } });
    fireEvent.click(screen.getByText("保存"));

    await waitFor(() => {
      expect(saveGlassConfig).toHaveBeenCalled();
    });
    const sent = (saveGlassConfig.mock.calls[0]?.[0] ?? {}) as {
      glasses?: { sleep_minutes?: number };
    };
    expect(sent.glasses?.sleep_minutes).toBe(45);
  });
});
