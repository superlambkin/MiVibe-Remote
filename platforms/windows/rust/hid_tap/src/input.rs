//! The Windows input, the same events that the Python side sends.
//!
//! The keys go out as scan codes, so the left and the right side of the
//! keyboard stay apart, and the text goes out as unicode.

use crate::keys::is_extended;
use std::os::windows::process::CommandExt;

const INPUT_MOUSE: u32 = 0;
const INPUT_KEYBOARD: u32 = 1;

const KEYEVENTF_EXTENDEDKEY: u32 = 0x0001;
const KEYEVENTF_KEYUP: u32 = 0x0002;
const KEYEVENTF_UNICODE: u32 = 0x0004;

const MOUSEEVENTF_LEFTDOWN: u32 = 0x0002;
const MOUSEEVENTF_LEFTUP: u32 = 0x0004;
const MOUSEEVENTF_RIGHTDOWN: u32 = 0x0008;
const MOUSEEVENTF_RIGHTUP: u32 = 0x0010;
const MOUSEEVENTF_WHEEL: u32 = 0x0800;

const MAPVK_VK_TO_VSC: u32 = 0;

const CREATE_NO_WINDOW: u32 = 0x0800_0000;

#[repr(C)]
#[derive(Clone, Copy)]
struct KeyboardInput {
    virtual_key: u16,
    scan_code: u16,
    flags: u32,
    time: u32,
    extra_info: usize,
}

#[repr(C)]
#[derive(Clone, Copy)]
struct MouseInput {
    dx: i32,
    dy: i32,
    mouse_data: u32,
    flags: u32,
    time: u32,
    extra_info: usize,
}

#[repr(C)]
#[derive(Clone, Copy)]
union InputUnion {
    keyboard: KeyboardInput,
    mouse: MouseInput,
}

#[repr(C)]
#[derive(Clone, Copy)]
struct Input {
    kind: u32,
    payload: InputUnion,
}

#[link(name = "user32")]
extern "system" {
    fn SendInput(count: u32, inputs: *const Input, size: i32) -> u32;
    fn MapVirtualKeyW(code: u32, map_type: u32) -> u32;
    fn SetCursorPos(x: i32, y: i32) -> i32;
    fn SetProcessDpiAwarenessContext(value: isize) -> i32;
    fn FindWindowW(class_name: *const u16, title: *const u16) -> isize;
    fn GetForegroundWindow() -> isize;
    fn GetClassNameW(handle: isize, name: *mut u16, size: i32) -> i32;
    fn GetWindowTextW(handle: isize, text: *mut u16, size: i32) -> i32;
    fn GetWindowThreadProcessId(handle: isize, process: *mut u32) -> u32;
    fn GetCurrentThreadId() -> u32;
    fn AttachThreadInput(from: u32, to: u32, attach: i32) -> i32;
    fn BringWindowToTop(handle: isize) -> i32;
    fn ShowWindow(handle: isize, command: i32) -> i32;
    fn SetForegroundWindow(handle: isize) -> i32;
}

/// Bring the window of that class and title to the front.
///
/// The keys go out to the window that has the focus, so the window the
/// user wants has to be in front before they are sent.
pub fn activate_window(window_class: &str, window_title: &str) -> bool {
    if window_class.is_empty() && window_title.is_empty() {
        return false;
    }
    let class_name: Vec<u16> = window_class.encode_utf16().chain(Some(0)).collect();
    let title: Vec<u16> = window_title.encode_utf16().chain(Some(0)).collect();
    unsafe {
        let handle = FindWindowW(
            if class_name.is_empty() {
                std::ptr::null()
            } else {
                class_name.as_ptr()
            },
            if title.is_empty() {
                std::ptr::null()
            } else {
                title.as_ptr()
            },
        );
        if handle == 0 {
            return false;
        }
        // Windows does not let a program in the background take the
        // foreground.  Borrowing the thread of the window that is in
        // front makes it possible.
        let foreground = GetForegroundWindow();
        let foreground_thread = GetWindowThreadProcessId(foreground, std::ptr::null_mut());
        let own_thread = GetCurrentThreadId();
        let borrowed = foreground_thread != 0 && foreground_thread != own_thread;
        if borrowed {
            AttachThreadInput(own_thread, foreground_thread, 1);
        }
        ShowWindow(handle, 9); // SW_RESTORE
        SetForegroundWindow(handle);
        BringWindowToTop(handle);
        if borrowed {
            AttachThreadInput(own_thread, foreground_thread, 0);
        }
    }
    true
}

/// Tell the system that this program knows the scale of the screen.
///
/// A program that does not know the scale puts the pointer in a scaled
/// up space, so the click would not land where the user pointed.
pub fn set_dpi_awareness() -> &'static str {
    // The context of every monitor with its own scale.
    const PER_MONITOR_AWARE_V2: isize = -4;
    unsafe {
        if SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2) != 0 {
            return "per monitor v2";
        }
    }
    "unaware"
}

/// The error of the last call of the system.
pub fn last_error() -> u32 {
    std::io::Error::last_os_error().raw_os_error().unwrap_or(0) as u32
}

fn keyboard_input(virtual_key: u16, scan_code: u16, flags: u32) -> Input {
    Input {
        kind: INPUT_KEYBOARD,
        payload: InputUnion {
            keyboard: KeyboardInput {
                virtual_key,
                scan_code,
                flags,
                time: 0,
                extra_info: 0,
            },
        },
    }
}

