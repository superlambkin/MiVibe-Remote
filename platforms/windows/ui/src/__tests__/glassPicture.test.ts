import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";

function answer(data: unknown): Response {
  return new Response(JSON.stringify({ ok: true, data }), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

describe("a picture of the glasses", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("is written where the user wants it", async () => {
    const fetchMock = vi.fn(
      async (_path: string, _init?: RequestInit) =>
        answer({ path: "D:\\pictures\\photo.jpg" })
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await api.saveGlassPicture("shot.jpg");

    expect(result.path).toBe("D:\\pictures\\photo.jpg");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [path, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(path).toBe("/api/glass/captures/save");
    expect(init.method).toBe("POST");
    expect(String(init.body)).toContain("shot.jpg");
  });

  it("reports that no place was chosen", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => answer({ path: "" })));

    const result = await api.saveGlassPicture("shot.jpg");

    expect(result.path).toBe("");
  });
});
