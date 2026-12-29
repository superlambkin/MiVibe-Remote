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

/// The window is made as big as the screen, with the taskbar still there.
const SW_MAXIMIZE: i32 = 3;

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

/// One process of the list of the system.
#[repr(C)]
struct ProcessEntry {
    dw_size: u32,
    cnt_usage: u32,
    process_id: u32,
    default_heap_id: usize,
    module_id: u32,
    cnt_threads: u32,
    parent_process_id: u32,
    pri_class_base: i32,
    dw_flags: u32,
    exe_file: [u16; 260],
}

/// The function that the system calls for every window.
type WindowCallback = extern "system" fn(isize, isize) -> i32;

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
    fn GetWindowThreadProcessId(handle: isize, process: *mut u32) -> u32;
    fn IsWindowVisible(handle: isize) -> i32;
    fn GetCurrentThreadId() -> u32;
    fn AttachThreadInput(from: u32, to: u32, attach: i32) -> i32;
    fn BringWindowToTop(handle: isize) -> i32;
    fn CreateToolhelp32Snapshot(flags: u32, process: u32) -> isize;
    fn Process32FirstW(snapshot: isize, entry: *mut ProcessEntry) -> i32;
    fn Process32NextW(snapshot: isize, entry: *mut ProcessEntry) -> i32;
    fn CloseHandle(handle: isize) -> i32;
    fn EnumWindows(callback: WindowCallback, extra: isize) -> i32;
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

/// The name of the file of a program, in small letters.
fn file_name_of(program: &str) -> String {
    program
        .rsplit(['\\', '/'])
        .next()
        .unwrap_or(program)
        .to_lowercase()
}

/// The processes of a program that runs.
///
/// A program can have more than one process, and only one of them has
/// the window that the user sees.
fn pids_of_the_program(program: &str) -> Vec<u32> {
    let wanted = file_name_of(program);
    if wanted.is_empty() {
        return Vec::new();
    }
    const TH32CS_SNAPPROCESS: u32 = 0x0000_0002;
    const INVALID_HANDLE_VALUE: isize = -1;
    unsafe {
        let snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snapshot == INVALID_HANDLE_VALUE {
            return Vec::new();
        }
        let mut entry = ProcessEntry {
            dw_size: std::mem::size_of::<ProcessEntry>() as u32,
            cnt_usage: 0,
            process_id: 0,
            default_heap_id: 0,
            module_id: 0,
            cnt_threads: 0,
            parent_process_id: 0,
            pri_class_base: 0,
            dw_flags: 0,
            exe_file: [0; 260],
        };
        let mut found: Vec<u32> = Vec::new();
        if Process32FirstW(snapshot, &mut entry) != 0 {
            loop {
                let mut name = [0u16; 260];
                name.copy_from_slice(&entry.exe_file);
                let current = String::from_utf16_lossy(&name)
                    .trim_end_matches('\0')
                    .to_lowercase();
                if current == wanted {
                    found.push(entry.process_id);
                }
                if Process32NextW(snapshot, &mut entry) == 0 {
                    break;
                }
            }
        }
        CloseHandle(snapshot);
        found
    }
}

/// The window of a program that runs, when it has one that can be seen.
///
/// Every process of the program is looked at, because the window belongs
/// to one of them only.
fn window_of_the_program(program: &str) -> Option<isize> {
    for pid in pids_of_the_program(program) {
        if let Some(window) = window_of_the_process(pid) {
            return Some(window);
        }
    }
    None
}

/// The window of a process, when it has one that can be seen.
fn window_of_the_process(pid: u32) -> Option<isize> {
    extern "system" fn callback(handle: isize, extra: isize) -> i32 {
        let wanted = extra as u32;
        let mut owner = 0u32;
        unsafe {
            GetWindowThreadProcessId(handle, &mut owner);
        }
        if owner == wanted && unsafe { IsWindowVisible(handle) } != 0 {
            // The window is remembered through the address of the found
            // one, which is given back in the extra.
            unsafe {
                FOUND_WINDOW = handle;
            }
            return 0;
        }
        1
    }
    unsafe {
        FOUND_WINDOW = 0;
        EnumWindows(callback, pid as isize);
        if FOUND_WINDOW == 0 {
            None
        } else {
            Some(FOUND_WINDOW)
        }
    }
}

