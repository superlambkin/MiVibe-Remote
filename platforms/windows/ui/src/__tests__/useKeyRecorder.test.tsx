import { describe, expect, it, vi } from "vitest";
import { act, render } from "@testing-library/react";
import { useKeyRecorder } from "../components/useKeyRecorder";

function Recorder({
  recording,
  onTokens,
  onCancel,
}: {
  recording: boolean;
  onTokens: (tokens: string[]) => void;
  onCancel?: () => void;
}) {
  useKeyRecorder({ recording, onTokens, onCancel });
  return null;
}

function press(code: string, options: KeyboardEventInit = {}) {
  act(() => {
    window.dispatchEvent(
      new KeyboardEvent("keydown", { code, key: code, ...options })
    );
  });
}

function lift(code: string) {
  act(() => {
    window.dispatchEvent(new KeyboardEvent("keyup", { code, key: code }));
  });
}

describe("the recorder of a key", () => {
  it("gives the key that was pressed", () => {
    const onTokens = vi.fn();
    render(<Recorder recording={true} onTokens={onTokens} />);

    press("KeyG");

    expect(onTokens).toHaveBeenCalledWith(["g"]);
  });

  it("keeps the modifiers that are held", () => {
    const onTokens = vi.fn();
    render(<Recorder recording={true} onTokens={onTokens} />);

    press("ControlLeft");
    press("AltRight");
    press("KeyG");

    expect(onTokens).toHaveBeenCalledWith(["leftctrl", "rightalt", "g"]);
  });

  it("forgets a modifier that was lifted", () => {
    const onTokens = vi.fn();
    render(<Recorder recording={true} onTokens={onTokens} />);

    press("ControlLeft");
    lift("ControlLeft");
    press("KeyG");

    expect(onTokens).toHaveBeenCalledWith(["g"]);
  });

  it("stops the recording with the escape key", () => {
    const onTokens = vi.fn();
    const onCancel = vi.fn();
    render(<Recorder recording={true} onTokens={onTokens} onCancel={onCancel} />);

    press("Escape");

    expect(onCancel).toHaveBeenCalled();
    expect(onTokens).not.toHaveBeenCalled();
  });

  it("says nothing while nothing is recorded", () => {
    const onTokens = vi.fn();
    render(<Recorder recording={false} onTokens={onTokens} />);

    press("KeyG");

    expect(onTokens).not.toHaveBeenCalled();
  });

  it("forgets the modifiers when the recording starts", () => {
    const onTokens = vi.fn();
    const { rerender } = render(
      <Recorder recording={false} onTokens={onTokens} />
    );

    press("ControlLeft");
    rerender(<Recorder recording={true} onTokens={onTokens} />);
    press("KeyG");

    expect(onTokens).toHaveBeenCalledWith(["g"]);
  });
});
