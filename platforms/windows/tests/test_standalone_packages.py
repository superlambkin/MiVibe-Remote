from __future__ import annotations

from pathlib import Path
import ast
import os
import re
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
SETUP = ROOT / "delivery" / "standalone" / "setup"


class StandalonePackageTests(unittest.TestCase):
    def test_the_rust_tap_has_no_console_window(self) -> None:
        # The tap is started by the bridge, which has no console.  Without
        # the subsystem the tap opens a window of its own every time.
        source = (
            ROOT / "rust" / "hid_tap" / "src" / "main.rs"
        ).read_text(encoding="utf-8")
        self.assertIn('#![windows_subsystem = "windows"]', source)

    def test_the_tap_is_started_without_a_window(self) -> None:
        source = (
            SOURCE / "bridges" / "xiaomi" / "hid_report_tap.py"
        ).read_text(encoding="utf-8")
        self.assertIn("CREATE_NO_WINDOW", source)

    def test_the_netsh_of_the_interfaces_has_no_window(self) -> None:
        source = (
            SOURCE / "standalone" / "network_interfaces.py"
        ).read_text(encoding="utf-8")
        self.assertIn("CREATE_NO_WINDOW", source)

    def test_the_run_script_keeps_no_console_open(self) -> None:
        # The application is a tray app, so the script closes right away
        # and the tray icon is the way to stop it.
        text = (ROOT / "run.bat").read_text(encoding="utf-8", errors="replace")
        self.assertNotIn("pause", text)
        self.assertIn("pythonw", text)

    def test_the_run_script_starts_the_app_from_the_source_folder(self) -> None:
        # The module "standalone" only lives under "source", so the script
        # has to stand there.  Otherwise it ends with "No module named
        # standalone" and the app never starts.
        text = (ROOT / "run.bat").read_text(encoding="utf-8", errors="replace")
        self.assertIn("source", text.lower())
        self.assertIn("-m standalone.web_main", text)

    def test_the_package_carries_the_picture_of_the_application(self) -> None:
        # Without the file, the window keeps the picture of the system
        # and the taskbar shows the old one.
        spec = (SOURCE / "XiaomiRemoteBridge.spec").read_text(encoding="utf-8")
        self.assertIn(
            '(str(app_icon), "bridges/xiaomi/assets")',
            spec,
        )

    def test_the_package_carries_the_five_pictures(self) -> None:
        # Without the pictures, the user cannot pick the icon that is the
        # clearest.
        spec = (SOURCE / "XiaomiRemoteBridge.spec").read_text(encoding="utf-8")
        self.assertIn(
            '(str(icon_candidates), "bridges/xiaomi/assets/icons")',
            spec,
        )
        icons = SOURCE / "bridges" / "xiaomi" / "assets" / "icons"
        self.assertTrue(icons.is_dir(), icons)
        pictures = sorted(icons.glob("*.ico"))
        self.assertEqual(len(pictures), 5, [p.name for p in pictures])

    def test_the_shortcut_of_the_desktop_shows_the_icon_file(self) -> None:
        # The shortcut shows the icon file beside the program, so the
        # picture that the user picked can be written into that file.
        setup = (
            ROOT / "delivery" / "standalone" / "setup" / "StandaloneBridgeSetup.common.iss"
        ).read_text(encoding="utf-8")
        self.assertIn(
            'IconFilename: "{app}\\MiVibeRemote.ico"',
            setup,
        )

    def test_the_icon_file_lies_beside_the_program(self) -> None:
        # The build copies the icon file next to the program, so the
        # shortcut finds it.
        build = (
            ROOT / "delivery" / "build-standalone-packages.ps1"
        ).read_text(encoding="utf-8")
        self.assertIn("MiVibeRemote.ico", build)
        self.assertIn(
            "source\\bridges\\xiaomi\\assets\\MiVibeRemote.ico",
            build,
        )

    def test_xiaomi_owns_a_separate_config_and_runtime_root(self) -> None:
        text = (SOURCE / "standalone" / "xiaomi_main.py").read_text(encoding="utf-8")
        self.assertIn('REMOTE_BRIDGE_XIAOMI_APP_ID", APP_ID', text)
        self.assertIn('REMOTE_BRIDGE_XIAOMI_RUNTIME_ID", APP_ID', text)
        self.assertIn('REMOTE_BRIDGE_XIAOMI_CONTROL_PORT", str(CONTROL_PORT)', text)
        self.assertIn('child_environment["PYTHONUTF8"] = "1"', text)
        self.assertIn('child_environment["PYTHONIOENCODING"] = "utf-8"', text)
        self.assertNotIn("from bridges.t1", text)
        self.assertNotIn("from bridges.hanvon", text)

    def test_xiaomi_host_exposes_and_cleans_up_online_updates(self) -> None:
        text = (SOURCE / "standalone" / "xiaomi_main.py").read_text(encoding="utf-8")
        self.assertIn("WinSparkleUpdater", text)
        self.assertIn('("检查更新", self.check_updates)', text)
        self.assertIn('pystray.MenuItem("检查更新"', text)
        self.assertIn("self.root.after(1500, self._start_updater)", text)
        self.assertIn("self.updater.cleanup()", text)
        self.assertIn("self._request_update_shutdown", text)
        self.assertIn("MainThreadShutdownBridge", text)
        self.assertIn("self._update_shutdown.request_and_wait()", text)
        self.assertIn("self._update_shutdown.dispatch_one(", text)
        self.assertIn("if not for_update:", text)

    def test_xiaomi_host_exposes_environment_check_and_in_app_guide(self) -> None:
        text = (SOURCE / "standalone" / "xiaomi_main.py").read_text(encoding="utf-8")
        self.assertIn("EnvironmentCheckWindow", text)
        self.assertIn('text="环境检查"', text)
        self.assertIn('text="使用教程"', text)
        self.assertIn("def show_guide", text)
        self.assertIn('self.root.geometry("820x540")', text)

    def test_xiaomi_settings_restart_is_confirmed_by_both_windows_hosts(self) -> None:
        settings = (
            SOURCE / "bridges" / "xiaomi" / "xiaomi_settings.py"
        ).read_text(encoding="utf-8")
        standalone = (SOURCE / "standalone" / "xiaomi_main.py").read_text(
            encoding="utf-8"
        )
        legacy_hub = (SOURCE / "remote_bridge_hub.py").read_text(
            encoding="utf-8"
        )

        self.assertIn('"request_id": request_id', settings)
        self.assertIn("client.recvfrom(4096)", settings)
        self.assertIn("settings restart confirmed", standalone)
        # The hub answers the request of the program that restarts a
        # bridge, and it waits for the answer.
        self.assertIn("_answer_the_restart", legacy_hub)
        self.assertIn('_start_control_listener(manager)', legacy_hub)

    def test_xiaomi_settings_window_is_single_instance(self) -> None:
        text = (
            SOURCE / "bridges" / "xiaomi" / "xiaomi_settings.py"
        ).read_text(encoding="utf-8")

        self.assertIn("def claim_settings_instance", text)
        self.assertIn("notify_existing_settings(port)", text)
        self.assertIn('name="xiaomi-settings-single-instance"', text)

    def test_default_build_only_targets_mivibe_remote(self) -> None:
        text = (ROOT / "delivery" / "build-standalone-packages.ps1").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn('[string] $Version = "0.6.6"', text)
        self.assertIn('[string[]] $Product = @("xiaomi")', text)
        self.assertIn('Folder = "MiVibeRemote"', text)
        self.assertIn('Exe = "MiVibeRemote.exe"', text)
        self.assertIn('OutputPrefix = "MiVibeRemoteSetup"', text)
        self.assertIn('Checksum = $checksumPath', text)
        self.assertIn("source declares $declaredVersion", text)
        self.assertIn("$Version = $declaredVersion", text)

    def test_every_part_declares_the_same_version(self) -> None:
        """The window and the application must not tell different versions."""

        def declared(path: str) -> str:
            text = (ROOT / path).read_text(encoding="utf-8")
            match = re.search(r'APP_VERSION = "([^"]+)"', text)
            self.assertIsNotNone(match, path)
            return match.group(1)

        version = declared("source/bridges/xiaomi/xiaomi_config.py")
        for name in (
            "source/standalone/web_main.py",
            "source/standalone/xiaomi_main.py",
        ):
            self.assertEqual(declared(name), version, name)

        window = (ROOT / "ui" / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertIn(f'const FALLBACK_VERSION = "{version}"', window)

    def test_the_build_script_reads_the_version_of_the_entry(self) -> None:
        """The version of the installer comes from the entry of the package."""

        text = (ROOT / "delivery" / "build-standalone-packages.ps1").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn('Entry = "source\\standalone\\web_main.py"', text)
        self.assertNotIn('Entry = "source\\standalone\\xiaomi_main.py"', text)

    def test_xiaomi_settings_has_redistributable_remote_fallback(self) -> None:
        text = (
            SOURCE / "bridges" / "xiaomi" / "xiaomi_settings.py"
        ).read_text(encoding="utf-8")
        self.assertIn("def _draw_remote_silhouette", text)
        self.assertIn("self._draw_remote_silhouette()", text)
        self.assertIn("MiVibe Remote 2", text)
        self.assertIn('fill="#d7d9db"', text)
        self.assertIn('text="MiVibe"', text)
        self.assertNotIn('text="xiaomi"', text)

    def test_xiaomi_settings_scrolls_on_short_windows_and_draws_silver_remote(self) -> None:
        text = (
            SOURCE / "bridges" / "xiaomi" / "xiaomi_settings.py"
        ).read_text(encoding="utf-8")
        self.assertIn('orient="vertical", command=page.yview', text)
        self.assertIn('self.root.bind("<MouseWheel>"', text)
        self.assertNotIn('self.root.minsize(1235, 900)', text)
        self.assertIn('fill="#d7d9db"', text)
        self.assertIn('text="MiVibe"', text)
        self.assertIn('text="MiVibe Remote"', text)
        self.assertIn('"PresetActive.TButton"', text)

    def test_side_specific_hotkeys_have_scan_code_sender(self) -> None:
        text = (SOURCE / "bridges" / "raw_input_bridge.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("KEYEVENTF_SCANCODE = 0x0008", text)
        self.assertIn("def send_scan_code_hotkey", text)
        self.assertIn("KEYBDINPUT(0, scan, flags, 0, 0)", text)

    def test_xiaomi_settings_offer_native_mouse_wheel_actions(self) -> None:
        settings = (
            SOURCE / "bridges" / "xiaomi" / "xiaomi_settings.py"
        ).read_text(encoding="utf-8")
        bridge = (SOURCE / "bridges" / "raw_input_bridge.py").read_text(
            encoding="utf-8"
        )

        self.assertIn('text="滚轮向上"', settings)
        self.assertIn('text="滚轮向下"', settings)
        self.assertIn("def set_selected_to_mouse_wheel", settings)
        self.assertIn("MOUSEEVENTF_WHEEL = 0x0800", bridge)
        self.assertIn("def send_mouse_wheel", bridge)

    def test_xiaomi_voice_shortcut_uses_checked_scan_code_sender(self) -> None:
        text = (
            SOURCE / "bridges" / "xiaomi" / "atvv_live_bridge.py"
        ).read_text(encoding="utf-8")
        voice_shortcut = text.split("class VoiceShortcut:", 1)[1].split(
            "class VoicePcmStats:", 1
        )[0]

        self.assertIn("send_scan_code_vk", voice_shortcut)
        self.assertNotIn("keybd_event", voice_shortcut)

    def test_xiaomi_installer_does_not_change_global_microphone_or_privacy(self) -> None:
        text = (
            SETUP / "configure-xiaomi-audio.ps1"
        ).read_text(encoding="utf-8-sig")
        self.assertNotIn("Set-DefaultCableMicrophone", text)
        self.assertNotIn("CapabilityAccessManager\\ConsentStore\\microphone", text)
        self.assertIn(
            '"System default microphone: preserved when Windows allows restoration"',
            text,
        )
        self.assertIn('"Microphone privacy settings: unchanged"', text)
        self.assertIn("$exitCode = 1", text)
        self.assertIn("exit $exitCode", text)

    def test_xiaomi_voice_driver_uses_vendor_setup_and_does_not_block_app_install(self) -> None:
        text = (SETUP / "configure-xiaomi-audio.ps1").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn('"VBCABLE_Setup_x64.exe"', text)
        self.assertIn("Invoke-OfficialInstaller", text)
        self.assertNotIn("RootDeviceInstaller", text)
        install_body = text.split('"Install" {', 1)[1].split('"Finish" {', 1)[0]
        self.assertNotIn("Invoke-OfficialInstaller", install_body)
        self.assertIn("optional third-party audio driver", install_body)
        self.assertIn("Microsoft Windows Hardware Compatibility Publisher", text)
        self.assertIn("BUREL VINCENT", text)
        self.assertIn("function Get-Sha256", text)
        self.assertNotIn("Get-FileHash", text)
        self.assertIn("[IO.Compression.ZipFile]::ExtractToDirectory", text)
        self.assertNotIn("Expand-Archive", text)
        installer_body = text.split("function Invoke-OfficialInstaller", 1)[1].split(
            "function Wait-VBCable", 1
        )[0]
        self.assertIn("Start-Process -FilePath $setup -Verb RunAs", installer_body)
        self.assertNotIn("-PassThru", installer_body)
        self.assertNotIn("-Wait", installer_body)
        self.assertNotIn("ExitCode", installer_body)
        repair_body = text.split('"Repair" {', 1)[1].split('"Restore" {', 1)[0]
        self.assertIn("Wait-VBCable 180", repair_body)

    @unittest.skipUnless(os.name == "nt", "Authenticode validation requires Windows")
    def test_official_vb_cable_package_has_expected_signers(self) -> None:
        script = SETUP / "configure-xiaomi-audio.ps1"
        powershell = shutil.which("pwsh.exe") or shutil.which("powershell.exe")
        self.assertIsNotNone(powershell)
        powershell_environment = os.environ.copy()
        # Let the selected shell initialize its own module search path instead
        # of inheriting one from the parent GitHub Actions shell.
        powershell_environment.pop("PSModulePath", None)
        completed = subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
                "-Mode",
                "ValidatePackage",
                "-AppPath",
                str(ROOT),
                "-NonInteractive",
            ],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
            env=powershell_environment,
        )
        self.assertEqual(
            completed.returncode,
            0,
            f"stdout={completed.stdout}\nstderr={completed.stderr}",
        )

    def test_xiaomi_package_declares_runtime_winrt_projections(self) -> None:
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        spec = (SOURCE / "XiaomiRemoteBridge.spec").read_text(encoding="utf-8")
        build = (ROOT / "delivery" / "build-standalone-packages.ps1").read_text(
            encoding="utf-8-sig"
        )
        for projection in (
            "winrt-Windows.Foundation>=10.0.28000",
            "winrt-Windows.Foundation.Collections>=10.0.28000",
        ):
            self.assertIn(projection, requirements)
        for module in (
            "winrt.windows.foundation",
            "winrt.windows.foundation.collections",
        ):
            self.assertIn(module, spec)
            self.assertIn(module, build)

    def test_xiaomi_package_pins_winsparkle_and_generated_public_config(self) -> None:
        fetch = (ROOT / "scripts" / "fetch-third-party.ps1").read_text(
            encoding="utf-8-sig"
        )
        spec = (SOURCE / "XiaomiRemoteBridge.spec").read_text(encoding="utf-8")
        build = (ROOT / "delivery" / "build-standalone-packages.ps1").read_text(
            encoding="utf-8-sig"
        )
        updater = (SOURCE / "standalone" / "windows_update.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("WinSparkle-0.9.4.zip", fetch)
        self.assertIn(
            "6037DF37FC263BD1650A1C4949681A9D40FFE991D01F35892A406CB5D103C976",
            fetch,
        )
        self.assertIn(
            "9B43B1C16EE39FB9A91B5BD75138767898779510E0836BE2919250607CDBE8AB",
            fetch,
        )
        self.assertIn('(str(winsparkle_dll), ".")', spec)
        self.assertIn('(str(update_config), "update")', spec)
        self.assertIn("MIVIBE_APPCAST_URL", build)
        self.assertIn("MIVIBE_UPDATE_ED25519_PUBLIC_KEY", build)
        self.assertIn("must decode to a 32-byte Ed25519 public key", build)
        self.assertIn("exactly one WinSparkle.dll", build)
        self.assertIn("unexpected WinSparkle.dll", build)
        self.assertIn("exactly one generated update_config.json", build)
        self.assertNotIn("win_sparkle_set_http_header", updater)

    def test_xiaomi_online_update_is_an_in_place_driver_safe_upgrade(self) -> None:
        product = (SETUP / "XiaomiRemoteBridgeSetup.iss").read_text(encoding="utf-8")
        common = (SETUP / "StandaloneBridgeSetup.common.iss").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            '#define SetupAppId "{{C87B7439-E849-47B9-A3AC-B35AC7986CE4}"',
            product,
        )
        self.assertIn("UsePreviousAppDir=yes", common)
        self.assertIn("UsePreviousTasks=yes", common)
        self.assertIn("HasCommandLineSwitch('/UPDATED')", common)
        self.assertIn("Check: not IsOnlineUpdate", common)
        self.assertIn("ShouldLaunchApplication", common)

    def test_the_code_of_the_other_remotes_is_gone(self) -> None:
        # The other remotes of the older project are not used, so their
        # code is not here any more.
        for name in ("physical_hotkey_monitor.py", "shortcut_capture.py"):
            self.assertFalse(
                (SOURCE / "bridges" / name).exists(),
                name,
            )


if __name__ == "__main__":
    unittest.main()