fn mouse_input(flags: u32, data: u32) -> Input {
    Input {
        kind: INPUT_MOUSE,
        payload: InputUnion {
            mouse: MouseInput {
                dx: 0,
                dy: 0,
                mouse_data: data,
                flags,
                time: 0,
                extra_info: 0,
            },
        },
    }
}

fn send(inputs: &[Input], what: &str) -> Result<(), String> {
    if inputs.is_empty() {
        return Ok(());
    }
    let sent = unsafe {
        SendInput(
            inputs.len() as u32,
            inputs.as_ptr(),
            std::mem::size_of::<Input>() as i32,
        )
    };
    if sent != inputs.len() as u32 {
        return Err(format!(
            "{} failed; winerr={}",
            what,
            last_error()
        ));
    }
    Ok(())
}

/// Send one key as a virtual key event.
pub fn send_vk(vk: u16, key_up: bool) -> Result<(), String> {
    let scan = unsafe { MapVirtualKeyW(vk as u32, MAPVK_VK_TO_VSC) };
    let mut flags = 0;
    if key_up {
        flags |= KEYEVENTF_KEYUP;
    }
    if is_extended(vk) {
        flags |= KEYEVENTF_EXTENDEDKEY;
    }
    let input = keyboard_input(vk, (scan & 0xFF) as u16, flags);
    send(&[input], "SendInput virtual key")
}

/// Press a shortcut and let it go again.
pub fn send_hotkey(vks: &[u16], hold_ms: u64) -> Result<(), String> {
    let mut inputs: Vec<Input> = Vec::new();
    for vk in vks {
        inputs.push(virtual_key_input(*vk, false)?);
    }
    send(&inputs, "SendInput hotkey")?;
    if hold_ms > 0 {
        std::thread::sleep(std::time::Duration::from_millis(hold_ms.min(1000)));
    }
    let mut inputs: Vec<Input> = Vec::new();
    for vk in vks.iter().rev() {
        inputs.push(virtual_key_input(*vk, true)?);
    }
    send(&inputs, "SendInput hotkey release")
}

fn virtual_key_input(vk: u16, key_up: bool) -> Result<Input, String> {
    let scan = unsafe { MapVirtualKeyW(vk as u32, MAPVK_VK_TO_VSC) };
    let mut flags = 0;
    if key_up {
        flags |= KEYEVENTF_KEYUP;
    }
    if is_extended(vk) {
        flags |= KEYEVENTF_EXTENDEDKEY;
    }
    Ok(keyboard_input(vk, (scan & 0xFF) as u16, flags))
}

/// Type a text, one character after the other.
pub fn send_text(text: &str) -> Result<(), String> {
    let mut inputs: Vec<Input> = Vec::new();
    for character in text.chars() {
        let code = character as u16;
        inputs.push(keyboard_input(0, code, KEYEVENTF_UNICODE));
        inputs.push(keyboard_input(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP));
    }
    send(&inputs, "SendInput unicode")
}

/// Move the pointer to a point of the screen and click it once.
pub fn send_click(x: i32, y: i32, button: &str) -> Result<(), String> {
    let (down, up) = match button.trim().to_ascii_lowercase().as_str() {
        "left" => (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
        "right" => (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
        other => return Err(format!("unknown mouse button: {other}")),
    };
    if unsafe { SetCursorPos(x, y) } == 0 {
        return Err(format!("SetCursorPos failed; winerr={}", last_error()));
    }
    let inputs = [mouse_input(down, 0), mouse_input(up, 0)];
    send(&inputs, "SendInput mouse click")
}

/// Turn the wheel of the mouse.
pub fn send_mouse_wheel(delta: i32) -> Result<(), String> {
    if delta == 0 {
        return Ok(());
    }
    let data = delta as u32;
    let inputs = [mouse_input(MOUSEEVENTF_WHEEL, data)];
    send(&inputs, "SendInput mouse wheel")
}

/// Start a program without a window.
pub fn send_command(arguments: &[String], cwd: Option<&str>) -> Result<(), String> {
    if arguments.is_empty() {
        return Err("the command has no arguments".to_string());
    }
    let mut command = std::process::Command::new(&arguments[0]);
    command.args(&arguments[1..]);
    if let Some(folder) = cwd {
        if !folder.is_empty() {
            command.current_dir(folder);
        }
    }
    command
        .creation_flags(CREATE_NO_WINDOW)
        .spawn()
        .map(|_| ())
        .map_err(|exc| format!("the command could not start: {exc}"))
}

#[cfg(test)]
#[cfg(test)]
mod tests {
    use super::*;

    /// The window that is in front can be found by its class and title.
    #[test]
    fn the_window_in_front_can_be_found_again() {
        unsafe {
            let handle = GetForegroundWindow();
            assert_ne!(handle, 0);
            let mut class_name = [0u16; 256];
            let read = GetClassNameW(handle, class_name.as_mut_ptr(), 256);
            assert!(read > 0);
            let mut title = [0u16; 256];
            let read = GetWindowTextW(handle, title.as_mut_ptr(), 256);
            assert!(read >= 0);
            let class_text: String =
                String::from_utf16_lossy(&class_name[..class_name.iter().position(|c| *c == 0).unwrap_or(256)]);
            let title_text: String =
                String::from_utf16_lossy(&title[..title.iter().position(|c| *c == 0).unwrap_or(256)]);
            assert!(activate_window(&class_text, &title_text));
        }
    }

    use super::*;

    #[test]
    fn the_events_have_the_size_that_the_system_expects() {
        // The system reads the structure with this size.
        assert_eq!(std::mem::size_of::<Input>(), 40);
    }
}
