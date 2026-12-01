"""Small Wayland client for virtual pointer motion. Uses the current session only."""

import math
import os
from pathlib import Path
import socket
import struct
import time


def uints(*values):
    return struct.pack("=" + "I" * len(values), *values)


def string(value):
    data = value.encode() + b"\0"
    return uints(len(data)) + data + b"\0" * (-len(data) % 4)


def read_string(data, offset=0):
    length, = struct.unpack_from("=I", data, offset)
    end = offset + 4 + length
    if length < 1 or end > len(data) or data[end - 1] != 0:
        raise RuntimeError("wayland_reply")
    return data[offset + 4:end - 1].decode(), offset + 4 + ((length + 3) // 4) * 4


class Connection:
    def __init__(self):
        display = os.environ.get("WAYLAND_DISPLAY", "wayland-0")
        path = str(Path(os.environ["XDG_RUNTIME_DIR"]) / display)
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(2)
        self.next_id = 2
        self.handlers = {}
        self.globals = []
        try:
            self.sock.connect(path)
            self.registry = self.new_id(self.registry_event)
            self.send(1, 1, uints(self.registry))
            self.roundtrip()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.sock.close()

    def new_id(self, handler=None):
        value = self.next_id
        self.next_id += 1
        if handler:
            self.handlers[value] = handler
        return value

    def send(self, target, opcode, data=b""):
        self.sock.sendall(uints(target, ((8 + len(data)) << 16) | opcode) + data)

    def receive_exact(self, length, deadline):
        result = bytearray()
        while len(result) < length:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("wayland_timeout")
            self.sock.settimeout(remaining)
            chunk = self.sock.recv(length - len(result))
            if not chunk:
                raise RuntimeError("wayland_disconnected")
            result.extend(chunk)
        return result

    def dispatch(self, deadline=None):
        deadline = time.monotonic() + 2 if deadline is None else deadline
        target, header = struct.unpack("=II", self.receive_exact(8, deadline))
        size, opcode = header >> 16, header & 0xFFFF
        if size < 8 or size % 4:
            raise RuntimeError("wayland_reply")
        payload = self.receive_exact(size - 8, deadline)
        if target == 1 and opcode == 0:
            raise RuntimeError("wayland_protocol_error")
        if target == 1 and opcode == 1:
            deleted, = struct.unpack("=I", payload)
            self.handlers.pop(deleted, None)
        elif target in self.handlers:
            self.handlers[target](opcode, payload)

    def roundtrip(self):
        completed = False

        def done(opcode, data):
            nonlocal completed
            completed = True

        callback = self.new_id(done)
        self.send(1, 0, uints(callback))
        deadline = time.monotonic() + 2
        while not completed:
            self.dispatch(deadline)
        self.sock.settimeout(2)

    def registry_event(self, opcode, data):
        if opcode == 0:
            name, = struct.unpack_from("=I", data)
            interface, offset = read_string(data, 4)
            version, = struct.unpack_from("=I", data, offset)
            self.globals.append((name, interface, version))
        elif opcode == 1:
            name, = struct.unpack("=I", data)
            self.globals = [g for g in self.globals if g[0] != name]

    def bind(self, global_info, version, handler=None):
        name, interface, offered = global_info
        if offered < version:
            raise RuntimeError("wayland_version")
        target = self.new_id(handler)
        self.send(self.registry, 0, uints(name) + string(interface) + uints(version, target))
        return target

    def global_for(self, interface):
        return next((g for g in self.globals if g[1] == interface), None)


class VirtualPointer:
    def __init__(self):
        self.connection = Connection()
        try:
            c = self.connection
            manager_info = c.global_for("zwlr_virtual_pointer_manager_v1")
            if not manager_info:
                raise RuntimeError("virtual_pointer_unavailable")
            manager = c.bind(manager_info, 1)
            self.pointer = c.new_id()
            # Null seat selects the compositor's default seat.
            c.send(manager, 0, uints(0, self.pointer))
            c.roundtrip()
        except BaseException:
            self.close()
            raise

    def move(self, delta):
        if len(delta) != 2 or any(not math.isfinite(v) or abs(v) > 4000 for v in delta):
            raise ValueError("motion")
        timestamp = int(time.monotonic() * 1000) & 0xFFFFFFFF
        # Relative events use global logical coordinates with 24.8 fixed-point precision.
        # They cannot pull a concurrently moved physical pointer back to an old position.
        data = struct.pack("=Iii", timestamp, round(delta[0] * 256), round(delta[1] * 256))
        self.connection.send(self.pointer, 0, data)
        self.connection.send(self.pointer, 4)
        self.connection.roundtrip()

    def close(self):
        self.connection.close()
