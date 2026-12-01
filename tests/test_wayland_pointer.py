import socket
import struct
import sys
import time
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin/bin"))
from wayland_pointer import Connection, VirtualPointer, read_string, string, uints


class ProtocolTests(unittest.TestCase):
    def test_strings_preserve_alignment(self):
        for value in ("wl_seat", "", "zwlr_virtual_pointer_manager_v1"):
            data = string(value) + uints(42)
            decoded, offset = read_string(data)
            self.assertEqual(decoded, value)
            self.assertEqual(struct.unpack_from("=I", data, offset)[0], 42)

    def test_malformed_string_is_rejected(self):
        for data in (uints(0), uints(20) + b"bad\0", uints(4) + b"abcd"):
            with self.assertRaises(RuntimeError):
                read_string(data)

    def test_relative_motion_is_signed_fixed_point_and_has_a_frame(self):
        pointer = VirtualPointer.__new__(VirtualPointer)
        pointer.pointer = 7
        pointer.connection = Mock()
        with patch("wayland_pointer.time.monotonic", return_value=2.5):
            pointer.move((-2.5, 1.25))
        calls = pointer.connection.send.call_args_list
        self.assertEqual(calls[0].args[:2], (7, 0))
        self.assertEqual(struct.unpack("=Iii", calls[0].args[2]), (2500, -640, 320))
        self.assertEqual(calls[1].args, (7, 4))
        pointer.connection.roundtrip.assert_called_once()

    def test_invalid_motion_never_reaches_wayland(self):
        pointer = VirtualPointer.__new__(VirtualPointer)
        pointer.connection = Mock()
        for delta in ((float("nan"), 0), (float("inf"), 0), (5000, 0), (0,)):
            with self.assertRaises(ValueError):
                pointer.move(delta)
        pointer.connection.send.assert_not_called()

    def test_closed_socket_is_reported(self):
        client, server = socket.socketpair()
        connection = Connection.__new__(Connection)
        connection.sock = client
        server.close()
        try:
            with self.assertRaisesRegex(RuntimeError, "wayland_disconnected"):
                connection.receive_exact(8, time.monotonic() + 1)
        finally:
            client.close()

    def test_unavailable_protocol_closes_connection(self):
        with patch("wayland_pointer.Connection") as factory:
            factory.return_value.global_for.return_value = None
            with self.assertRaisesRegex(RuntimeError, "virtual_pointer_unavailable"):
                VirtualPointer()
            factory.return_value.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
