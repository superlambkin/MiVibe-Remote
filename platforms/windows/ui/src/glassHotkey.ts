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
  ctrl: "ctrl",
  leftalt: "alt",
  rightalt: "alt",
  alt: "alt",
  leftshift: "shift",
  rightshift: "shift",
  shift: "shift",
  leftwin: "win",
  rightwin: "win",
  win: "win",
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
  /** The key of the words, so they can be said in any language. */
  errorKey: string;
  /** The values of the words. */
  errorParams: Record<string, string>;
}

/**
 * Check the text that the user typed into a field of the glasses.
 *
 * The glasses read the text when they start, and they stop listening
 * when they cannot read it.  So a text that they cannot use is refused
 * here, before it is written.
 */
export function checkGlassHotkey(spec: string): GlassHotkey {
  const parts = spec
    .split("+")
    .map((part) => part.trim().toLowerCase())
    .filter((part) => part.length > 0);
  if (parts.length === 0) {
    return {
      spec: "",
      error: "a hotkey is needed",
      errorKey: "glass.hotkey.needHotkey",
      errorParams: {},
    };
  }
  return toGlassHotkey(parts);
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
    return {
      spec: "",
      error: `the glasses do not know the key ${token}`,
      errorKey: "glass.hotkey.unknownKey",
      errorParams: { key: token },
    };
  }
  if (keys.length === 0) {
    return {
      spec: "",
      error: "a key is needed beside the modifiers",
      errorKey: "glass.hotkey.needKey",
      errorParams: {},
    };
  }
  // A key without a modifier becomes a hotkey of the whole Windows, and
  // the key never reaches any other program.  The function keys are the
  // only ones that are safe on their own.
  if (
    modifiers.length === 0 &&
    !keys.every((key) => /^f([1-9]|1[0-9]|2[0-4])$/.test(key))
  ) {
    return {
      spec: "",
      error: "a modifier such as ctrl is needed beside the key",
      errorKey: "glass.hotkey.needModifier",
      errorParams: {},
    };
  }
  return {
    spec: [...modifiers, ...keys].join("+"),
    error: "",
    errorKey: "",
    errorParams: {},
  };
}
