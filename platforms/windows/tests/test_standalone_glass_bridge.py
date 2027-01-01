from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge


class _GlassBridgeTest(unittest.TestCase):
    """The bridge of the AI glasses of POC_028."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.root = Path(self._folder.name)
        self.config_file = self.root / "config.json"
        self.captures = self.root / "captures"
        self.captures.mkdir()
        self.config_file.write_text(
            json.dumps(
                {
                    "version": 1,
                    "glasses": {"name": "HS600"},
                    "agent": {"save_captures_dir": str(self.captures)},
                    "unknown_section": {"keep": "me"},
                }
            ),
            encoding="utf-8",
        )
        self._old_config = glass_bridge.config_path
        self._old_captures = glass_bridge.captures_dir
        self._old_ask = glass_bridge._ask_json
        self._old_offline = glass_bridge._offline_until

        glass_bridge.config_path = lambda: self.config_file
        glass_bridge.captures_dir = lambda config=None: self.captures
        glass_bridge._ask_json = lambda *args, **kwargs: None
        glass_bridge._offline_until = 0.0

    def tearDown(self) -> None:
        glass_bridge.config_path = self._old_config
        glass_bridge.captures_dir = self._old_captures
        glass_bridge._ask_json = self._old_ask
        glass_bridge._offline_until = self._old_offline
        self._folder.cleanup()

    def test_the_config_is_read_from_the_file(self) -> None:
        config = glass_bridge.read_config()
        self.assertEqual(config["glasses"]["name"], "HS600")
        self.assertEqual(config["unknown_section"], {"keep": "me"})

    def test_a_broken_config_does_not_raise(self) -> None:
        self.config_file.write_text("{ not json", encoding="utf-8")
        self.assertEqual(glass_bridge.read_config(), {})

    def test_writing_keeps_the_keys_that_are_not_given(self) -> None:
        written = glass_bridge.write_config({"wifi": {"home_ssid": "NewNet"}})
        self.assertEqual(written["wifi"]["home_ssid"], "NewNet")
        self.assertEqual(written["unknown_section"], {"keep": "me"})
        on_disk = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["wifi"]["home_ssid"], "NewNet")
        self.assertEqual(on_disk["unknown_section"], {"keep": "me"})

    def test_writing_a_broken_config_keeps_the_old_one(self) -> None:
        self.config_file.write_text("{ not json", encoding="utf-8")
        glass_bridge.write_config({"wifi": {"home_ssid": "NewNet"}})
        on_disk = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["wifi"]["home_ssid"], "NewNet")

    def test_the_mask_of_the_bridge_is_not_written_to_the_file(self) -> None:
        # The bridge hides the secrets in its answer.  If that answer
        # were written back, the real key would be lost for good.
        self.config_file.write_text(
            json.dumps({"wifi": {"ap_password": "the-real-one"}}),
            encoding="utf-8",
        )

        def fake(path: str, payload=None, method: str = "GET", timeout: float = 2.0):
            if method == "POST":
                # The bridge does not take the change.
                return None
            return {"wifi": {"ap_password": "********"}}

        glass_bridge._ask_json = fake
        glass_bridge.write_config({"wifi": {"home_ssid": "NewNet"}})

        on_disk = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["wifi"]["ap_password"], "the-real-one")
        self.assertEqual(on_disk["wifi"]["home_ssid"], "NewNet")

    def test_the_config_of_the_file_is_used_to_write(self) -> None:
        # The bridge hides the secrets, so the file is the master of the
        # settings that are written.
        self.config_file.write_text(
            json.dumps({"wifi": {"ap_password": "the-real-one"}}),
            encoding="utf-8",
        )
        sent: list[dict] = []

        def fake(path: str, payload=None, method: str = "GET", timeout: float = 2.0):
            if method == "POST":
                sent.append(payload or {})
                return payload
            return {"wifi": {"ap_password": "********"}}

        glass_bridge._ask_json = fake
        glass_bridge.write_config({"wifi": {"home_ssid": "NewNet"}})

        self.assertEqual(sent[0]["wifi"]["ap_password"], "the-real-one")

    def test_the_pictures_are_listed_with_their_meta_data(self) -> None:
        (self.captures / "ble_20261226_022501.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        (self.captures / "note.txt").write_text("not a picture", encoding="utf-8")
        listed = glass_bridge.list_captures()
        self.assertEqual([item["name"] for item in listed], ["ble_20261226_022501.jpg"])
        self.assertEqual(listed[0]["bytes"], 4)

    def test_the_list_may_come_wrapped_in_an_object(self) -> None:
        glass_bridge._ask_json = lambda *args, **kwargs: {
            "captures": [{"name": "photo.jpg", "bytes": 10}]
        }
        listed = glass_bridge.list_captures()
        self.assertEqual([item["name"] for item in listed], ["photo.jpg"])

    def test_a_name_cannot_leave_the_folder(self) -> None:
        self.assertIsNone(glass_bridge.capture_path("../config.json"))
        self.assertIsNone(glass_bridge.capture_path("..\\config.json"))
        self.assertIsNone(glass_bridge.capture_path(".hidden"))
        self.assertIsNone(glass_bridge.capture_path("nothing.jpg"))

    def test_a_picture_can_be_deleted(self) -> None:
        picture = self.captures / "photo.jpg"
        picture.write_bytes(b"\xff\xd8\xff\xd9")
        self.assertTrue(glass_bridge.delete_capture("photo.jpg"))
        self.assertFalse(picture.exists())
        self.assertFalse(glass_bridge.delete_capture("photo.jpg"))

    def test_the_bridge_is_asked_first(self) -> None:
        asked: list[str] = []

        def fake(path: str, payload=None, method: str = "GET", timeout: float = 2.0):
            asked.append(path)
            if path == "/config":
                return {"glasses": {"name": "FromBridge"}}
            return None

        glass_bridge._ask_json = fake
        config = glass_bridge.read_config()
        self.assertEqual(config["glasses"]["name"], "FromBridge")
        self.assertIn("/config", asked)


    def test_the_agent_of_the_glasses_is_tested(self) -> None:
        asked: list[tuple] = []

        def fake(
            path: str,
            payload=None,
            method: str = "GET",
            timeout: float = 2.0,
            ignore_the_cache: bool = False,
        ):
            asked.append((path, payload, method))
            # The test of the agent is a button the user presses, so it
            # asks the bridge even when the bridge was away a moment ago.
            assert ignore_the_cache is True
            return {
                "cli": "C:/fake/claude.cmd",
                "found": True,
                "answer": "pong",
                "seconds": 1.5,
                "model": "sonnet",
                "error": "",
            }

        glass_bridge._ask_json = fake
        answer = glass_bridge.test_agent()
        self.assertTrue(answer["found"])
        self.assertEqual(answer["answer"], "pong")
        self.assertIn(("/agent/test", {}, "POST"), asked)

    def test_a_test_that_cannot_run_gives_nothing(self) -> None:
        glass_bridge._ask_json = lambda *a, **k: None
        self.assertEqual(glass_bridge.test_agent(), {})

    def test_the_kind_of_a_picture_is_told_from_its_name(self) -> None:
        from standalone.glass_bridge import capture_kind

        self.assertEqual(capture_kind("ble_20261226_022501.jpg"), "ble")
        self.assertEqual(capture_kind("fullres_20261226_020125.jpg"), "fullres")
        self.assertEqual(capture_kind("ocr_20261226_023257.jpg"), "ocr")
        self.assertEqual(capture_kind("live_20261226_010000.jpg"), "live")
        self.assertEqual(capture_kind("photo_20261226_010000.jpg"), "photo")
        self.assertEqual(capture_kind("something_else.jpg"), "")

    def test_the_time_of_a_picture_is_told_from_its_name(self) -> None:
        from standalone.glass_bridge import capture_taken_at

        self.assertEqual(
            capture_taken_at("ocr_20261226_023257.jpg"), "2026-12-26T02:32:57"
        )
        self.assertEqual(capture_taken_at("something.jpg"), "")

    def test_the_list_carries_the_kind_and_the_time(self) -> None:
        (self.captures / "ocr_20261226_023257.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        listed = glass_bridge.list_captures()
        self.assertEqual(listed[0]["kind"], "ocr")
        self.assertEqual(listed[0]["taken_at"], "2026-12-26T02:32:57")

    def test_the_size_of_a_picture_is_told(self) -> None:
        (self.captures / "photo_20261226_010000.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        listed = glass_bridge.list_captures()
        # この偽の JPEG には寸法が無いので 0 のままである
        self.assertEqual(listed[0]["width"], 0)
        self.assertEqual(listed[0]["height"], 0)


    def _entry(self, name: str) -> dict:
        return {
            "name": name,
            "bytes": 1,
            "modified": 0.0,
            "width": 0,
            "height": 0,
            "kind": glass_bridge.capture_kind(name),
            "taken_at": glass_bridge.capture_taken_at(name),
        }

    def test_the_pictures_are_filtered_by_their_kind(self) -> None:
        entries = [
            self._entry("ble_20261226_010000.jpg"),
            self._entry("ocr_20261226_020000.jpg"),
            self._entry("fullres_20261228_030000.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, kind="ocr")
        self.assertEqual([item["name"] for item in kept], ["ocr_20261226_020000.jpg"])

    def test_the_pictures_are_filtered_by_the_date(self) -> None:
        entries = [
            self._entry("ocr_20261225_010000.jpg"),
            self._entry("ocr_20261226_010000.jpg"),
            self._entry("ocr_20261227_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(
            entries, date_from="2026-12-26", date_to="2026-12-26"
        )
        self.assertEqual([item["name"] for item in kept], ["ocr_20261226_010000.jpg"])

    def test_only_the_start_of_the_date_is_given(self) -> None:
        entries = [
            self._entry("ocr_20261225_010000.jpg"),
            self._entry("ocr_20261226_235959.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, date_from="2026-12-26")
        self.assertEqual([item["name"] for item in kept], ["ocr_20261226_235959.jpg"])

    def test_only_the_end_of_the_date_is_given(self) -> None:
        entries = [
            self._entry("ocr_20261226_000001.jpg"),
            self._entry("ocr_20261227_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, date_to="2026-12-26")
        self.assertEqual([item["name"] for item in kept], ["ocr_20261226_000001.jpg"])

    def test_an_empty_date_does_not_limit(self) -> None:
        entries = [
            self._entry("ocr_20200101_010000.jpg"),
            self._entry("ocr_20261226_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, date_from="", date_to="")
        self.assertEqual(len(kept), 2)

    def test_the_end_before_the_start_lets_everything_through(self) -> None:
        entries = [
            self._entry("ocr_20261225_010000.jpg"),
            self._entry("ocr_20261227_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(
            entries, date_from="2026-12-27", date_to="2026-12-25"
        )
        self.assertEqual(len(kept), 2)

    def test_the_newest_comes_first(self) -> None:
        entries = [
            self._entry("ocr_20261225_010000.jpg"),
            self._entry("ocr_20261227_010000.jpg"),
            self._entry("ocr_20261226_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, order="newest")
        self.assertEqual(
            [item["name"] for item in kept],
            [
                "ocr_20261227_010000.jpg",
                "ocr_20261226_010000.jpg",
                "ocr_20261225_010000.jpg",
            ],
        )

    def test_the_oldest_comes_first(self) -> None:
        entries = [
            self._entry("ocr_20261227_010000.jpg"),
            self._entry("ocr_20261225_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, order="oldest")
        self.assertEqual(
            [item["name"] for item in kept],
            ["ocr_20261225_010000.jpg", "ocr_20261227_010000.jpg"],
        )

    def test_an_unknown_kind_lets_everything_through(self) -> None:
        entries = [
            self._entry("ble_20261226_010000.jpg"),
            self._entry("ocr_20261226_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, kind="nothing")
        self.assertEqual(len(kept), 2)


    def test_a_picture_without_a_time_in_the_name_is_not_found_by_a_date(self) -> None:
        # 名前の規則を外れた写真は時刻が分からないので、日付では出ない
        entries = [
            self._entry("photo.jpg"),
            self._entry("ocr_20261226_010000.jpg"),
        ]
        kept = glass_bridge.filter_captures(entries, date_from="2026-12-26")
        self.assertEqual([item["name"] for item in kept], ["ocr_20261226_010000.jpg"])

    def test_a_picture_without_a_time_in_the_name_is_shown_without_a_date(self) -> None:
        entries = [self._entry("photo.jpg")]
        kept = glass_bridge.filter_captures(entries)
        self.assertEqual(len(kept), 1)


    def test_the_shape_of_the_settings_is_carried(self) -> None:
        schema = glass_bridge.read_schema()
        total = sum(len(items) for items in schema["fields"].values())
        # The address of the API of the provider, and the two searches
        # (the web and the Obsidian), so the shape has three settings
        # more.
        self.assertEqual(total, 79)
        self.assertEqual(
            schema["groups"],
            ["glasses", "wifi", "hotkeys", "audio", "agent", "image", "live"],
        )

    def test_the_shape_is_taken_from_the_bridge_first(self) -> None:
        glass_bridge._ask_json = lambda *args, **kwargs: {
            "groups": ["glasses"],
            "fields": {"glasses": [{"key": "name", "kind": "text"}]},
        }
        schema = glass_bridge.read_schema()
        self.assertEqual(schema["groups"], ["glasses"])
        self.assertEqual(schema["source"], "bridge")

    def test_the_shape_falls_back_to_the_local_one(self) -> None:
        glass_bridge._ask_json = lambda *args, **kwargs: None
        schema = glass_bridge.read_schema()
        self.assertEqual(schema["source"], "local")
        self.assertTrue(schema["fields"])


if __name__ == "__main__":
    unittest.main()


class SecretBridgeTest(unittest.TestCase):
    """The secrets are not lost when the bridge does not answer."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.root = Path(self._folder.name)
        self.config_file = self.root / "config.json"
        self.config_file.write_text(
            json.dumps(
                {
                    "version": 1,
                    "wifi": {"ap_password": "REAL-AP-PASSWORD"},
                    "agent": {"llm_api_key": "REAL-API-KEY"},
                }
            ),
            encoding="utf-8",
        )
        self._old_config = glass_bridge.config_path
        self._old_ask = glass_bridge._ask_json
        self._old_offline = glass_bridge._offline_until
        glass_bridge.config_path = lambda: self.config_file
        # The bridge is down: it does not answer.
        glass_bridge._ask_json = lambda *args, **kwargs: None
        glass_bridge._offline_until = 0.0

    def tearDown(self) -> None:
        glass_bridge.config_path = self._old_config
        glass_bridge._ask_json = self._old_ask
        glass_bridge._offline_until = self._old_offline
        self._folder.cleanup()

    def _on_disk(self) -> dict:
        return json.loads(self.config_file.read_text(encoding="utf-8"))

    def test_the_mask_does_not_overwrite_the_real_secret(self) -> None:
        """The screen sends the mask back, so the real value is kept.

        The bridge hides the secrets as ``********``.  The screen sends
        that back when it writes one setting.  If the bridge does not
        answer, the mask would be written to the file and the real
        password would be lost for good.
        """

        glass_bridge.write_config(
            {
                "wifi": {"home_ssid": "NewNet", "ap_password": "********"},
                "agent": {"llm_api_key": "********"},
            }
        )

        on_disk = self._on_disk()
        self.assertEqual(on_disk["wifi"]["ap_password"], "REAL-AP-PASSWORD")
        self.assertEqual(on_disk["agent"]["llm_api_key"], "REAL-API-KEY")
        # 他の設定はちゃんと書き込まれる
        self.assertEqual(on_disk["wifi"]["home_ssid"], "NewNet")

    def test_a_new_secret_is_written(self) -> None:
        """新しい秘密値が書き込まれるのはibal。"""

        glass_bridge.write_config({"wifi": {"ap_password": "BRAND-NEW"}})

        self.assertEqual(self._on_disk()["wifi"]["ap_password"], "BRAND-NEW")


