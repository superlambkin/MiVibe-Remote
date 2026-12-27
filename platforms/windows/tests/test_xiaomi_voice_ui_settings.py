from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import apply_voice_text_settings


class VoiceTextSettingsTests(unittest.TestCase):
    """The settings UI needs a pure helper for the text injection values."""

    def test_values_are_written_into_the_voice_section(self) -> None:
        config = {"voice": {"text_mode": False}}

        apply_voice_text_settings(
            config,
            {
                "text_mode": True,
                "asr_url": "http://127.0.0.1:9100/asr",
                "asr_language": "ja",
                "asr_timeout": "12.5",
                "min_hold_ms": "1500",
                "release_debounce_ms": "300",
            },
        )

        voice = config["voice"]
        self.assertTrue(voice["text_mode"])
        self.assertEqual(voice["asr_url"], "http://127.0.0.1:9100/asr")
        self.assertEqual(voice["asr_language"], "ja")
        self.assertEqual(voice["asr_timeout"], 12.5)
        self.assertEqual(voice["min_hold_ms"], 1500)
        self.assertEqual(voice["release_debounce_ms"], 300)

    def test_missing_values_keep_the_stored_ones(self) -> None:
        config = {
            "voice": {
                "text_mode": True,
                "asr_url": "http://127.0.0.1:9000/asr",
                "asr_language": "ja",
                "min_hold_ms": 1000,
            }
        }

        apply_voice_text_settings(config, {"text_mode": False})

        voice = config["voice"]
        self.assertFalse(voice["text_mode"])
        self.assertEqual(voice["asr_url"], "http://127.0.0.1:9000/asr")
        self.assertEqual(voice["min_hold_ms"], 1000)

    def test_empty_voice_section_is_created(self) -> None:
        config: dict = {}
        apply_voice_text_settings(config, {"text_mode": True})
        self.assertTrue(config["voice"]["text_mode"])

    def test_invalid_url_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            apply_voice_text_settings({}, {"asr_url": "127.0.0.1:9000/asr"})

    def test_empty_language_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            apply_voice_text_settings({}, {"asr_language": "   "})

    def test_non_numeric_hold_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            apply_voice_text_settings({}, {"min_hold_ms": "soon"})

    def test_negative_hold_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            apply_voice_text_settings({}, {"min_hold_ms": -1})

    def test_non_positive_timeout_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            apply_voice_text_settings({}, {"asr_timeout": 0})


if __name__ == "__main__":
    unittest.main()
