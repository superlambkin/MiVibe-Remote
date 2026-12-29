// The hotkeys of the glasses use their own words.
//
// The recorder of the window knows which side of a modifier was pressed
// and knows the keys of the media.  The glasses only know the plain
// modifiers and a few keys, so the result is brought into their words
// here.  A key they do not know is refused instead of being written
// down, because the glasses would not be able to use it.

const MODIFIERS: Record<string, string> = {
  leftctrl: "ctrl",
  rightctrl: "ctrl",
  leftalt: "alt",
  rightalt: "alt",
  leftshift: "shift",
  rightshift: "shift",
  leftwin: "win",
  rightwin: "win",
};

const KEYS = new Set([
  "enter",
  "return",
  "space",
  "tab",
  "esc",
  "escape",
  "printscreen",
  "insert",
  "delete",
]);

export interface GlassHotkey {
  /** The hotkey in the words of the glasses, or "" when it cannot be used. */
  spec: string;
  /** Why the hotkey cannot be used, or "" when it can. */
  error: string;
}

export function toGlassHotkey(tokens: string[]): GlassHotkey {
  const modifiers: string[] = [];
  const keys: string[] = [];
  for (const token of tokens) {
    const name = token.toLowerCase();
    const modifier = MODIFIERS[name];
    if (modifier) {
      if (!modifiers.includes(modifier)) modifiers.push(modifier);
      continue;
    }
    if (KEYS.has(name)) {
      keys.push(name);
      continue;
    }
    if (/^[a-z]$/.test(name) || /^[0-9]$/.test(name)) {
      keys.push(name);
      continue;
    }
    if (/^f([1-9]|1[0-9]|2[0-4])$/.test(name)) {
      keys.push(name);
      continue;
    }
    return { spec: "", error: `the glasses do not know the key ${token}` };
  }
  if (keys.length === 0) {
    return { spec: "", error: "a key is needed beside the modifiers" };
  }
  return { spec: [...modifiers, ...keys].join("+"), error: "" };
}
