// The tap is started by the bridge, which has no console.  Without this
// the tap opens a window of its own every time it starts.
#![windows_subsystem = "windows"]

//! The HID tap of MiVibeRemote.
//!
//! The Gadget that sits in the remote sends the reports of the buttons
//! over a small socket.  This program receives them, turns the presses
//! into the actions of the mapping and sends the keys to Windows.
//!
//! The Python side keeps the settings, the window and the voice.  This
//! program only does the part that has to be quick.

mod input;
mod keys;
mod mapping;

use mapping::{Action, Mapping};
use std::collections::HashSet;
use std::net::{TcpListener, TcpStream, UdpSocket};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::Arc;
use std::io::Read;
use std::time::{Duration, Instant};

/// The name of the program in the log.
const NAME: &str = "MIVIBE TAP";

/// The settings of the program.
struct Options {
    /// The port that the Gadget connects to.
    port: u16,
    /// The file with the mapping.
    keys: PathBuf,
    /// The address of the window, which shows the keys.
    control: String,
    /// The seconds to wait between the readings of the configuration.
    refresh: u64,
}

fn parse_options() -> Options {
    let mut port: u16 = 30684;
    let mut keys = Mapping::default_path();
    let mut control = "127.0.0.1:31690".to_string();
    let mut refresh: u64 = 2;
    let mut arguments = std::env::args().skip(1);
    while let Some(argument) = arguments.next() {
        let mut value = || arguments.next().unwrap_or_default();
        match argument.as_str() {
            "--port" => {
                port = value().parse().unwrap_or(port);
            }
            "--keys" => {
                let path = value();
                if !path.is_empty() {
                    keys = PathBuf::from(path);
                }
            }
            "--control" => {
                let address = value();
                if !address.is_empty() {
                    control = address;
                }
            }
            "--refresh" => {
                refresh = value().parse().unwrap_or(refresh);
            }
            "--help" | "-h" => {
                println!(
                    "mivibe_tap --port <port> --keys <file> --control <address> [--refresh <seconds>]"
                );
                std::process::exit(0);
            }
            _ => {}
        }
    }
    Options {
        port,
        keys,
        control,
        refresh,
    }
}

/// Say something in the log.
fn log(message: &str) {
    println!("{NAME} {message}");
}

/// Send a message to the window.
fn notify(control: &str, message: &str) {
    if let Ok(socket) = UdpSocket::bind("127.0.0.1:0") {
        let _ = socket.send_to(message.as_bytes(), control);
    }
}

/// The six bytes of the report, taken from the buffer of the system.
fn decode_report(data: &[u8]) -> Option<[u8; 6]> {
    // Verified on RC003: three bytes of HidOverGatt, then the report.
    // Some firmware puts the report ID in the read as well.  The Python
    // path accepts that, so this one does too; otherwise every button
    // of such a remote is dead.
    let payload = if data.len() == 9 && data[..3] == [0x01, 0x00, 0x00] {
        &data[3..9]
    } else if data.len() == 10 && data[..3] == [0x01, 0x00, 0x00] && data[3] == 0x01 {
        &data[4..10]
    } else if data.len() == 7 && data[0] == 0x01 {
        &data[1..7]
    } else {
        return None;
    };
    let mut out = [0u8; 6];
    out.copy_from_slice(payload);
    Some(out)
}

/// The usages of the report.
fn payload_usages(payload: &[u8; 6]) -> HashSet<u16> {
    let mut usages = HashSet::new();
    for index in (0..6).step_by(2) {
        let usage = u16::from_le_bytes([payload[index], payload[index + 1]]);
        if usage != 0 {
            usages.insert(usage);
        }
    }
    usages
}

/// Run the actions of a button.
fn run_actions(control: &str, actions: &[Action]) {
    for action in actions {
        let result = run_one_action(control, action);
        match result {
            Ok(()) => log(&format!("action done: {action:?}")),
            Err(exc) => log(&format!("action failed: {exc}")),
        }
    }
}

/// Whether the place itself is clicked when the window is not known.
///
/// A click is the place itself, so it must not be done twice.
fn the_place_is_clicked(action: &Action) -> bool {
    !matches!(action, Action::Click(..))
}

