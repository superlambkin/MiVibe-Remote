// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";
import { copyText } from "../components/clipboard";

describe("the clipboard helper", () => {
  it("uses the clipboard of the browser", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });

    const copied = await copyText("hello");

    expect(copied).toBe(true);
    expect(writeText).toHaveBeenCalledWith("hello");
  });

  it("falls back to the hidden field when the clipboard refuses", async () => {
    Object.assign(navigator, {
      clipboard: {
        writeText: vi.fn().mockRejectedValue(new Error("no focus")),
      },
    });
    document.execCommand = vi.fn().mockReturnValue(true);

    const copied = await copyText("hello");

    expect(copied).toBe(true);
    expect(document.execCommand).toHaveBeenCalledWith("copy");
  });

  it("reports a failure when neither way works", async () => {
    Object.assign(navigator, {
      clipboard: { writeText: vi.fn().mockRejectedValue(new Error("no focus")) },
    });
    document.execCommand = vi.fn().mockReturnValue(false);

    const copied = await copyText("hello");

    expect(copied).toBe(false);
  });

  it("leaves no field behind", async () => {
    Object.assign(navigator, { clipboard: undefined });
    document.execCommand = vi.fn().mockReturnValue(true);

    await copyText("hello");

    expect(document.querySelectorAll("textarea").length).toBe(0);
  });
});
