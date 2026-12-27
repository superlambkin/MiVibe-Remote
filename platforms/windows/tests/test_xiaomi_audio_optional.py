from __future__ import annotations

from pathlib import Path
import socket
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi import atvv_live_bridge


class _ClosedUdpSocket:
    """UDP socket stand-in whose peer never answers the router handshake."""

    def __init__(self) -> None:
        self.sent: list[tuple[bytes, tuple[str, int]]] = []
        self.closed = False

    def settimeout(self, _timeout: float) -> None:
        return None

    def sendto(self, payload: bytes, peer: tuple[str, int]) -> int:
        self.sent.append((payload, peer))
        return len(payload)

    def recvfrom(self, _size: int) -> tuple[bytes, tuple[str, int]]:
        raise socket.timeout("no router")

    def close(self) -> None:
        self.closed = True


class UdpPcmOutputOptionalRouterTests(unittest.TestCase):
    """The VB-CABLE router is optional for the ASR text injection path."""

    def _output_without_router(self) -> atvv_live_bridge.UdpPcmOutput:
        original_socket = socket.socket
        atvv_live_bridge.socket.socket = lambda *args, **kwargs: _ClosedUdpSocket()
        self.addCleanup(setattr, atvv_live_bridge.socket, "socket", original_socket)
        atvv_live_bridge.ROUTER_HANDSHAKE_ATTEMPTS = 2
        self.addCleanup(
            setattr,
            atvv_live_bridge,
            "ROUTER_HANDSHAKE_ATTEMPTS",
            80,
        )
        return atvv_live_bridge.UdpPcmOutput()

    def test_missing_router_does_not_raise(self) -> None:
        output = self._output_without_router()
        self.assertFalse(output.available)

    def test_missing_router_counts_pushed_chunks_as_dropped(self) -> None:
        output = self._output_without_router()
        output.push_16k([0, 100, -100])
        self.assertEqual(output.dropped_chunks, 1)
        self.assertEqual(output.sent_packets, 0)

    def test_missing_router_keeps_control_calls_safe(self) -> None:
        output = self._output_without_router()
        output.clear()
        output.end_session()
        output.close()

    def test_missing_router_does_not_send_pcm_to_the_dead_port(self) -> None:
        output = self._output_without_router()
        output.push_16k([1, 2, 3])
        self.assertEqual(output.sent_packets, 0)


class BridgeAudioDegradationTests(unittest.TestCase):
    def test_bridge_reports_text_only_mode_when_router_is_missing(self) -> None:
        message = atvv_live_bridge.describe_audio_output(available=False)
        self.assertIn("text", message.lower())

    def test_bridge_reports_router_mode_when_router_is_ready(self) -> None:
        message = atvv_live_bridge.describe_audio_output(available=True)
        self.assertNotIn("text-only", message.lower())


if __name__ == "__main__":
    unittest.main()
