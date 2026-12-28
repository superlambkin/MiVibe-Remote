//! The keys of the remote and the names of the virtual keys.
//!
//! The tables are the same as the ones of the Python side, so a mapping
//! that works there works here.

/// The usages of the buttons of the RC003 remote.
pub const DIRECT_USAGES: &[(&str, u16)] = &[
    ("ok", 0x28),
    ("tv", 0x35),
    ("home", 0x4A),
    ("right", 0x4F),
    ("left", 0x50),
    ("down", 0x51),
    ("up", 0x52),
    ("menu", 0x65),
    ("power", 0x66),
    ("volume_mute", 0x7F),
    ("volume_up", 0x80),
    ("volume_down", 0x81),
    ("back", 0xF1),
];

/// The name of the button that a usage belongs to.
pub fn usage_name(usage: u16) -> Option<&'static str> {
    DIRECT_USAGES
        .iter()
        .find(|(_, value)| *value == usage)
        .map(|(name, _)| *name)
}

/// The virtual keys that the names of the shortcuts use.
const VK: &[(&str, u16)] = &[
    ("backspace", 0x08),
    ("tab", 0x09),
    ("enter", 0x0D),
    ("shift", 0x10),
    ("ctrl", 0x11),
    ("alt", 0x12),
    ("leftshift", 0xA0),
    ("rightshift", 0xA1),
    ("leftctrl", 0xA2),
    ("rightctrl", 0xA3),
    ("leftalt", 0xA4),
    ("rightalt", 0xA5),
    ("pause", 0x13),
    ("capslock", 0x14),
    ("esc", 0x1B),
    ("escape", 0x1B),
    ("space", 0x20),
    ("pageup", 0x21),
    ("pagedown", 0x22),
    ("end", 0x23),
    ("home", 0x24),
    ("left", 0x25),
    ("up", 0x26),
    ("right", 0x27),
    ("down", 0x28),
    ("printscreen", 0x2C),
    ("insert", 0x2D),
    ("delete", 0x2E),
    ("win", 0x5B),
    ("lwin", 0x5B),
    ("leftwin", 0x5B),
    ("rwin", 0x5C),
    ("rightwin", 0x5C),
    ("apps", 0x5D),
    ("num0", 0x60),
    ("num1", 0x61),
    ("num2", 0x62),
    ("num3", 0x63),
    ("num4", 0x64),
    ("num5", 0x65),
    ("num6", 0x66),
    ("num7", 0x67),
    ("num8", 0x68),
    ("num9", 0x69),
    ("multiply", 0x6A),
    ("add", 0x6B),
    ("subtract", 0x6D),
    ("decimal", 0x6E),
    ("divide", 0x6F),
    ("minus", 0xBD),
    ("-", 0xBD),
    ("plus", 0xBB),
    ("=", 0xBB),
    (";", 0xBA),
    (",", 0xBC),
    (".", 0xBE),
    ("/", 0xBF),
    ("`", 0xC0),
    ("[", 0xDB),
    ("\\", 0xDC),
    ("]", 0xDD),
    ("'", 0xDE),
    ("volume_mute", 0xAD),
    ("volume_down", 0xAE),
    ("volume_up", 0xAF),
    ("media_next", 0xB0),
    ("media_prev", 0xB1),
    ("media_stop", 0xB2),
    ("media_play_pause", 0xB3),
];

/// The keys that the system needs with the extended flag.
const EXTENDED_VKS: &[u16] = &[
    0x21, // page up
    0x22, // page down
    0x23, // end
    0x24, // home
    0x25, // left
    0x26, // up
    0x27, // right
    0x28, // down
    0x2C, // print screen
    0x2D, // insert
    0x2E, // delete
    0x5B, // left win
    0x5C, // right win
    0x5D, // apps
    0xA3, // right ctrl
    0xA5, // right alt
];

/// The virtual key that a name of a shortcut means.
pub fn resolve_vk(name: &str) -> Option<u16> {
    let key = name.trim().to_ascii_lowercase();
    if let Some(hex) = key.strip_prefix("vk_") {
        return u16::from_str_radix(hex, 16).ok();
    }
    if let Some((_, value)) = VK.iter().find(|(label, _)| *label == key) {
        return Some(*value);
    }
    if let Some((_, value)) = VK.iter().find(|(label, _)| *label == key.as_str()) {
        return Some(*value);
    }
    // A single letter or a digit.
    let mut chars = key.chars();
    if let (Some(only), None) = (chars.next(), chars.next()) {
        if only.is_ascii_alphabetic() {
            return Some(only.to_ascii_uppercase() as u16);
        }
        if only.is_ascii_digit() {
            return Some(only as u16);
        }
    }
    // The function keys.
    if let Some(number) = key.strip_prefix('f') {
        if let Ok(index) = number.parse::<u16>() {
            if (1..=24).contains(&index) {
                return Some(0x70 + index - 1);
            }
        }
    }
    None
}

/// The virtual keys of a shortcut, in the order they are pressed.
pub fn resolve_hotkey(tokens: &[String]) -> Option<Vec<u16>> {
    let mut result: Vec<u16> = Vec::new();
    for token in tokens {
        let value = resolve_vk(token)?;
        if !result.contains(&value) {
            result.push(value);
        }
    }
    if result.is_empty() {
        None
    } else {
        Some(result)
    }
}

/// Whether the virtual key needs the extended flag.
pub fn is_extended(vk: u16) -> bool {
    EXTENDED_VKS.contains(&vk)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_names_of_the_buttons_are_known() {
        assert_eq!(usage_name(0x35), Some("tv"));
        assert_eq!(usage_name(0xF1), Some("back"));
        assert_eq!(usage_name(0x0001), None);
    }

    #[test]
    fn the_names_of_the_shortcuts_are_known() {
        assert_eq!(resolve_vk("rightalt"), Some(0xA5));
        assert_eq!(resolve_vk("esc"), Some(0x1B));
        assert_eq!(resolve_vk("a"), Some(0x41));
        assert_eq!(resolve_vk("f5"), Some(0x74));
        assert_eq!(resolve_vk("vk_5b"), Some(0x5B));
        assert_eq!(resolve_vk("nothing"), None);
    }

    #[test]
    fn a_shortcut_keeps_its_order() {
        let keys = resolve_hotkey(&["ctrl".to_string(), "d".to_string()]).unwrap();

        assert_eq!(keys, vec![0x11, 0x44]);
    }
}
