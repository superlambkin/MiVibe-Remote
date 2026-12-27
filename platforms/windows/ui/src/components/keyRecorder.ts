/**
 * Turn the keys of a physical keyboard into the tokens the Python side
 * understands, so a shortcut can be recorded instead of typed.
 *
 * The vocabulary matches xiaomi_config.HOTKEY_VK and the left and right
 * modifiers stay apart, because the injection uses the scan code of the
 * side that was really pressed.
 */

const MODIFIER_TOKENS: Record<string, string> = {
  ControlLeft: "leftctrl",
  ControlRight: "rightctrl",
  ShiftLeft: "leftshift",
  ShiftRight: "rightshift",
  AltLeft: "leftalt",
  AltRight: "rightalt",
  MetaLeft: "leftwin",
  MetaRight: "rightwin",
};

const MAIN_TOKENS: Record<string, string> = {
  ArrowLeft: "left",
  ArrowRight: "right",
  ArrowUp: "up",
  ArrowDown: "down",
  Enter: "enter",
  NumpadEnter: "enter",
  Escape: "esc",
  Space: "space",
  Backspace: "backspace",
  Tab: "tab",
  Delete: "delete",
  Insert: "insert",
  Home: "home",
  End: "end",
  PageUp: "pageup",
  PageDown: "pagedown",
  PrintScreen: "printscreen",
  Pause: "pause",
  CapsLock: "capslock",
  ContextMenu: "apps",
  AudioVolumeUp: "volume_up",
  AudioVolumeDown: "volume_down",
  AudioVolumeMute: "volume_mute",
  MediaPlayPause: "media_play_pause",
  MediaStop: "media_stop",
  MediaTrackNext: "media_next",
  MediaTrackPrevious: "media_prev",
};

const LABELS: Record<string, string> = {
  leftctrl: "Left Ctrl",
  rightctrl: "Right Ctrl",
  leftshift: "Left Shift",
  rightshift: "Right Shift",
  leftalt: "Left Alt",
  rightalt: "Right Alt",
  leftwin: "Left Win",
  rightwin: "Right Win",
  enter: "Enter",
  esc: "Esc",
  space: "Space",
  backspace: "Backspace",
  tab: "Tab",
  delete: "Delete",
  insert: "Insert",
  home: "Home",
  end: "End",
  pageup: "Page Up",
  pagedown: "Page Down",
  printscreen: "Print Screen",
  pause: "Pause",
  capslock: "Caps Lock",
  apps: "Menu",
  left: "Left",
  right: "Right",
  up: "Up",
  down: "Down",
  volume_up: "Volume +",
  volume_down: "Volume -",
  volume_mute: "Mute",
  media_play_pause: "Play / Pause",
  media_stop: "Stop",
  media_next: "Next",
  media_prev: "Previous",
};

/** The codes that only modify the key that follows. */
export const MODIFIER_CODES = Object.keys(MODIFIER_TOKENS);

/**
 * Build the token list of a key press.
 *
 * The modifiers come first and the main key last.  A combination without a
 * main key carries no meaning and is rejected.
 */
export function keyTokensFromCode(codes: string[]): string[] {
  const modifiers: string[] = [];
  let main: string | null = null;

  for (const code of codes) {
    const modifier = MODIFIER_TOKENS[code];
    if (modifier) {
      if (!modifiers.includes(modifier)) modifiers.push(modifier);
      continue;
    }
    const token = MAIN_TOKENS[code];
    if (token) {
      if (!main) main = token;
      continue;
    }
    if (code.startsWith("Key")) {
      const letter = code.slice(3).toLowerCase();
      if (/^[a-z]$/.test(letter) && !main) main = letter;
      continue;
    }
    if (code.startsWith("Digit")) {
      const digit = code.slice(5);
      if (/^[0-9]$/.test(digit) && !main) main = digit;
      continue;
    }
    if (code.startsWith("Numpad") && /^[0-9]$/.test(code.slice(6)) && !main) {
      main = code.slice(6);
      continue;
    }
    if (/^F\d{1,2}$/.test(code) && !main) {
      main = code.toLowerCase();
    }
  }

  if (!main) return [];
  return [...modifiers, main];
}

/** Show a token list the way the settings window does. */
export function describeTokens(tokens: string[]): string {
  return tokens
    .map((token) => {
      const label = LABELS[token];
      if (label) return label;
      if (token.length === 1) return token.toUpperCase();
      return token.charAt(0).toUpperCase() + token.slice(1);
    })
    .join(" + ");
}
