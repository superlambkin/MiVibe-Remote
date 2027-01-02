import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { ChatSection } from "../sections/ChatSection";

const glassChat = vi.fn(async () => ({
  answer: "_cat の写真です",
  image: "fullres_1.jpg",
  spoken: true,
}));
const tryGlass = vi.fn(async () => ({
  ok: true,
  name: "ble_20261231_120000.jpg",
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>(
    "../api/client"
  );
  return {
    ...actual,
    api: {
      ...actual.api,
      glassChat: (...args: unknown[]) => glassChat(...(args as [])),
      tryGlass: (...args: unknown[]) => tryGlass(...(args as [])),
      glassCaptures: async () => ({
        captures: [],
        total: 0,
        shown: 0,
        kinds: {},
        captures_dir: "",
      }),
    },
  };
});

function renderChat() {
  return render(
    <I18nProvider>
      <ChatSection notify={() => {}} />
    </I18nProvider>,
  );
}

describe("the talk with the agent", () => {
  it("sends the message and shows the answer", async () => {
    renderChat();

    const box = screen.getByPlaceholderText("メッセージを入力");
    fireEvent.change(box, { target: { value: "何が見える？" } });
    fireEvent.click(screen.getByText("送る"));

    await waitFor(() => {
      expect(glassChat).toHaveBeenCalled();
    });
    const call = glassChat.mock.calls[0] as unknown as [string, string, boolean];
    expect(call[0]).toBe("何が見える？");
    expect(call[1]).toBe("");
    // The answer comes back and is shown.
    await waitFor(() => {
      expect(screen.getByText("_cat の写真です")).toBeTruthy();
    });
    expect(screen.getByText("何が見える？")).toBeTruthy();
  });

  it("puts the picture of the glasses into the talk", async () => {
    renderChat();

    fireEvent.click(screen.getByText("グラスの写真を送って"));

    await waitFor(() => {
      expect(tryGlass).toHaveBeenCalled();
    });
    const box = screen.getByPlaceholderText("メッセージを入力");
    fireEvent.change(box, { target: { value: "これは何？" } });
    fireEvent.click(screen.getByText("送る"));

    await waitFor(() => {
      expect(glassChat).toHaveBeenCalled();
    });
    const call = glassChat.mock.calls[0] as unknown as [string, string, boolean];
    expect(call[1]).toBe("ble_20261231_120000.jpg");
  });

  it("asks for the answer to be spoken by default and allows muting", async () => {
    window.localStorage.removeItem("mivibe.chat.speak");
    renderChat();

    const box = screen.getByPlaceholderText("メッセージを入力");
    fireEvent.change(box, { target: { value: "こんにちは" } });
    fireEvent.click(screen.getByText("送る"));

    await waitFor(() => {
      expect(glassChat).toHaveBeenCalled();
    });
    const call = glassChat.mock.calls[0] as unknown as [string, string, boolean];
    expect(call[2]).toBe(true);

    fireEvent.click(screen.getByText("声で返す"));
    expect(window.localStorage.getItem("mivibe.chat.speak")).toBe("0");
  });
});
