from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

import re
from unittest import mock

from standalone import glass_bridge, mivibe_doctor
from standalone.mivibe_doctor import (
    NAME_ASR,
    NAME_ATVV,
    NAME_BLUETOOTH,
    NAME_CONFIG,
    NAME_GLASSES,
    NAME_MICROPHONE,
    NAME_PAIRING,
    NAME_PRIVILEGE,
    STATUS_FAIL,
    STATUS_OK,
    STATUS_WARN,
    CheckResult,
    check_config_validity,
    check_glasses_paired,
    exit_code_for,
    run_doctor_checks,
    results_to_json,
)


def _ok(name: str) -> CheckResult:
    # A check of the real program always says its words with a key, so
    # the stand-in does the same.
    return CheckResult(
        name=name,
        status=STATUS_OK,
        detail="ok",
        detail_key="doctor.detail.error",
    )


class DoctorOrderTests(unittest.TestCase):
    def test_the_checks_run_in_a_fixed_order(self) -> None:
        results = run_doctor_checks(
            {"voice": {"asr_url": "http://127.0.0.1:9000/asr"}, "address": "AA"},
            radio_check=lambda: _ok(NAME_BLUETOOTH),
            pairing_check=lambda address: _ok(NAME_PAIRING),
            glasses_check=lambda address: _ok(NAME_GLASSES),
            atvv_check=lambda address: _ok(NAME_ATVV),
            health_check=lambda url: _ok(NAME_ASR),
            privilege_check=lambda: _ok(NAME_PRIVILEGE),
            config_check=lambda: _ok(NAME_CONFIG),
            microphone_check=lambda: _ok(NAME_MICROPHONE),
        )

        self.assertEqual(
            [item.name for item in results],
            [
                NAME_BLUETOOTH,
                NAME_PAIRING,
                NAME_GLASSES,
                NAME_ATVV,
                NAME_ASR,
                NAME_PRIVILEGE,
                NAME_CONFIG,
                NAME_MICROPHONE,
            ],
        )

    def test_address_and_asr_url_reach_their_checks(self) -> None:
        seen: dict[str, object] = {}

        def pairing(address):
            seen["address"] = address
            return _ok(NAME_PAIRING)

        def health(url):
            seen["url"] = url
            return _ok(NAME_ASR)

        run_doctor_checks(
            {"address": "AA:BB:CC:DD:EE:FF", "voice": {"asr_url": "http://x/asr"}},
            radio_check=lambda: _ok(NAME_BLUETOOTH),
            pairing_check=pairing,
            atvv_check=lambda address: _ok(NAME_ATVV),
            health_check=health,
            privilege_check=lambda: _ok(NAME_PRIVILEGE),
            config_check=lambda: _ok(NAME_CONFIG),
        )

        self.assertEqual(seen["address"], "AA:BB:CC:DD:EE:FF")
        self.assertEqual(seen["url"], "http://x/asr")


class DoctorGlassesTests(unittest.TestCase):
    """The glasses are checked as well as the remote."""

    def test_the_glasses_are_in_the_list_of_the_checks(self) -> None:
        results = run_doctor_checks(
            {},
            radio_check=lambda: _ok(NAME_BLUETOOTH),
            pairing_check=lambda address: _ok(NAME_PAIRING),
            glasses_check=lambda address: _ok(NAME_GLASSES),
            atvv_check=lambda address: _ok(NAME_ATVV),
            health_check=lambda url: _ok(NAME_ASR),
            privilege_check=lambda: _ok(NAME_PRIVILEGE),
            config_check=lambda: _ok(NAME_CONFIG),
            microphone_check=lambda: _ok(NAME_MICROPHONE),
        )

        self.assertIn(NAME_GLASSES, [item.name for item in results])

    def test_the_address_of_the_glasses_reaches_its_check(self) -> None:
        seen: dict[str, object] = {}

        def glasses(address):
            seen["address"] = address
            return _ok(NAME_GLASSES)

        # The address comes from the glasses themselves.
        with mock.patch.object(
            glass_bridge, "glasses_address", return_value="AA:BB:CC:DD:EE:FF"
        ):
            run_doctor_checks(
                {},
                radio_check=lambda: _ok(NAME_BLUETOOTH),
                pairing_check=lambda address: _ok(NAME_PAIRING),
                atvv_check=lambda address: _ok(NAME_ATVV),
                health_check=lambda url: _ok(NAME_ASR),
                privilege_check=lambda: _ok(NAME_PRIVILEGE),
                config_check=lambda: _ok(NAME_CONFIG),
                microphone_check=lambda: _ok(NAME_MICROPHONE),
                glasses_check=glasses,
            )

        self.assertEqual(seen["address"], "AA:BB:CC:DD:EE:FF")

    def test_a_glasses_without_an_address_is_a_warning(self) -> None:
        # The glasses are not for everyone, so a missing address is only
        # a warning.  A failure would make the doctor leave with an
        # error for everybody who has no glasses.
        result = check_glasses_paired("")
        self.assertEqual(result.status, STATUS_WARN)
        self.assertIn(NAME_GLASSES, result.name)

    def test_a_paired_glasses_is_told(self) -> None:
        class FakeDevice:
            name = "HS600-0A9F"
            connection_status = "connected"

        result = check_glasses_paired(
            "AA:BB:CC:DD:EE:FF", device_check=lambda value: FakeDevice()
        )
        self.assertEqual(result.status, STATUS_OK)
        self.assertIn("HS600-0A9F", result.detail)

    def test_a_glasses_that_is_not_there_is_a_failure(self) -> None:
        result = check_glasses_paired(
            "AA:BB:CC:DD:EE:FF", device_check=lambda value: None
        )
        self.assertEqual(result.status, STATUS_FAIL)


