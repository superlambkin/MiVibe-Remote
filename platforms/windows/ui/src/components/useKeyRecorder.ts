import { useEffect, useRef } from "react";
import { MODIFIER_CODES, keyTokensFromCode } from "./keyRecorder";

export interface KeyRecorderOptions {
  /** True while a key is being recorded. */
  recording: boolean;
  /** The tokens of the key that was pressed. */
  onTokens: (tokens: string[]) => void;
  /** The recording was stopped without a key (the escape key). */
  onCancel?: () => void;
}

/**
 * Record the key of the keyboard that the user presses.
 *
 * The modifiers are remembered while they are held, so the left and the
 * right side of the keyboard stay apart.  The escape key stops the
 * recording instead of being recorded.
 */
export function useKeyRecorder({
  recording,
  onTokens,
  onCancel,
}: KeyRecorderOptions): void {
  // The modifiers are remembered while they are held, so the left and
  // the right side of the keyboard stay apart.
  const heldModifiers = useRef<string[]>([]);

  useEffect(() => {
    if (!recording) {
      heldModifiers.current = [];
      return;
    }

    const onKeyDown = (event: KeyboardEvent) => {
      event.preventDefault();
      event.stopPropagation();
      if (event.code === "Escape") {
        // The escape key stops the recording, it is not a key of the
        // shortcut.
        heldModifiers.current = [];
        onCancel?.();
        return;
      }
      const held = heldModifiers.current;
      if (MODIFIER_CODES.includes(event.code)) {
        if (!held.includes(event.code)) held.push(event.code);
        return;
      }
      const tokens = keyTokensFromCode([...held, event.code]);
      held.length = 0;
      if (tokens.length === 0) return;
      onTokens(tokens);
    };

    const onKeyUp = (event: KeyboardEvent) => {
      const held = heldModifiers.current;
      const index = held.indexOf(event.code);
      if (index >= 0) held.splice(index, 1);
    };

    window.addEventListener("keydown", onKeyDown, true);
    window.addEventListener("keyup", onKeyUp, true);
    return () => {
      window.removeEventListener("keydown", onKeyDown, true);
      window.removeEventListener("keyup", onKeyUp, true);
    };
  }, [recording, onTokens, onCancel]);
}
