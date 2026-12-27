from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import _read_json, load_config, save_config


class BrokenConfigurationTests(unittest.TestCase):
    """A configuration that cannot be read must not stop the application."""

    def test_a_zeroed_file_reads_as_empty(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_bytes(b"\x00" * 64)

            self.assertEqual(_read_json(path), {})

    def test_a_broken_file_is_moved_aside(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_text("{not json", encoding="utf-8")

            _read_json(path)

            self.assertTrue(path.with_name("xiaomi.json.broken").is_file())

    def test_an_empty_file_reads_as_empty(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_text("   \n  ", encoding="utf-8")

            self.assertEqual(_read_json(path), {})

    def test_the_application_starts_with_the_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_bytes(b"\x00" * 32)

            config = load_config(path)

        self.assertIn("voice", config)
        self.assertIn("address", config)

    def test_a_good_file_is_read_as_it_is(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_text(json.dumps({"address": "AA"}), encoding="utf-8")

            self.assertEqual(_read_json(path), {"address": "AA"})


class BackupRecoveryTests(unittest.TestCase):
    """A broken configuration is recovered from the backup of the last save."""

    def test_a_save_keeps_a_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            save_config({"address": "AA"}, path)

            backup = path.with_name("xiaomi.json.backup")

            self.assertTrue(backup.is_file())
            self.assertEqual(json.loads(backup.read_text(encoding="utf-8"))["address"], "AA")

    def test_a_zeroed_file_is_restored_from_the_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            save_config({"address": "AA"}, path)
            path.write_bytes(b"\x00" * 64)

            restored = _read_json(path)

            self.assertEqual(restored.get("address"), "AA")
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8")).get("address"), "AA"
            )

    def test_a_broken_file_without_a_backup_is_moved_aside(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_bytes(b"\x00" * 64)

            self.assertEqual(_read_json(path), {})
            self.assertTrue(path.with_name("xiaomi.json.broken").is_file())

    def test_a_broken_backup_does_not_stop_the_application(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_bytes(b"\x00" * 16)
            path.with_name("xiaomi.json.backup").write_bytes(b"\x00" * 16)

            config = load_config(path)

        self.assertIn("address", config)


if __name__ == "__main__":
    unittest.main()