class DoctorWordsTests(unittest.TestCase):
    """Every check says its words with a key, so they can be translated."""

    def test_every_hint_has_a_key(self) -> None:
        # A hint that is a fixed sentence is in the table of the keys.
        # A hint that is not carries its own key.
        source = Path(mivibe_doctor.__file__).read_text(encoding="utf-8")
        for hint in set(re.findall(r'hint="([^"]*)"', source)):
            self.assertIn(hint, mivibe_doctor.HINT_KEYS, hint)

    def test_every_check_has_a_key_for_its_detail(self) -> None:
        results = mivibe_doctor.run_doctor_checks(
            {},
            radio_check=lambda: _ok(NAME_BLUETOOTH),
            pairing_check=lambda address: _ok(NAME_PAIRING),
            glasses_check=lambda address: _ok(NAME_GLASSES),
            atvv_check=lambda address: _ok(NAME_ATVV),
            health_check=lambda url: _ok(NAME_ASR),
            privilege_check=lambda: _ok(NAME_PRIVILEGE),
            config_check=lambda: _ok(NAME_CONFIG),
            microphone_check=lambda: _ok(NAME_MICROPHONE),
        )

        for result in results:
            if result.detail:
                self.assertTrue(result.detail_key, result.name)

    def test_every_check_of_the_program_says_its_words_with_a_key(self) -> None:
        # The real checks are looked at, not only the stand-ins.  A check
        # that forgets its key would show its Japanese words in every
        # language.
        checks = (
            mivibe_doctor.check_config_validity(
                {"address": "AA:BB:CC:DD:EE:FF", "voice": {"text_mode": True}}
            ),
            mivibe_doctor.check_config_validity({}),
            mivibe_doctor.check_config_validity({"address": "AA:BB:CC:DD:EE:FF"}),
            mivibe_doctor.check_asr_health("http://127.0.0.1:9/asr"),
        )

        for result in checks:
            if result.detail:
                self.assertTrue(result.detail_key, result.name)

    def test_the_check_of_the_settings_says_its_words_with_a_key(self) -> None:
        without_address = mivibe_doctor.check_config_validity({})
        self.assertTrue(without_address.detail_key)
        without_voice = mivibe_doctor.check_config_validity({"address": "AA"})
        self.assertTrue(without_voice.detail_key)
        with_voice = mivibe_doctor.check_config_validity(
            {"address": "AA", "voice": {"text_mode": True}}
        )
        self.assertTrue(with_voice.detail_key)
        self.assertIn("address", dict(with_voice.params))


