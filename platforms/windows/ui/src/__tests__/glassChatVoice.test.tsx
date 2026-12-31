import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import { ChatSection } from "../sections/ChatSection";

const glassChat = vi.fn(async () => ({
  answer: "こんにちは、ミウミウです。",
  image: "",
  spoken: true,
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

describe("the talk with the agent by voice", () => {
  it("waits for the words of the remote", () => {
    // The microphone of the remote types its words into the window that
    // has the focus, so the box of the message has to have it.
    renderChat();

    const box = screen.getByPlaceholderText("メッセージを入力");
    expect(document.activeElement).toBe(box);
  });

  it("says how to talk with the remote", () => {
    renderChat();

    expect(
      screen.getByText(/マイク長押し|マイク.*長押し|長押し/)
    ).toBeTruthy();
  });

  it("sends the words and speaks the answer", async () => {
    renderChat();

    const box = screen.getByPlaceholderText("メッセージを入力");
    fireEvent.change(box, { target: { value: "みゅうみゅう" } });
    fireEvent.click(screen.getByText("送る"));

    await waitFor(() => {
      expect(glassChat).toHaveBeenCalled();
    });
    expect(screen.getByText("こんにちは、ミウミウです。")).toBeTruthy();
  });
});
