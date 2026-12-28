from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import (
    apply_voice_text_settings,
    voice_audio_source,
    voice_input_target,
    voice_settings,
)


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


class VoiceInputTargetTests(unittest.TestCase):
    """The voice input can go to the ASR or to the voice typing of Windows."""

    def test_the_asr_is_the_default(self) -> None:
        self.assertEqual(voice_input_target(""), "asr")
        self.assertEqual(voice_input_target(None), "asr")
        self.assertEqual(voice_input_target("asr"), "asr")

    def test_every_spelling_of_windows_means_the_same_target(self) -> None:
        for value in ("windows", "Windows", " win ", "win_h", "win+h", "voice_typing"):
            self.assertEqual(voice_input_target(value), "windows", value)

    def test_the_stored_target_is_normalized(self) -> None:
        settings = voice_settings({"voice": {"input_target": "Win+H"}})

        self.assertEqual(settings["input_target"], "windows")

    def test_a_missing_target_falls_back_to_the_asr(self) -> None:
        settings = voice_settings({"voice": {}})

        self.assertEqual(settings["input_target"], "asr")

    def test_the_settings_ui_writes_the_target(self) -> None:
        config = {"voice": {"text_mode": True}}

        apply_voice_text_settings(config, {"input_target": "windows"})

        self.assertEqual(config["voice"]["input_target"], "windows")

    def test_a_missing_target_keeps_the_stored_one(self) -> None:
        config = {"voice": {"text_mode": True, "input_target": "windows"}}

        apply_voice_text_settings(config, {"asr_language": "ja"})

        self.assertEqual(config["voice"]["input_target"], "windows")



    def test_the_audio_source_is_remote_by_default(self) -> None:
        settings = voice_settings({})
        self.assertEqual(settings["audio_source"], "remote")
        self.assertEqual(settings["audio_device"], "")

    def test_the_audio_source_is_read_from_the_config(self) -> None:
        settings = voice_settings(
            {"voice": {"audio_source": "device", "audio_device": "CABLE Output"}}
        )
        self.assertEqual(settings["audio_source"], "device")
        self.assertEqual(settings["audio_device"], "CABLE Output")

    def test_an_unknown_audio_source_falls_back_to_the_remote(self) -> None:
        # 入力_target と同じで、typo は黙って既定に落ちる
        settings = voice_settings({"voice": {"audio_source": "typo"}})
        self.assertEqual(settings["audio_source"], "remote")

    def test_the_audio_source_is_saved(self) -> None:
        config = {"voice": {}}
        apply_voice_text_settings(
            config,
            {"audio_source": "device", "audio_device": "CABLE Output"},
        )
        self.assertEqual(config["voice"]["audio_source"], "device")
        self.assertEqual(config["voice"]["audio_device"], "CABLE Output")

    def test_the_normalizer_falls_back_to_the_remote(self) -> None:
        self.assertEqual(voice_audio_source("device"), "device")
        self.assertEqual(voice_audio_source("DEVICE"), "device")
        self.assertEqual(voice_audio_source("typo"), "remote")
        self.assertEqual(voice_audio_source(""), "remote")
        self.assertEqual(voice_audio_source(None), "remote")



    def test_the_recording_devices_are_listed(self) -> None:
        from bridges.audio.audio_router import list_input_devices

        devices = list_input_devices()
        self.assertIsInstance(devices, list)
        for device in devices:
            self.assertIn("index", device)
            self.assertIn("name", device)
            self.assertIsInstance(device["index"], int)
            self.assertIsInstance(device["name"], str)
            self.assertTrue(device["name"].strip())


    def test_the_same_device_is_not_twice_in_the_list(self) -> None:
        from bridges.audio.audio_router import list_input_devices

        names = [device["name"] for device in list_input_devices()]
        self.assertEqual(len(names), len(set(names)))

    def test_the_recording_devices_carry_the_way_of_windows(self) -> None:
        from bridges.audio.audio_router import list_input_devices

        for device in list_input_devices():
            self.assertIn("hostapi", device)


if __name__ == "__main__":
    unittest.main()