class RefusedAnswerTests(unittest.TestCase):
    """The bridge's "no" is not the settings."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.root = Path(self._folder.name)
        self.config_file = self.root / "config.json"
        self.config_file.write_text(
            json.dumps({"version": 1, "glasses": {"name": "HS600"}}), encoding="utf-8"
        )
        self._old_config = glass_bridge.config_path
        self._old_ask = glass_bridge._ask_json
        self._old_offline = glass_bridge._offline_until
        glass_bridge.config_path = lambda: self.config_file
        glass_bridge._offline_until = 0.0

    def tearDown(self) -> None:
        glass_bridge.config_path = self._old_config
        glass_bridge._ask_json = self._old_ask
        glass_bridge._offline_until = self._old_offline
        self._folder.cleanup()

    def test_a_refused_answer_is_not_the_config(self) -> None:
        """橋が断った答えを、設定として返してはいけない。

        The answer of a refused request used to be an error dict; taken
        as the settings, the screen would show an empty form.
        """

        glass_bridge._ask_json = lambda *a, **k: {
            "error": "HTTP 400",
            "status": 400,
            "__refused__": True,
        }

        config = glass_bridge.read_config()

        self.assertEqual(config.get("glasses", {}).get("name"), "HS600")

    def test_a_refused_answer_is_not_a_try_result(self) -> None:
        """断られた答えを、力の結果として返さない。"""

        glass_bridge._ask_json = lambda *a, **k: {
            "error": "HTTP 400",
            "status": 400,
            "__refused__": True,
        }

        self.assertEqual(glass_bridge.try_glass("/chat", {"message": "hi"}), {})
