from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.environment_check import find_audio_repair_script


class AudioRepairScriptTests(unittest.TestCase):
    """The VB-CABLE repair script ships in different layouts.

    The packaged build keeps it in ``<install dir>/support`` while the source
    tree keeps it in ``platforms/windows/delivery/standalone/setup``.  The
    GUI used to look only at the frozen layout, so the repair button failed
    with "cannot find the voice driver repair script" in source runs.
    """

    def test_source_layout_script_is_found(self) -> None:
        script = find_audio_repair_script(SOURCE)
        self.assertIsNotNone(script)
        self.assertTrue(script.is_file())
        self.assertEqual(script.name, "configure-xiaomi-audio.ps1")

    def test_packaged_layout_script_is_found(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            support = root / "support"
            support.mkdir()
            target = support / "configure-xiaomi-audio.ps1"
            target.write_text("# fixture", encoding="utf-8")

            script = find_audio_repair_script(root)
            self.assertEqual(script, target)

    def test_missing_script_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            self.assertIsNone(find_audio_repair_script(Path(temporary)))


if __name__ == "__main__":
    unittest.main()
