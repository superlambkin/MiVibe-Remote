//! The mapping of the buttons and the actions that they run.
//!
//! The mapping comes from the configuration of the keys, the same file
//! that the window writes.  The file is read again when it changes, so a
//! new mapping is used without a restart.

use serde_json::Value;
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::time::SystemTime;

/// One action of a button.
#[derive(Clone, Debug)]
pub enum Action {
    /// A shortcut that is pressed and let go.
    Hotkey(Vec<String>),
    /// One key.
    Key(u16),
    /// A text that is typed.
    Text(String),
    /// A click on the screen.
    Click(i64, i64, String),
    /// The wheel of the mouse.
    MouseWheel(i64),
    /// A program that is started.
    Command(Vec<String>, String),
    /// The profile of the remote changes.
    PresetCycle,
    /// An action that is done at a place of the screen.
    ///
    /// The window of that place is brought to the front first, so the
    /// keys arrive there and not at the window that has the focus.
    Targeted {
        /// The action that is done.
        action: Box<Action>,
        /// The place on the screen.
        x: i64,
        /// The place on the screen.
        y: i64,
        /// The class of the window of the place.
        window_class: String,
        /// The title of the window of the place.
        window_title: String,
        /// The program of the window of the place.
        ///
        /// The title of a window changes, so the program is the way back
        /// when the title is not found any more.
        window_process: String,
    },
}

/// The mapping of every button and the times of the repeats.
#[derive(Clone, Debug, Default)]
pub struct Mapping {
    /// The actions of every button.
    pub buttons: HashMap<String, Vec<Action>>,
    /// The delay before the repeat of the back key.
    pub back_repeat_delay: f64,
    /// The pause between the repeats of the back key.
    pub back_repeat_interval: f64,
    /// The delay before the repeat of the volume keys.
    pub volume_repeat_delay: f64,
    /// The pause between the repeats of the volume keys.
    pub volume_repeat_interval: f64,
    /// When the mapping was read.
    pub stamp: Option<SystemTime>,
}

fn action_from_value(value: &Value) -> Option<Action> {
    let action = plain_action_from_value(value)?;
    // The place of the screen is optional.  When it is there, the place
    // is clicked before the action, so the keys arrive there.
    let x = value.get("target_x").and_then(Value::as_i64);
    let y = value.get("target_y").and_then(Value::as_i64);
    match (x, y) {
        (Some(x), Some(y)) => Some(Action::Targeted {
            action: Box::new(action),
            x,
            y,
            window_class: value
                .get("target_class")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            window_title: value
                .get("target_title")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            window_process: value
                .get("target_process")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
        }),
        _ => Some(action),
    }
}

fn plain_action_from_value(value: &Value) -> Option<Action> {
    let kind = value.get("type").and_then(Value::as_str).unwrap_or("hotkey");
    match kind {
        "hotkey" => {
            let keys: Vec<String> = value
                .get("keys")
                .and_then(Value::as_array)
                .map(|items| {
                    items
                        .iter()
                        .filter_map(|item| item.as_str().map(str::to_string))
                        .collect()
                })
                .unwrap_or_default();
            if keys.is_empty() {
                None
            } else {
                Some(Action::Hotkey(keys))
            }
        }
        "key" => value
            .get("vk")
            .and_then(Value::as_i64)
            .map(|vk| Action::Key(vk as u16)),
        "text" => value
            .get("text")
            .and_then(Value::as_str)
            .map(|text| Action::Text(text.to_string())),
        "click" => {
            let x = value.get("x").and_then(Value::as_i64).unwrap_or(0);
            let y = value.get("y").and_then(Value::as_i64).unwrap_or(0);
            let button = value
                .get("button")
                .and_then(Value::as_str)
                .unwrap_or("left")
                .to_string();
            Some(Action::Click(x, y, button))
        }
        "mouse_wheel" => value
            .get("delta")
            .and_then(Value::as_i64)
            .map(Action::MouseWheel),
        "command" => {
            let args: Vec<String> = value
                .get("args")
                .and_then(Value::as_array)
                .map(|items| {
                    items
                        .iter()
                        .filter_map(|item| item.as_str().map(str::to_string))
                        .collect()
                })
                .unwrap_or_default();
            if args.is_empty() {
                None
            } else {
                let cwd = value
                    .get("cwd")
                    .and_then(Value::as_str)
                    .unwrap_or("")
                    .to_string();
                Some(Action::Command(args, cwd))
            }
        }
        "preset_cycle" => Some(Action::PresetCycle),
        _ => None,
    }
}

fn actions_from_value(value: &Value) -> Vec<Action> {
    match value {
        Value::Array(items) => items.iter().filter_map(action_from_value).collect(),
        Value::Object(_) => action_from_value(value).into_iter().collect(),
        _ => Vec::new(),
    }
}

impl Mapping {
    /// Read the mapping of the configuration file.
    pub fn load(path: &Path) -> Mapping {
        let mut mapping = Mapping::default();
        mapping.read(path);
        mapping
    }

    /// Read the file again, if it changed.
    pub fn refresh(&mut self, path: &Path) -> bool {
        let stamp = std::fs::metadata(path).and_then(|data| data.modified()).ok();
        if stamp == self.stamp {
            return false;
        }
        self.read(path);
        true
    }

