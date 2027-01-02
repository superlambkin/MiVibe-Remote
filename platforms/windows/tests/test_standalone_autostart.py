from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.autostart import (
    autostart_command,
    autostart_enabled,
    build_run_value,
    parse_run_value,
    set_autostart,
)


class RunValueTests(unittest.TestCase):
    def test_command_keeps_the_quoted_path(self) -> None:
        value = build_run_value(
            r"C:\Program Files\Obsidian\Obsidian.exe", ["--minimized"]
        )
        self.assertEqual(
            value, '"C:\\Program Files\\Obsidian\\Obsidian.exe" --minimized'
        )

    def test_command_without_arguments_has_no_trailing_space(self) -> None:
        value = build_run_value(r"C:\Tools\app.exe", [])
        self.assertEqual(value, '"C:\\Tools\\app.exe"')

    def test_parsing_recovers_the_path_and_arguments(self) -> None:
        path, arguments = parse_run_value(
            '"C:\\Program Files\\Obsidian\\Obsidian.exe" --minimized'
        )
        self.assertEqual(path, r"C:\Program Files\Obsidian\Obsidian.exe")
        self.assertEqual(arguments, ["--minimized"])

    def test_parsing_handles_an_unquoted_path(self) -> None:
        path, arguments = parse_run_value(r"C:\Tools\app.exe")
        self.assertEqual(path, r"C:\Tools\app.exe")
        self.assertEqual(arguments, [])

    def test_empty_value_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            parse_run_value("   ")

    def test_parsing_keeps_quoted_arguments_with_spaces(self) -> None:
        raw = (
            '"C:\\Program Files\\MiVibe Remote\\pythonw.exe" '
            '"C:\\Program Files\\MiVibe Remote\\web_main.py" --minimized'
        )
        path, arguments = parse_run_value(raw)
        self.assertEqual(path, r"C:\Program Files\MiVibe Remote\pythonw.exe")
        self.assertEqual(
            arguments, [r"C:\Program Files\MiVibe Remote\web_main.py", "--minimized"]
        )

    def test_frozen_command_omits_python_script_path(self) -> None:
        from unittest import mock
        from standalone.autostart import pythonw_autostart_command

        fake_exe = r"C:\Program Files\MiVibe Remote\MiVibeRemote.exe"
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(
            sys, "executable", fake_exe
        ):
            cmd = pythonw_autostart_command()
        self.assertEqual(cmd, f'"{fake_exe}" --minimized')


class AutostartStateTests(unittest.TestCase):
    def test_enabled_follows_the_registry_value(self) -> None:
        self.assertTrue(
            autostart_enabled(
                {"MiVibeRemote": '"C:\\app.exe" --minimized'}, "MiVibeRemote"
            )
        )
        self.assertFalse(autostart_enabled({}, "MiVibeRemote"))

    def test_disabled_when_the_value_does_not_match(self) -> None:
        self.assertFalse(
            autostart_enabled(
                {"MiVibeRemote": '"C:\\other.exe"'},
                "MiVibeRemote",
                expected='"C:\\app.exe"',
            )
        )

    def test_enabled_when_the_value_matches_the_expected_command(self) -> None:
        self.assertTrue(
            autostart_enabled(
                {"MiVibeRemote": '"C:\\app.exe"'},
                "MiVibeRemote",
                expected='"C:\\app.exe"',
            )
        )


class SetAutostartTests(unittest.TestCase):
    def test_enable_writes_the_command(self) -> None:
        written: dict[str, str] = {}
        removed: list[str] = []

        set_autostart(
            True,
            r"C:\app.exe",
            ["--minimized"],
            "MiVibeRemote",
            write_value=lambda name, value: written.__setitem__(name, value),
            remove_value=removed.append,
        )

        self.assertEqual(written["MiVibeRemote"], '"C:\\app.exe" --minimized')
        self.assertEqual(removed, [])

    def test_disable_removes_the_value(self) -> None:
        written: dict[str, str] = {}
        removed: list[str] = []

        set_autostart(
            False,
            r"C:\app.exe",
            [],
            "MiVibeRemote",
            write_value=lambda name, value: written.__setitem__(name, value),
            remove_value=removed.append,
        )

        self.assertEqual(written, {})
        self.assertEqual(removed, ["MiVibeRemote"])

    def test_the_command_is_built_from_the_executable(self) -> None:
        command = autostart_command(
            r"C:\app\pythonw.exe", [r"C:\app\main.py", "--minimized"]
        )
        self.assertEqual(
            command, '"C:\\app\\pythonw.exe" "C:\\app\\main.py" --minimized'
        )


if __name__ == "__main__":
    unittest.main()