/// The window that the search of the windows found.
static mut FOUND_WINDOW: isize = 0;

/// Bring a window to the front.
///
/// Windows does not let a program in the background take the
/// foreground, so the thread of the window that is in front is borrowed.
fn bring_to_front(handle: isize) {
    unsafe {
        let foreground = GetForegroundWindow();
        let foreground_thread =
            GetWindowThreadProcessId(foreground, std::ptr::null_mut());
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
}

/// Make a window as big as the screen.
///
/// The taskbar stays, so the other programs are still reachable.
fn maximize_window(handle: isize) {
    unsafe {
        ShowWindow(handle, SW_MAXIMIZE);
    }
}

/// The window of a program that starts is made as big as the screen.
///
/// A program needs a moment to show its window, so the window is looked
/// for a while.  The program is only looked at, so nothing is started
/// here.
fn maximize_window_when_it_appears(program: &str) {
    for _ in 0..50 {
        if let Some(window) = window_of_the_program(program) {
            maximize_window(window);
            return;
        }
        std::thread::sleep(std::time::Duration::from_millis(200));
    }
}

/// Start a program, or bring the one that runs to the front.
///
/// A program that runs already is not started again, because a program
/// with two copies of it is confusing.  Only a program that is started
/// on its own is activated, because a program that runs with arguments
/// is a command and not an application.
pub fn send_command(arguments: &[String], cwd: Option<&str>) -> Result<(), String> {
    if arguments.is_empty() {
        return Err("the command has no arguments".to_string());
    }
    if arguments.len() == 1 {
        if let Some(window) = window_of_the_program(&arguments[0]) {
            bring_to_front(window);
            maximize_window(window);
            return Ok(());
        }
    }
    let mut command = std::process::Command::new(&arguments[0]);
    command.args(&arguments[1..]);
    if let Some(folder) = cwd {
        if !folder.is_empty() {
            command.current_dir(folder);
        }
    }
    let program = arguments[0].clone();
    command
        .creation_flags(CREATE_NO_WINDOW)
        .spawn()
        .map(|_| {
            // The window of the program that starts is made as big as the
            // screen too, so the program is the same either way.
            std::thread::spawn(move || maximize_window_when_it_appears(&program));
        })
        .map_err(|exc| format!("the command could not start: {exc}"))
}

#[cfg(test)]
mod tests {
    use super::*;

    extern "system" {
        fn GetClassNameW(handle: isize, name: *mut u16, size: i32) -> i32;
        fn GetWindowTextW(handle: isize, text: *mut u16, size: i32) -> i32;
    }

    /// A program that runs is found by its name.
    #[test]
    fn a_program_that_runs_is_found() {
        // The explorer of Windows is always running.
        let found = pids_of_the_program("explorer.exe");
        assert!(!found.is_empty());
    }

    /// A program that does not run is not found.
    #[test]
    fn a_program_that_does_not_run_is_not_found() {
        assert!(pids_of_the_program("there-is-no-such-program-12345.exe").is_empty());
    }

    /// The window of a program that runs is found.
    ///
    /// A program can have more than one process, and only one of them
    /// has the window that the user sees.
    #[test]
    fn the_window_of_a_program_that_runs_is_found() {
        // The explorer of Windows is always running.
        let found = window_of_the_program("explorer.exe");
        assert!(found.is_some());
    }

    /// A program that does not run has no window.
    #[test]
    fn a_program_that_does_not_run_has_no_window() {
        assert!(window_of_the_program("there-is-no-such-program-12345.exe").is_none());
    }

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

    #[test]
    fn the_events_have_the_size_that_the_system_expects() {
        // The system reads the structure with this size.
        assert_eq!(std::mem::size_of::<Input>(), 40);
    }
}