    fn read(&mut self, path: &Path) {
        let stamp = std::fs::metadata(path).and_then(|data| data.modified()).ok();
        self.stamp = stamp;
        self.buttons.clear();
        let raw = match std::fs::read_to_string(path) {
            Ok(text) => text,
            Err(_) => return,
        };
        let value: Value = match serde_json::from_str(raw.trim_start_matches('\u{feff}')) {
            Ok(value) => value,
            Err(_) => return,
        };
        if let Some(bindings) = value.get("button_bindings").and_then(Value::as_object) {
            for (button, actions) in bindings {
                let list = actions_from_value(actions);
                if !list.is_empty() {
                    self.buttons.insert(button.clone(), list);
                }
            }
        }
        self.back_repeat_delay = number(&value, "back_repeat_delay", 0.28);
        self.back_repeat_interval = number(&value, "back_repeat_interval", 0.04);
        self.volume_repeat_delay = number(&value, "volume_repeat_delay", 0.40);
        self.volume_repeat_interval = number(&value, "volume_repeat_interval", 0.12);
    }

    /// The actions of a button.
    pub fn actions_of(&self, button: &str) -> &[Action] {
        self.buttons.get(button).map(Vec::as_slice).unwrap_or(&[])
    }

    /// The path of the configuration file.
    pub fn default_path() -> PathBuf {
        let app_data = std::env::var("APPDATA").unwrap_or_default();
        PathBuf::from(app_data)
            .join("MiVibeRemote")
            .join("xiaomi_keys.json")
    }
}

fn number(value: &Value, key: &str, fallback: f64) -> f64 {
    value
        .get(key)
        .and_then(Value::as_f64)
        .unwrap_or(fallback)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;

    fn write_config(text: &str) -> (tempdir::TempDir, PathBuf) {
        let folder = tempdir::TempDir::new();
        let path = folder.path().join("xiaomi_keys.json");
        let mut file = std::fs::File::create(&path).unwrap();
        file.write_all(text.as_bytes()).unwrap();
        (folder, path)
    }

    /// A small helper that removes the folder when it goes.
    mod tempdir {
        use std::path::{Path, PathBuf};

        pub struct TempDir(PathBuf);

        impl TempDir {
            pub fn new() -> TempDir {
                // The tests run in parallel, so every folder needs its own
                // name.
                let stamp = std::time::SystemTime::now()
                    .duration_since(std::time::UNIX_EPOCH)
                    .map(|value| value.as_nanos())
                    .unwrap_or(0);
                let path = std::env::temp_dir().join(format!(
                    "mivibe-tap-test-{}-{}",
                    std::process::id(),
                    stamp
                ));
                std::fs::create_dir_all(&path).unwrap();
                TempDir(path)
            }

            pub fn path(&self) -> &Path {
                &self.0
            }
        }

        impl Drop for TempDir {
            fn drop(&mut self) {
                let _ = std::fs::remove_dir_all(&self.0);
            }
        }
    }

    #[test]
    fn the_actions_of_a_button_are_read() {
        let (folder, path) = write_config(
            r#"{"button_bindings": {"tv": [{"type": "preset_cycle"}],
                "power": [{"type": "command", "args": ["C:\\a.exe"], "cwd": "C:\\"}]}}"#,
        );

        let mapping = Mapping::load(&path);

        assert!(matches!(mapping.actions_of("tv")[0], Action::PresetCycle));
        match &mapping.actions_of("power")[0] {
            Action::Command(args, cwd) => {
                assert_eq!(args, &vec!["C:\\a.exe".to_string()]);
                assert_eq!(cwd, "C:\\");
            }
            other => panic!("unexpected action: {other:?}"),
        }
        drop(folder);
    }

    #[test]
    fn an_action_with_a_place_keeps_it() {
        let (folder, path) = write_config(
            r#"{"button_bindings": {"ok": [{"type": "hotkey", "keys": ["space"],
                "target_x": 1546, "target_y": 1279, "target_class": "Cls",
                "target_title": "Soda", "target_process": "Soda.exe"}]}}"#,
        );

        let mapping = Mapping::load(&path);

        match &mapping.actions_of("ok")[0] {
            Action::Targeted {
                action,
                x,
                y,
                window_class,
                window_title,
                window_process,
            } => {
                assert!(matches!(**action, Action::Hotkey(_)));
                assert_eq!(*x, 1546);
                assert_eq!(*y, 1279);
                assert_eq!(window_class, "Cls");
                assert_eq!(window_title, "Soda");
                assert_eq!(window_process, "Soda.exe");
            }
            other => panic!("unexpected action: {other:?}"),
        }
        drop(folder);
    }

    #[test]
    fn an_action_without_a_place_is_kept_as_it_is() {
        let (folder, path) = write_config(
            r#"{"button_bindings": {"ok": [{"type": "hotkey", "keys": ["space"]}]}}"#,
        );

        let mapping = Mapping::load(&path);

        assert!(matches!(mapping.actions_of("ok")[0], Action::Hotkey(_)));
        drop(folder);
    }

    #[test]
    fn a_shortcut_keeps_its_keys() {
        let (folder, path) = write_config(
            r#"{"button_bindings": {"ok": [{"type": "hotkey", "keys": ["ctrl", "d"]}]}}"#,
        );

        let mapping = Mapping::load(&path);

        match &mapping.actions_of("ok")[0] {
            Action::Hotkey(keys) => assert_eq!(keys, &vec!["ctrl".to_string(), "d".to_string()]),
            other => panic!("unexpected action: {other:?}"),
        }
        drop(folder);
    }

    #[test]
    fn a_broken_file_leaves_the_mapping_empty() {
        let (folder, path) = write_config("{not json");

        let mapping = Mapping::load(&path);

        assert!(mapping.buttons.is_empty());
        drop(folder);
    }
}