/// Run one action.
fn run_one_action(control: &str, action: &Action) -> Result<(), String> {
    match action {
            Action::Hotkey(tokens) => keys::resolve_hotkey(tokens)
                .map(|vks| input::send_hotkey(&vks, 70))
                .unwrap_or_else(|| Err("the shortcut is empty".to_string())),
            Action::Key(vk) => input::send_vk(*vk, false).and_then(|_| input::send_vk(*vk, true)),
            Action::Text(text) => input::send_text(text),
            Action::Click(x, y, button) => input::send_click(*x as i32, *y as i32, button),
            Action::MouseWheel(delta) => input::send_mouse_wheel(*delta as i32),
            Action::Command(arguments, cwd) => input::send_command(arguments, Some(cwd.as_str())),
            Action::PresetCycle => {
                // The window owns the profiles, so it does the switch.
                notify(control, "SHOW:preset");
                Ok(())
            }
        Action::Targeted {
            action,
            x,
            y,
            window_class,
            window_title,
            window_process,
        } => {
            // The window of the place is brought to the front, so the keys
            // arrive there and not at the window that has the focus.
            if !input::activate_window(window_class, window_title, window_process) {
                // The window is not known, so the place itself is clicked.
                // A click is the place itself, so it is not done twice.
                if the_place_is_clicked(action) {
                    input::send_click(*x as i32, *y as i32, "left")?;
                }
            }
            std::thread::sleep(std::time::Duration::from_millis(250));
            run_one_action(control, action)
        }
    }
}

/// Whether the actions turn the wheel of the mouse.
fn is_wheel_action(actions: &[Action]) -> bool {
    actions
        .iter()
        .any(|action| matches!(action, Action::MouseWheel(_)))
}

/// The state of the repeats.
struct Repeats {
    /// The generation of the back key, so an old thread stops.
    back: AtomicU64,
    /// The generation of the volume keys.
    volume: AtomicU64,
    /// The generation of the wheel mapping.
    mapping: AtomicU64,
}

impl Repeats {
    fn new() -> Repeats {
        Repeats {
            back: AtomicU64::new(0),
            volume: AtomicU64::new(0),
            mapping: AtomicU64::new(0),
        }
    }

    fn cancel_back(&self) {
        self.back.fetch_add(1, Ordering::SeqCst);
    }

    fn cancel_volume(&self) {
        self.volume.fetch_add(1, Ordering::SeqCst);
    }

    fn cancel_mapping(&self) {
        self.mapping.fetch_add(1, Ordering::SeqCst);
    }
}

/// The state that the threads of the repeats share.
struct Shared {
    /// The mapping that the threads use.
    mapping: Arc<std::sync::Mutex<Mapping>>,
    /// The buttons that are held down.
    active: Arc<std::sync::Mutex<HashSet<u16>>>,
    /// The generations of the repeats.
    repeats: Arc<Repeats>,
    /// Whether the program should stop.
    running: Arc<AtomicBool>,
}

/// Repeat the action of a button while it is held down.
fn start_repeat(
    shared: Arc<Shared>,
    control: String,
    button: String,
    usage: u16,
    delay: f64,
    interval: f64,
    generation: u64,
    family: &'static str,
) {
    std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis((delay.max(0.0) * 1000.0) as u64));
        loop {
            if !shared.running.load(Ordering::SeqCst) {
                return;
            }
            let current = match family {
                "back" => shared.repeats.back.load(Ordering::SeqCst),
                "volume" => shared.repeats.volume.load(Ordering::SeqCst),
                _ => shared.repeats.mapping.load(Ordering::SeqCst),
            };
            if current != generation {
                return;
            }
            let held = shared
                .active
                .lock()
                .map(|active| active.contains(&usage))
                .unwrap_or(false);
            if !held {
                return;
            }
            let actions = {
                let mapping = shared.mapping.lock().unwrap();
                mapping.actions_of(&button).to_vec()
            };
            if !actions.is_empty() {
                run_actions(&control, &actions);
            }
            std::thread::sleep(Duration::from_millis((interval.max(0.01) * 1000.0) as u64));
        }
    });
}

