"""The configuration must not be written while it is read (POC_027A).

The window and the bridge worker are separate processes that use the same
configuration files.  A read that writes makes both of them fight over the
file, and a replace during that fight fails with ``WinError 5``.  These
tests keep the readers read-only and the writers atomic.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import (
    load_config,
    load_keys_config,
    migrate_config,
    migrate_keys_config,
    read_config_file,
    save_config,
    write_config_file,
)


class ReadOnlyLoadTests(unittest.TestCase):
    """Reading a configuration never changes the file."""

    def test_loading_does_not_create_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"

            load_config(path)

            self.assertFalse(path.exists())

    def test_loading_does_not_change_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            path.write_text(json.dumps({"address": "AA"}), encoding="utf-8")

            load_config(path)

            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8")), {"address": "AA"}
            )

    def test_loading_the_keys_does_not_create_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi_keys.json"

            load_keys_config(path)

            self.assertFalse(path.exists())

    def test_loading_the_keys_does_not_change_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi_keys.json"
            path.write_text(json.dumps({"button_bindings": {}}), encoding="utf-8")

            load_keys_config(path)

            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8")),
                {"button_bindings": {}},
            )

    def test_loading_the_keys_does_not_create_the_sibling_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi_keys.json"

            load_keys_config(path)

            self.assertFalse(Path(temporary, "xiaomi.json").exists())


class MigrationTests(unittest.TestCase):
    """The migration stores the result once, so one process writes it."""

    def test_the_migration_stores_the_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"

            migrate_config(path)

            self.assertTrue(path.is_file())
            self.assertIn("address", json.loads(path.read_text(encoding="utf-8")))

    def test_the_migration_stores_the_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi_keys.json"

            migrate_keys_config(path)

            self.assertTrue(path.is_file())
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("button_bindings", stored)
            self.assertIn("preset_bindings", stored)


class AtomicWriteTests(unittest.TestCase):
    """A writer never leaves a half written file behind."""

    def test_a_write_keeps_a_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"

            write_config_file(path, {"address": "AA"})

            backup = path.with_name("xiaomi.json.backup")
            self.assertTrue(backup.is_file())
            self.assertEqual(
                json.loads(backup.read_text(encoding="utf-8"))["address"], "AA"
            )

    def test_a_write_leaves_no_temporary_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"

            write_config_file(path, {"address": "AA"})

            leftovers = [item.name for item in Path(temporary).iterdir()]
            self.assertEqual([name for name in leftovers if name.endswith(".tmp")], [])

    def test_several_writers_do_not_fail(self) -> None:
        errors: list[Exception] = []

        def write(index: int) -> None:
            try:
                for round_number in range(10):
                    write_config_file(
                        Path(temporary) / "xiaomi.json",
                        {"address": f"AA{round_number}", "writer": index},
                    )
            except Exception as exc:  # noqa: BLE001 - reported below
                errors.append(exc)

        with tempfile.TemporaryDirectory() as temporary:
            threads = [threading.Thread(target=write, args=(index,)) for index in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

            self.assertEqual(errors, [])
            stored = json.loads((Path(temporary) / "xiaomi.json").read_text(encoding="utf-8"))
            self.assertIn("address", stored)

    def test_a_reader_never_sees_a_half_written_file(self) -> None:
        seen: list[bool] = []
        stop = threading.Event()

        def read() -> None:
            path = Path(temporary) / "xiaomi.json"
            while not stop.is_set():
                try:
                    read_config_file(path)
                    seen.append(True)
                except FileNotFoundError:
                    pass
                except Exception:  # noqa: BLE001 - reported below
                    seen.append(False)

        with tempfile.TemporaryDirectory() as temporary:
            reader = threading.Thread(target=read)
            reader.start()
            try:
                for index in range(60):
                    write_config_file(
                        Path(temporary) / "xiaomi.json", {"address": f"AA{index}"}
                    )
            finally:
                stop.set()
                reader.join(timeout=5)

            self.assertTrue(seen)
            self.assertNotIn(False, seen)


class RecoveryTests(unittest.TestCase):
    """A damaged file is recovered from the backup of the last save."""

    def test_an_empty_file_uses_the_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            save_config({"address": "AA"}, path)
            path.write_text("", encoding="utf-8")

            restored = read_config_file(path)

            self.assertEqual(restored.get("address"), "AA")

    def test_a_zeroed_file_uses_the_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi.json"
            save_config({"address": "AA"}, path)
            path.write_bytes(b"\x00" * 64)

            restored = read_config_file(path)

            self.assertEqual(restored.get("address"), "AA")


if __name__ == "__main__":
    unittest.main()