class DoctorResilienceTests(unittest.TestCase):
    def test_a_raising_check_becomes_a_failure_and_the_rest_still_run(self) -> None:
        def boom():
            raise RuntimeError("radio exploded")

        results = run_doctor_checks(
            {},
            radio_check=boom,
            pairing_check=lambda address: _ok(NAME_PAIRING),
            glasses_check=lambda address: _ok(NAME_GLASSES),
            atvv_check=lambda address: _ok(NAME_ATVV),
            health_check=lambda url: _ok(NAME_ASR),
            privilege_check=lambda: _ok(NAME_PRIVILEGE),
            config_check=lambda: _ok(NAME_CONFIG),
            microphone_check=lambda: _ok(NAME_MICROPHONE),
        )

        self.assertEqual(len(results), 8)
        self.assertEqual(results[0].status, STATUS_FAIL)
        self.assertIn("radio exploded", results[0].detail)
        self.assertTrue(all(item.status == STATUS_OK for item in results[1:]))

    def test_the_checks_run_at_the_same_time(self) -> None:
        # Every check waits a little, the way the ASR check waits for
        # its server.  The checks run at the same time, so the whole
        # answer takes as long as the slowest one and not as long as all
        # of them together.
        def slow_result():
            time.sleep(0.3)
            return None

        def slow_radio():
            slow_result()
            return _ok(NAME_BLUETOOTH)

        def slow_pairing(address):
            slow_result()
            return _ok(NAME_PAIRING)

        def slow_glasses(address):
            slow_result()
            return _ok(NAME_GLASSES)

        def slow_atvv(address):
            slow_result()
            return _ok(NAME_ATVV)

        def slow_health(url):
            slow_result()
            return _ok(NAME_ASR)

        def slow_privilege():
            slow_result()
            return _ok(NAME_PRIVILEGE)

        def slow_config():
            slow_result()
            return _ok(NAME_CONFIG)

        def slow_microphone():
            slow_result()
            return _ok(NAME_MICROPHONE)

        started = time.perf_counter()
        results = run_doctor_checks(
            {},
            radio_check=slow_radio,
            pairing_check=slow_pairing,
            glasses_check=slow_glasses,
            atvv_check=slow_atvv,
            health_check=slow_health,
            privilege_check=slow_privilege,
            config_check=slow_config,
            microphone_check=slow_microphone,
        )
        elapsed = time.perf_counter() - started

        self.assertEqual(len(results), 8)
        self.assertLess(elapsed, 1.2, "the checks did not run at the same time")

    def test_the_order_is_kept_when_the_checks_run_at_the_same_time(self) -> None:
        # The checks are told in the order of the screen, no matter in
        # which order they answer.
        def late(url):
            time.sleep(0.3)
            return _ok(NAME_ASR)

        results = run_doctor_checks(
            {},
            radio_check=lambda: _ok(NAME_BLUETOOTH),
            pairing_check=lambda address: _ok(NAME_PAIRING),
            glasses_check=lambda address: _ok(NAME_GLASSES),
            atvv_check=lambda address: _ok(NAME_ATVV),
            health_check=late,
            privilege_check=lambda: _ok(NAME_PRIVILEGE),
            config_check=lambda: _ok(NAME_CONFIG),
            microphone_check=lambda: _ok(NAME_MICROPHONE),
        )

        self.assertEqual(
            [item.name for item in results],
            [
                NAME_BLUETOOTH,
                NAME_PAIRING,
                NAME_GLASSES,
                NAME_ATVV,
                NAME_ASR,
                NAME_PRIVILEGE,
                NAME_CONFIG,
                NAME_MICROPHONE,
            ],
        )

    def test_exit_code_fails_when_one_check_fails(self) -> None:
        results = [
            CheckResult(name="a", status=STATUS_OK, detail=""),
            CheckResult(name="b", status=STATUS_FAIL, detail=""),
        ]
        self.assertEqual(exit_code_for(results), 1)

    def test_exit_code_is_zero_for_warnings(self) -> None:
        results = [
            CheckResult(name="a", status=STATUS_OK, detail=""),
            CheckResult(name="b", status=STATUS_WARN, detail=""),
        ]
        self.assertEqual(exit_code_for(results), 0)

    def test_results_serialize_to_json(self) -> None:
        payload = json.loads(
            results_to_json(
                [CheckResult(name="a", status=STATUS_OK, detail="ok", hint="")]
            )
        )
        self.assertEqual(payload[0]["name"], "a")
        self.assertEqual(payload[0]["status"], "ok")


class ConfigValidityTests(unittest.TestCase):
    def test_complete_config_passes(self) -> None:
        result = check_config_validity(
            {
                "address": "AA:BB:CC:DD:EE:FF",
                "voice": {
                    "text_mode": True,
                    "asr_url": "http://127.0.0.1:9000/asr",
                    "asr_language": "ja",
                    "min_hold_ms": 1000,
                },
            }
        )
        self.assertEqual(result.status, STATUS_OK)

    def test_missing_address_is_a_failure(self) -> None:
        result = check_config_validity({"voice": {"text_mode": True}})
        self.assertEqual(result.status, STATUS_FAIL)

    def test_missing_voice_section_is_a_warning(self) -> None:
        result = check_config_validity({"address": "AA:BB:CC:DD:EE:FF"})
        self.assertEqual(result.status, STATUS_WARN)

    def test_text_mode_off_without_cable_hint_is_reported(self) -> None:
        result = check_config_validity(
            {
                "address": "AA:BB:CC:DD:EE:FF",
                "voice": {"text_mode": False, "asr_url": "http://127.0.0.1:9000/asr"},
            }
        )
        self.assertEqual(result.status, STATUS_OK)
        self.assertIn("text_mode", result.detail)


class MicrophoneCheckTests(unittest.TestCase):
    """Every way of the microphone says its words with a key."""

    def _check_with(self, name: str):
        class _DevicePair:
            input = 0
            output = 1

            def __getitem__(self, index):
                return index

        class _Default:
            device = _DevicePair()

        class _Sound:
            default = _Default()

            @staticmethod
            def query_devices(_index):
                return {"name": name}

        with mock.patch.dict(sys.modules, {"sounddevice": _Sound}):
            return mivibe_doctor.check_default_microphone()

    def test_the_microphone_of_the_room_says_its_words_with_a_key(self) -> None:
        # The default microphone is a normal one, so the check warns
        # about it.  The warning has to say its words with a key, or the
        # screen cannot show them in the language of the user.
        result = self._check_with("Headset Microphone")

        self.assertEqual(result.status, STATUS_WARN)
        self.assertTrue(result.detail_key, result.detail)
        self.assertIn("device", dict(result.params))

    def test_the_microphone_of_the_remote_says_its_words_with_a_key(self) -> None:
        result = self._check_with("CABLE Output")

        self.assertEqual(result.status, STATUS_OK)
        self.assertTrue(result.detail_key, result.detail)


if __name__ == "__main__":
    unittest.main()