/// Handle the messages of the Gadget.
fn handle_stream(
    stream: &mut TcpStream,
    shared: &Arc<Shared>,
    control: &str,
) {
    let mut buffer: Vec<u8> = Vec::new();
    let mut chunk = [0u8; 4096];
    loop {
        let read = match stream.read(&mut chunk) {
            Ok(0) => return,
            Ok(count) => count,
            Err(ref exc) if exc.kind() == std::io::ErrorKind::WouldBlock => continue,
            Err(ref exc) if exc.kind() == std::io::ErrorKind::TimedOut => continue,
            Err(_) => return,
        };
        buffer.extend_from_slice(&chunk[..read]);
        while let Some(position) = buffer.iter().position(|byte| *byte == b'\n') {
            let line: Vec<u8> = buffer.drain(..=position).collect();
            let text = String::from_utf8_lossy(&line[..line.len() - 1]);
            handle_message(&text, shared, control);
        }
    }
}

/// Turn one message of the Gadget into the actions.
fn handle_message(text: &str, shared: &Arc<Shared>, control: &str) {
    let value: serde_json::Value = match serde_json::from_str(text.trim()) {
        Ok(value) => value,
        Err(_) => return,
    };
    let kind = value.get("kind").and_then(|item| item.as_str()).unwrap_or("");
    if kind == "gatt_read" {
        let raw = value.get("raw").and_then(|item| item.as_str()).unwrap_or("");
        let data = match decode_hex(raw) {
            Some(data) => data,
            None => return,
        };
        let payload = match decode_report(&data) {
            Some(payload) => payload,
            None => return,
        };
        let usages = payload_usages(&payload);
        let mut previous = shared.active.lock().unwrap();
        let pressed: Vec<u16> = usages.difference(&previous).copied().collect();
        let released: Vec<u16> = previous.difference(&usages).copied().collect();
        *previous = usages;
        drop(previous);
        handle_edges(shared, control, &pressed, &released);
    }
}

/// The bytes of a hexadecimal text.
fn decode_hex(text: &str) -> Option<Vec<u8>> {
    let text = text.trim();
    if text.len() % 2 != 0 {
        return None;
    }
    let mut data = Vec::with_capacity(text.len() / 2);
    let bytes = text.as_bytes();
    for index in (0..bytes.len()).step_by(2) {
        let part = std::str::from_utf8(&bytes[index..index + 2]).ok()?;
        data.push(u8::from_str_radix(part, 16).ok()?);
    }
    Some(data)
}

/// Run the actions of the buttons that were pressed and let go.
fn handle_edges(shared: &Arc<Shared>, control: &str, pressed: &[u16], released: &[u16]) {
    for usage in pressed {
        let name = match keys::usage_name(*usage) {
            Some(name) => name,
            None => continue,
        };
        let (actions, back_delay, back_interval, volume_delay, volume_interval) = {
            let mapping = shared.mapping.lock().unwrap();
            (
                mapping.actions_of(name).to_vec(),
                mapping.back_repeat_delay,
                mapping.back_repeat_interval,
                mapping.volume_repeat_delay,
                mapping.volume_repeat_interval,
            )
        };
        if actions.is_empty() {
            log(&format!("key={name} usage=0x{usage:04X} mapped=false"));
            continue;
        }
        log(&format!("key={name} usage=0x{usage:04X} mapped=true"));
        let wheel = is_wheel_action(&actions);
        let control_for_action = control.to_string();
        let name_for_action = name.to_string();
        std::thread::spawn(move || {
            run_actions(&control_for_action, &actions);
        });
        // The keys that repeat while they are held down.
        if *usage == 0xF1 {
            let generation = shared.repeats.back.fetch_add(1, Ordering::SeqCst) + 1;
            start_repeat(
                Arc::clone(shared),
                control.to_string(),
                name_for_action.clone(),
                *usage,
                back_delay,
                back_interval,
                generation,
                "back",
            );
        } else if *usage == 0x80 || *usage == 0x81 {
            let generation = shared.repeats.volume.fetch_add(1, Ordering::SeqCst) + 1;
            start_repeat(
                Arc::clone(shared),
                control.to_string(),
                name_for_action.clone(),
                *usage,
                volume_delay,
                volume_interval,
                generation,
                "volume",
            );
        } else if wheel {
            let generation = shared.repeats.mapping.fetch_add(1, Ordering::SeqCst) + 1;
            start_repeat(
                Arc::clone(shared),
                control.to_string(),
                name_for_action.clone(),
                *usage,
                back_delay,
                back_interval,
                generation,
                "mapping",
            );
        }
        notify(control, &format!("KEY:{name}:0x{usage:04X}"));
    }
    for usage in released {
        let name = match keys::usage_name(*usage) {
            Some(name) => name,
            None => continue,
        };
        log(&format!("key={name} usage=0x{usage:04X} released"));
        if *usage == 0xF1 {
            shared.repeats.cancel_back();
        } else if *usage == 0x80 || *usage == 0x81 {
            shared.repeats.cancel_volume();
        } else {
            shared.repeats.cancel_mapping();
        }
    }
}

