import { useEffect, useRef } from "react";

export interface AppEvent {
  type: "key" | "show-picker" | "state" | "glasses" | "battery" | "live";
  name?: string;
  usage?: string;
  at?: string;
  battery?: number | null;
  bluetooth?: boolean;
  live?: Record<string, unknown>;
}

/**
 * Listen to the notices of the bridge.
 *
 * The window can be open in its own frame and in a browser at the same
 * time, so the events reach every window through one stream.
 */
export function useAppEvents(
  onKey: (event: AppEvent) => void,
  onShowPicker: () => void,
  onStateChange?: (event: AppEvent) => void
) {
  const keyRef = useRef(onKey);
  const pickerRef = useRef(onShowPicker);
  const stateRef = useRef(onStateChange);
  keyRef.current = onKey;
  pickerRef.current = onShowPicker;
  stateRef.current = onStateChange;

  useEffect(() => {
    let source: EventSource | null = null;
    try {
      source = new EventSource("/api/events");
    } catch {
      return;
    }
    source.onmessage = (message) => {
      try {
        const event = JSON.parse(message.data) as AppEvent;
        if (event.type === "key") {
          keyRef.current(event);
        } else if (event.type === "show-picker") {
          pickerRef.current();
        } else if (event.type === "live" && event.live) {
          window.dispatchEvent(new CustomEvent("mivibe:live", { detail: event.live }));
        } else if (
          event.type === "glasses" ||
          event.type === "battery" ||
          event.type === "state"
        ) {
          stateRef.current?.(event);
        }
      } catch {
        // a broken event must not stop the stream
      }
    };
    source.onerror = () => {
      // the browser reconnects on its own
    };
    return () => {
      source?.close();
    };
  }, []);
}
