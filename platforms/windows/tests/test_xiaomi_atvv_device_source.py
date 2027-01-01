from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.atvv_live_bridge import device_source_pcm


class _FakeSource:
    """A recording device that gives a piece of sound of the asked size."""

    def __init__(self, chunk=None) -> None:
        self.chunk = chunk
        self.calls = 0
        self.frames = 0

    def pull(self, frames: int):
        self.calls += 1
        self.frames = frames
        if self.chunk is None:
            return None
        return self.chunk


class DeviceSourcePcmTests(unittest.TestCase):
    """The sound of a device of Windows becomes the same numbers as the remote."""

    def test_nothing_gives_no_sound(self) -> None:
        self.assertEqual(device_source_pcm(None, 16000), [])

    def test_a_source_that_gives_nothing_gives_no_sound(self) -> None:
        self.assertEqual(device_source_pcm(_FakeSource(None), 16000), [])

    def test_the_sound_becomes_numbers_of_sixteen_bits(self) -> None:
        import numpy as np

        source = _FakeSource(np.array([0.0, 0.5, -0.5], dtype=np.float32))
        samples = device_source_pcm(source, 16000)
        self.assertEqual(len(samples), 3)
        self.assertTrue(all(isinstance(item, int) for item in samples))
        self.assertEqual(samples[1], 16383)
        self.assertEqual(samples[2], -16383)

    def test_the_sound_of_another_rate_is_squeezed_into_sixteen_kilo(self) -> None:
        import numpy as np

        # Windows は 48 kHz で録るので、3 個に 1 個になる
        # （無音ではない音で見る。全部 0 は「まだ音が来ていない」）
        source = _FakeSource(np.ones(48000, dtype=np.float32))
        samples = device_source_pcm(source, 16000)
        self.assertEqual(len(samples), 16000)

    def test_three_times_as_much_is_asked_from_the_device(self) -> None:
        import numpy as np

        # 48 kHz の音を 16 kHz にするので、3 倍は要求する
        source = _FakeSource(np.ones(48000, dtype=np.float32))
        device_source_pcm(source, 16000)
        self.assertEqual(source.frames, 16000 * 3)

    def test_a_source_that_breaks_does_not_stop_the_bridge(self) -> None:
        class Broken:
            def pull(self, frames: int):
                raise RuntimeError("the device is gone")

        self.assertEqual(device_source_pcm(Broken(), 16000), [])


if __name__ == "__main__":
    unittest.main()


class SilentSourceTests(unittest.TestCase):
    """Zero padding is not sound."""

    def test_all_zero_chunk_is_not_sound(self) -> None:
        """pull() は足りない分を 0 で埋めるので、全部 0 なら何も足さない。"""

        import numpy as np

        source = _FakeSource(np.zeros(48000, dtype=np.float32))

        self.assertEqual(device_source_pcm(source, 16000), [])
