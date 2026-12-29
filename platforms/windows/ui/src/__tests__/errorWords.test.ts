import { describe, expect, it, vi } from "vitest";
import { errorWords } from "../components/errorWords";
import { ApiError, api } from "../api/client";
import { ja } from "../i18n/messages";

const t = (key: string) => (ja as Record<string, string>)[key] ?? key;

describe("the words of an error", () => {
  it("says the message of an error without a key", () => {
    const words = errorWords(t, new Error("something went wrong"));
    expect(words).toContain("something went wrong");
  });

  it("says the words of the key of the server", () => {
    const words = errorWords(
      t,
      new ApiError("設定がありません", "api.error.noConfig")
    );
    expect(words).toContain("設定がありません");
    expect(words).not.toContain("api.error.");
  });

  it("puts the values into the words", () => {
    const words = errorWords(
      t,
      new ApiError("x", "api.error.noMapping", { button: "power" })
    );
    expect(words).toContain("power");
  });

  it("keeps the key of the words when the server refuses", async () => {
    // The client keeps the key of the words, so the screen can say them
    // in the language of the user.
    const fetchMock = vi.fn(
      async (_path: string, _init?: RequestInit) =>
        new Response(
          JSON.stringify({
            ok: false,
            error: "設定がありません",
            error_key: "api.error.noConfig",
            params: {},
          }),
          { status: 400, headers: { "Content-Type": "application/json" } }
        )
    );
    vi.stubGlobal("fetch", fetchMock);
    try {
      await api.saveConfig({});
      expect.unreachable("the call should have failed");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect((error as ApiError).key).toBe("api.error.noConfig");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("says the message of the server when the key is not known", () => {
    const words = errorWords(t, new ApiError("the message", "api.error.unknown"));
    expect(words).toContain("the message");
  });
});
