import { describe, expect, it } from "vitest";
import { glassesBatteryText } from "../components/glassesStrip";

describe("the battery of the glasses in the strip of the state", () => {
  it("says connected when the glasses answer and the battery is known", () => {
    expect(glassesBatteryText(52, true, "接続中", "未接続")).toBe("接続中 · 52%");
  });

  it("does not say connected when the glasses do not answer", () => {
    // The battery is an old number, from the time the glasses answered.
    // So the strip must not say "connected" beside it.
    const text = glassesBatteryText(52, false, "接続中", "未接続");

    expect(text).not.toContain("接続中");
    expect(text).toContain("52%");
    expect(text).toContain("未接続");
  });

  it("says not connected when nothing is known", () => {
    expect(glassesBatteryText(null, false, "接続中", "未接続")).toBe("未接続");
    expect(glassesBatteryText(undefined, null, "接続中", "未接続")).toBe("未接続");
    expect(glassesBatteryText(null, true, "接続中", "未接続")).toBe("接続中");
  });

  it("shows charging status when glasses report charging", () => {
    expect(glassesBatteryText(42, true, "接続中", "未接続", true, "充電中")).toBe("充電中 · 42%");
    expect(glassesBatteryText(null, true, "接続中", "未接続", true, "充電中")).toBe("充電中");
    expect(glassesBatteryText(42, true, "接続中", "未接続", false, "充電中")).toBe("接続中 · 42%");
  });
});
