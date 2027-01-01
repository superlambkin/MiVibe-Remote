import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { ButtonsSection } from "../sections/ButtonsSection";
import type { KeyBindings } from "../api/client";

const saveBindings = vi.fn(async (_bindings: KeyBindings) => ({}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      saveBindings: (bindings: KeyBindings) => saveBindings(bindings),
      showMarker: async () => ({}),
      testAction: async () => ({ summary: "" }),
      captureScreenPoint: async () => ({
        x: 2835,
        y: 700,
        captured: true,
        button: "right",
        window_class: "Chrome_WidgetWin_1",
        window_title: "Obsidian",
        window_process: "Obsidian.exe",
      }),
      screenWindow: async () => ({
        window_class: "Chrome_WidgetWin_1",
        window_title: "Obsidian",
        window_process: "Obsidian.exe",
      }),
    },
  };
});

interface Action {
  type: string;
  x?: number;
  y?: number;
  button?: string;
  label?: string;
  /** The place that is clicked before the keys are sent. */
  target_x?: number;
  target_y?: number;
  target_class?: string;
  target_title?: string;
  target_process?: string;
}

const bindings: KeyBindings = {
  button_bindings: {
    power: [{ type: "command", label: "Obsidian.exe", args: ["Obsidian.exe"] }],
    up: [{ type: "click", x: 100, y: 200, label: "(100, 200)" }],
  },
};

function renderSection(onBindingsChange = vi.fn()) {
  render(
    <I18nProvider>
      <ButtonsSection
        bindings={bindings}
        onBindingsChange={onBindingsChange}
        notify={vi.fn()}
      />
    </I18nProvider>
  );
  return onBindingsChange;
}

function changedBindings(onBindingsChange: ReturnType<typeof vi.fn>) {
  const changed = onBindingsChange.mock.calls.at(-1)?.[0] as
    | KeyBindings
    | undefined;
  return (changed?.button_bindings ?? {}) as Record<string, Action[]>;
}

describe("the window of a saved click", () => {
  it("is remembered when the point is captured", async () => {
    // The click goes to the window that is in front.  So the window of
    // the place has to be remembered, or the click goes elsewhere.
    const changed = renderSection();

    fireEvent.click(await screen.findByText("画面をクリック"));

    await waitFor(() => {
      expect(changedBindings(changed).power?.[0]?.target_x).toBe(2835);
    });
    const action = changedBindings(changed).power?.[0];
    expect(action?.button).toBe("left");
    expect(action?.target_y).toBe(700);
    expect(action?.target_class).toBe("Chrome_WidgetWin_1");
    expect(action?.target_title).toBe("Obsidian");
    expect(action?.target_process).toBe("Obsidian.exe");
  });

  it("is looked up for the clicks that have no window yet", async () => {
    // The clicks that were saved before are repaired, so the user does
    // not have to capture them one by one again.
    const changed = renderSection();

    fireEvent.click(await screen.findByText("クリックの窓を調べる"));

    await waitFor(() => {
      const action = changedBindings(changed).up?.[0];
      expect(action?.target_class).toBe("Chrome_WidgetWin_1");
    });
    const action = changedBindings(changed).up?.[0];
    expect(action?.target_x).toBe(100);
    expect(action?.target_y).toBe(200);
    expect(action?.target_title).toBe("Obsidian");
    expect(action?.target_process).toBe("Obsidian.exe");
  });
});
