import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";

function answer(data: unknown): Response {
  return new Response(JSON.stringify({ ok: true, data }), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

describe("the test of the agent of the glasses", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("asks the bridge and tells what happened", async () => {
    const fetchMock = vi.fn(
      async (_path: string, _init?: RequestInit) =>
        answer({
          cli: "C:/fake/claude.cmd",
          found: true,
          answer: "pong",
          seconds: 1.5,
          model: "sonnet",
          error: "",
        })
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await api.testGlassAgent();

    expect(result.found).toBe(true);
    expect(result.answer).toBe("pong");
    expect(result.cli).toBe("C:/fake/claude.cmd");
    const [path, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(path).toBe("/api/glass/agent/test");
    expect(init.method).toBe("POST");
  });
});
