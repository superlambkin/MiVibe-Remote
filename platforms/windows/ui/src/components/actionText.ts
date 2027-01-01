import type { MappingAction } from "../api/client";
import { describeTokens } from "./keyRecorder";

/**
 * Say what a key does, in one line.  The screen of the keys and the
 * history of the received keys use the same words, so the words live
 * here.
 */
export function describeAction(
  action: MappingAction | undefined,
  cycleLabel = "",
  cycleTarget = ""
): string {
  if (!action) return "";
  switch (action.type) {
    case "hotkey":
      return describeTokens(action.keys ?? []);
    case "key":
      return String(action.key ?? "");
    case "text":
      return String(action.text ?? "");
    case "click":
      return `(${action.x ?? 0}, ${action.y ?? 0})`;
    case "mouse_wheel":
      return Number(action.delta ?? 0) > 0 ? "▲" : "▼";
    case "command":
      return action.label ?? String(action.args?.[0] ?? "");
    case "preset_cycle":
      // The row says which profile the key switches to.
      return cycleTarget ? `${cycleLabel} → ${cycleTarget}` : cycleLabel;
    case "glass_live_toggle": {
      const mode = String(action.mode ?? "toggle");
      const modeLabels: Record<string, string> = {
        toggle: "ON/OFF",
        start: "ON",
        stop: "OFF",
        wakeup_toggle: "Hi, MiuMiu",
      };
      return `${action.label ?? "AIグラス Live 通話"} (${modeLabels[mode] ?? "ON/OFF"})`;
    }
    default:
      return action.type;
  }
}

/**
 * The words of an action, with the program it opens.  The path is
 * useful when the key opens an application.
 */
export function describeActionWithPath(
  action: MappingAction | undefined,
  path = "",
  cycleLabel = "",
  cycleTarget = ""
): string {
  const words = describeAction(action, cycleLabel, cycleTarget);
  if (!words) return "";
  if (action?.type === "command" && path) {
    return `${words} (${path})`;
  }
  return words;
}

/**
 * The output of a key, looked up by the name of the key.  It is empty
 * when the key has no action.
 */
export function outputFor(
  bindings: Record<string, unknown[]>,
  name: string,
  cycleLabel = "",
  cycleTarget = ""
): string {
  const actions = bindings?.[name];
  if (!Array.isArray(actions) || actions.length === 0) return "";
  return describeAction(
    actions[0] as MappingAction,
    cycleLabel,
    cycleTarget
  );
}