fn main() {
    let options = parse_options();
    let awareness = input::set_dpi_awareness();
    log(&format!(
        "start port={} keys={} control={} awareness={}",
        options.port,
        options.keys.display(),
        options.control,
        awareness
    ));

    let listener = match TcpListener::bind(("127.0.0.1", options.port)) {
        Ok(listener) => listener,
        Err(exc) => {
            log(&format!("the port {} could not be opened: {exc}", options.port));
            std::process::exit(1);
        }
    };
    if let Err(exc) = listener.set_nonblocking(true) {
        log(&format!("the socket could not be set: {exc}"));
        std::process::exit(1);
    }

    let shared = Arc::new(Shared {
        mapping: Arc::new(std::sync::Mutex::new(Mapping::load(&options.keys))),
        active: Arc::new(std::sync::Mutex::new(HashSet::new())),
        repeats: Arc::new(Repeats::new()),
        running: Arc::new(AtomicBool::new(true)),
    });

    serve(
        listener,
        shared,
        &options.control,
        &options.keys,
        options.refresh,
    );
}

/// Serve the socket of the tap until the program ends.
///
/// The client of the Gadget stays connected, so its reading runs in a
/// thread of its own.  Otherwise the loop below would never come back
/// and the mapping would never be read again, so a change of the
/// profile would not reach the keys.
fn serve(
    listener: TcpListener,
    shared: Arc<Shared>,
    control: &str,
    keys: &Path,
    refresh_seconds: u64,
) {
    // The socket does not wait, so the loop comes back for the reading
    // of the mapping even when no client is there.
    let _ = listener.set_nonblocking(true);
    let mut last_refresh = Instant::now();
    loop {
        match listener.accept() {
            Ok((mut stream, _address)) => {
                let _ = stream.set_read_timeout(Some(Duration::from_millis(500)));
                let _ = stream.set_nonblocking(false);
                let shared = Arc::clone(&shared);
                let control = control.to_string();
                std::thread::spawn(move || {
                    handle_stream(&mut stream, &shared, &control);
                });
            }
            Err(ref exc) if exc.kind() == std::io::ErrorKind::WouldBlock => {
                // Without a client the loop waits, so it does not use the
                // processor for nothing.
                std::thread::sleep(Duration::from_millis(20));
            }
            Err(exc) => {
                log(&format!("the socket failed: {exc}"));
                std::thread::sleep(Duration::from_millis(200));
            }
        }
        if last_refresh.elapsed() >= Duration::from_secs(refresh_seconds) {
            last_refresh = Instant::now();
            let mut mapping = shared.mapping.lock().unwrap();
            if mapping.refresh(keys) {
                log("the mapping was read again");
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A click is the place itself, so it is not clicked twice.
    #[test]
    fn a_click_is_not_clicked_twice() {
        let click = Action::Click(2835, 700, "right".to_string());

        assert!(!the_place_is_clicked(&click));
    }

    /// The other actions need the place, so it is clicked for them.
    #[test]
    fn the_other_actions_need_the_place() {
        let hotkey = Action::Hotkey(vec!["space".to_string()]);

        assert!(the_place_is_clicked(&hotkey));
    }

    #[test]
    fn the_report_of_the_remote_is_decoded() {
        let data = vec![0x01, 0x00, 0x00, 0x66, 0x00, 0x00, 0x00, 0x00, 0x00];

        let payload = decode_report(&data).unwrap();

        assert_eq!(payload, [0x66, 0x00, 0x00, 0x00, 0x00, 0x00]);
        let usages = payload_usages(&payload);
        assert!(usages.contains(&0x66));
        assert!(!usages.contains(&0x0000));
    }

    /// The mapping is read again while the client stays connected.
    ///
    /// The client of the Gadget stays connected for hours, so the
    /// reading of it runs in a thread of its own.  Otherwise the loop
    /// of the server would never come back and the mapping would never
    /// be read again, so a change of the profile would not reach the
    /// keys.
    #[test]
    fn the_mapping_is_read_again_while_the_client_stays_connected() {
        use std::io::Write;

        let folder = std::env::temp_dir().join(format!(
            "mivibe-tap-test-{}",
            std::process::id()
        ));
        std::fs::create_dir_all(&folder).unwrap();
        let keys = folder.join("xiaomi_keys.json");
        std::fs::write(
            &keys,
            r#"{"button_bindings": {"power": [{"type": "hotkey", "keys": ["a"]}]}}"#,
        )
        .unwrap();

        let listener = TcpListener::bind(("127.0.0.1", 0)).unwrap();
        let port = listener.local_addr().unwrap().port();
        let shared = Arc::new(Shared {
            mapping: Arc::new(std::sync::Mutex::new(Mapping::load(&keys))),
            active: Arc::new(std::sync::Mutex::new(HashSet::new())),
            repeats: Arc::new(Repeats::new()),
            running: Arc::new(AtomicBool::new(true)),
        });
        let server = {
            let shared = Arc::clone(&shared);
            let keys = keys.clone();
            std::thread::spawn(move || {
                serve(listener, shared, "127.0.0.1:1", &keys, 0);
            })
        };

        // The client stays connected, as the Gadget does.
        let mut client = std::net::TcpStream::connect(("127.0.0.1", port)).unwrap();
        let message = "{\"kind\":\"gatt_read\",\"raw\":\"000000660000000000\"}\n";
        client.write_all(message.as_bytes()).unwrap();
        client.flush().unwrap();

        // The file changes, as it does when the profile changes.
        std::fs::write(
            &keys,
            r#"{"button_bindings": {"power": [{"type": "hotkey", "keys": ["b"]}]}}"#,
        )
        .unwrap();
        std::thread::sleep(Duration::from_millis(300));

        let mapping = shared.mapping.lock().unwrap();
        let actions = mapping.actions_of("power");
        assert_eq!(actions.len(), 1);
        match &actions[0] {
            Action::Hotkey(keys) => assert_eq!(keys, &vec!["b".to_string()]),
            other => panic!("unexpected action: {other:?}"),
        }
        drop(mapping);
        let _ = server;
        let _ = std::fs::remove_dir_all(&folder);
    }

    #[test]
    fn a_report_with_the_id_included_is_also_decoded() {
        // Some firmware puts the report ID in the read.  The Python path
        // accepts that, so this one does too.
        let data = vec![0x01, 0x00, 0x00, 0x01, 0x66, 0x00, 0x00, 0x00, 0x00, 0x00];
        let payload = decode_report(&data).unwrap();
        assert_eq!(payload, [0x66, 0x00, 0x00, 0x00, 0x00, 0x00]);

        let short = vec![0x01, 0x66, 0x00, 0x00, 0x00, 0x00, 0x00];
        let payload = decode_report(&short).unwrap();
        assert_eq!(payload, [0x66, 0x00, 0x00, 0x00, 0x00, 0x00]);
    }

    #[test]
    fn a_wrong_report_is_refused() {
        assert!(decode_report(&[0x02, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]).is_none());
        assert!(decode_report(&[0x01, 0x00]).is_none());
    }

    #[test]
    fn the_bytes_of_a_text_are_read() {
        assert_eq!(decode_hex("6600"), Some(vec![0x66, 0x00]));
        assert_eq!(decode_hex("6"), None);
        assert_eq!(decode_hex("zz"), None);
    }
}
