import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, waitFor } from "@testing-library/react";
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
    },
  };
});

interface Action {
  type: string;
  x?: number;
  y?: number;
  label?: string;
  /** The place that is clicked before the keys are sent. */
  target_x?: number;
  target_y?: number;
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

function writtenBindings(): Record<string, Action[]> {
  const written = saveBindings.mock.calls.at(-1)?.[0];
  return (written?.button_bindings ?? {}) as Record<string, Action[]>;
}

function changedBindings(onBindingsChange: ReturnType<typeof vi.fn>) {
  const changed = onBindingsChange.mock.calls.at(-1)?.[0] as
    | KeyBindings
    | undefined;
  return (changed?.button_bindings ?? {}) as Record<string, Action[]>;
}

function theRowOfTheClick() {
  const row = document.querySelector(".savedlist__point")?.parentElement;
  return row?.querySelectorAll(".stepper")[1] as HTMLButtonElement;
}

describe("the place a key is sent to", () => {
  it("is shown for a shortcut", () => {
    render(
      <I18nProvider>
        <ButtonsSection
          bindings={{
            button_bindings: {
              power: [{ type: "hotkey", keys: ["space"] }],
            },
          }}
          onBindingsChange={() => {}}
          notify={() => {}}
        />
      </I18nProvider>
    );

    expect(document.querySelectorAll(".target__input").length).toBe(2);
  });

  it("is not shown for a click", () => {
    render(
      <I18nProvider>
        <ButtonsSection
          bindings={{
            button_bindings: {
              power: [{ type: "click", x: 10, y: 20 }],
            },
          }}
          onBindingsChange={() => {}}
          notify={() => {}}
        />
      </I18nProvider>
    );

    expect(document.querySelectorAll(".target__input").length).toBe(0);
  });

  it("is written into the action when it is typed", () => {
    const onBindingsChange = vi.fn();
    render(
      <I18nProvider>
        <ButtonsSection
          bindings={{
            button_bindings: {
              power: [{ type: "hotkey", keys: ["space"] }],
            },
          }}
          onBindingsChange={onBindingsChange}
          notify={() => {}}
        />
      </I18nProvider>
    );

    const input = document.querySelectorAll(".target__input")[0] as HTMLInputElement;
    fireEvent.change(input, { target: { value: "1546" } });
    fireEvent.blur(input, { target: { value: "1546" } });

    expect(onBindingsChange).toHaveBeenCalled();
    const changed = onBindingsChange.mock.calls.at(-1)?.[0] as KeyBindings;
    const actions = (changed.button_bindings as Record<string, Action[]>)
      .power;
    expect(actions[0].target_x).toBe(1546);
  });
});

describe("the place of a saved click", () => {
  it("is moved on the key that owns it", async () => {
    const onBindingsChange = renderSection();

    theRowOfTheClick().click();

    await waitFor(() => expect(onBindingsChange).toHaveBeenCalled());
    const next = changedBindings(onBindingsChange);
    // The key that owns the click is the one that moves.
    expect(next.up[0].x).toBe(101);
    expect(next.up[0].y).toBe(200);
    // The other key is left as it was.
    expect(next.power[0].label).toBe("Obsidian.exe");
  });

  it("is not written while the number is being typed", async () => {
    renderSection();

    const input = document.querySelector(
      ".savedlist__point input[type='number']"
    ) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "150" } });

    expect(saveBindings).not.toHaveBeenCalled();
  });

  it("is written when the number is left alone", async () => {
    renderSection();

    const input = document.querySelector(
      ".savedlist__point input[type='number']"
    ) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "150" } });
    fireEvent.blur(input, { target: { value: "150" } });

    await waitFor(() => expect(saveBindings).toHaveBeenCalled());
    expect(writtenBindings().up[0].x).toBe(150);
  });

  it("is not written when the number is emptied", async () => {
    renderSection();

    const input = document.querySelector(
      ".savedlist__point input[type='number']"
    ) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "" } });
    fireEvent.blur(input, { target: { value: "" } });

    expect(saveBindings).not.toHaveBeenCalled();
  });

  it("is written to the disk on the key that owns it", async () => {
    renderSection();

    theRowOfTheClick().click();

    await waitFor(() => expect(saveBindings).toHaveBeenCalled());
    const next = writtenBindings();
    expect(next.up[0].x).toBe(101);
    expect(next.power[0].label).toBe("Obsidian.exe");
  });
});
