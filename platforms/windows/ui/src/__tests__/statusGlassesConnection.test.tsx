import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatusSection } from "../sections/StatusSection";
import { I18nProvider } from "../i18n";
import type { AppState } from "../api/client";

function theState(glassesBluetooth: boolean | null, glassesBattery: number | null) {
  return {
    status: { bridge_alive: true, audio_alive: false },
    battery: { remote: 85, glasses: glassesBattery },
    glasses_bluetooth: glassesBluetooth,
    config: {},
    logs: [],
  } as unknown as AppState;
}

function renderStatus(state: AppState) {
  return render(
    <I18nProvider>
      <StatusSection state={state} notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the connection of the glasses in the state", () => {
  it("says that the glasses answer over Bluetooth", () => {
    // The glasses answer over Bluetooth, but their battery cannot be
    // read.  That is two different things, and the screen shows both.
    renderStatus(theState(true, null));

    expect(screen.getByText("AI グラスの Bluetooth")).toBeTruthy();
    expect(screen.getByText("接続中")).toBeTruthy();
  });

  it("says that the glasses do not answer over Bluetooth", () => {
    renderStatus(theState(false, null));

    expect(screen.getByText("AI グラスの Bluetooth")).toBeTruthy();
    expect(screen.getAllByText("未接続").length).toBeGreaterThan(0);
  });

  it("shows the battery of the glasses on its own", () => {
    // The battery is a number, and the glasses answer over Bluetooth.
    // The battery is shown, and the connection is shown.
    renderStatus(theState(true, 42));

    expect(screen.getByText("42%")).toBeTruthy();
    expect(screen.getByText("AI グラスの Bluetooth")).toBeTruthy();
  });
});
