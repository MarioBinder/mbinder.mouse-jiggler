#!/usr/bin/env python3
"""One cancellable square on the current Hyprland session. No input contents are retained."""

import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import uuid

from wayland_pointer import VirtualPointer


class Interrupted(Exception):
    details = None


class Hyprland:
    def __init__(self):
        runtime = os.environ["XDG_RUNTIME_DIR"]
        instance = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
        self.path = f"{runtime}/hypr/{instance}/.socket.sock"
        self.pointer = None

    def request(self, command):
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(2)
            sock.connect(self.path)
            sock.sendall(command.encode())
            parts = []
            length = 0
            while chunk := sock.recv(8192):
                length += len(chunk)
                if length > 262144:
                    raise RuntimeError("oversized_reply")
                parts.append(chunk)
        return b"".join(parts).decode().strip()

    def lua(self, code):
        return self.request("/repl " + code)

    def position(self):
        value = self.lua('local p=hl.get_cursor_pos() return string.format("%.8f,%.8f",p.x,p.y)')
        return tuple(float(x) for x in value.split(","))

    def monitors(self):
        return json.loads(self.request("j/monitors"))

    def cursor_hidden(self):
        return json.loads(self.request("j/getoption cursor:invisible")).get("bool") is True

    def begin_input(self):
        self.pointer = VirtualPointer()

    def input_motion(self, delta):
        self.pointer.move(delta)

    def end_input(self):
        if self.pointer is not None:
            self.pointer.close()
            self.pointer = None


def monitor_bounds(monitor):
    scale = float(monitor["scale"])
    width, height = float(monitor["width"]), float(monitor["height"])
    if int(monitor.get("transform", 0)) % 2:
        width, height = height, width
    if not math.isfinite(scale) or scale <= 0 or width <= 0 or height <= 0:
        raise ValueError("monitor")
    x, y = float(monitor["x"]), float(monitor["y"])
    return x, y, x + width / scale - 1, y + height / scale - 1


def active_monitor(start, monitors):
    x, y = start
    for monitor in monitors:
        if monitor.get("disabled") or monitor.get("dpmsStatus") is False:
            continue
        left, top, right, bottom = monitor_bounds(monitor)
        if left <= x <= right and top <= y <= bottom:
            return monitor
    raise ValueError("monitor")


def square(start, monitors, size):
    if not isinstance(size, int) or isinstance(size, bool) or not 10 <= size <= 2000:
        raise ValueError("size")
    left, top, right, bottom = monitor_bounds(active_monitor(start, monitors))
    x, y = start
    dx = size if x + size <= right else -size
    dy = size if y + size <= bottom else -size
    if not left <= x + dx <= right or not top <= y + dy <= bottom:
        raise ValueError("space")
    return [start, (x + dx, y), (x + dx, y + dy), (x, y + dy), start]


def is_locked():
    result = subprocess.run(["omarchy-shell", "lock", "isLocked"],
                            capture_output=True, text=True, timeout=2, check=True)
    answer = result.stdout.strip()
    if answer not in ("true", "false"):
        raise RuntimeError("lock_unknown")
    return answer == "true"


def emit(value):
    print(json.dumps(value, separators=(",", ":")), flush=True)


def guard_setup(ipc, token):
    response = ipc.lua(f'''
if __mouse_jiggler then
    if __mouse_jiggler.key then __mouse_jiggler.key:remove() end
end
local state = {{ token = "{token}", interrupted = false }}
__mouse_jiggler = state
state.key = hl.on("input.keyboard.key", function() state.interrupted = true end)
return "ok"
''')
    if response != "ok":
        raise RuntimeError("guard")


def guard_cleanup(ipc, token):
    ipc.lua(f'''
local s = __mouse_jiggler
if s and s.token == "{token}" then
    if s.key then s.key:remove() end
    __mouse_jiggler = nil
end
return "ok"
''')


def move_guarded(ipc, token, expected, target):
    ex, ey = expected
    x, y = target
    # Check before sending input. Relative motion avoids restoring a stale absolute position
    # if real input arrives between this check and the Wayland request.
    response = ipc.lua(f'''
local s = __mouse_jiggler
if not s or s.token ~= "{token}" then return "reset" end
if s.interrupted then return "keyboard" end
local p = hl.get_cursor_pos()
if math.abs(p.x-({ex:.8f})) > 0.75 or math.abs(p.y-({ey:.8f})) > 0.75 then return string.format("pointer|%.8f|%.8f",p.x,p.y) end
return "ok"
''')
    check_pointer_interruption(response, "before")
    if response in ("keyboard", "pointer", "reset"):
        raise Interrupted(response)
    if response != "ok":
        raise RuntimeError("guard")
    ipc.input_motion((x - ex, y - ey))
    response = ipc.lua(f'''
local s = __mouse_jiggler
if not s or s.token ~= "{token}" then return "reset" end
if s.interrupted then return "keyboard" end
local q = hl.get_cursor_pos()
if math.abs(q.x-({x:.8f})) > 0.75 or math.abs(q.y-({y:.8f})) > 0.75 then return string.format("pointer|%.8f|%.8f",q.x,q.y) end
return string.format("%.8f,%.8f",q.x,q.y)
''')
    check_pointer_interruption(response, "after")
    if response in ("keyboard", "pointer", "reset", "blocked"):
        raise Interrupted(response)
    try:
        return tuple(float(v) for v in response.split(","))
    except ValueError as exc:
        raise RuntimeError("movement") from exc


def check_pointer_interruption(response, phase):
    parts = response.split("|")
    if len(parts) == 3 and parts[0] == "pointer":
        exc = Interrupted("pointer")
        exc.details = {"phase": phase, "interruptedAt": [float(v) for v in parts[1:]]}
        raise exc


def run_round(ipc, size, locked=is_locked, sleep=time.sleep, clock=time.monotonic):
    if locked():
        raise Interrupted("locked")
    start = ipc.position()
    monitors = ipc.monitors()
    vertices = square(start, monitors, size)
    monitor = active_monitor(start, monitors)
    hidden = ipc.cursor_hidden()
    origin = (monitor["x"], monitor["y"])
    token = uuid.uuid4().hex
    began = clock()
    expected = start
    visited = []
    try:
        guard_setup(ipc, token)
        ipc.begin_input()
        emit({"event": "started", "hidden": hidden, "screen": monitor.get("name", ""),
              "position": [start[i] - origin[i] for i in range(2)]})
        next_lock_check = began
        for edge in range(4):
            a, b = vertices[edge], vertices[edge + 1]
            deadline = began + edge + 1
            while True:
                sleep(max(0, min(0.02, deadline - clock())))
                if clock() >= next_lock_check:
                    if locked():
                        raise Interrupted("locked")
                    next_lock_check = clock() + 0.4
                # Sample elapsed time instead of accumulating compositor IPC latency per frame.
                fraction = min(1, max(0, clock() - began - edge))
                target = tuple(a[i] + (b[i] - a[i]) * fraction for i in range(2))
                expected = move_guarded(ipc, token, expected, target)
                if hidden:
                    emit({"event": "position", "position": [expected[i] - origin[i] for i in range(2)]})
                if fraction >= 1:
                    break
            visited.append(expected)
            emit({"event": "corner", "index": edge + 1, "position": expected})
        return {"event": "done", "reason": "complete", "start": start,
                "corners": visited, "end": expected, "size": size,
                "seconds": round(clock() - began, 3), "hidden": hidden, "input": "wayland-virtual-pointer"}
    except Interrupted as exc:
        exc.details = {"start": start, "lastVerified": expected, "corners": visited,
                       "seconds": round(clock() - began, 3), "hidden": hidden, **(exc.details or {})}
        raise
    finally:
        ipc.end_input()
        # Never restore the cursor after interruption. Its current position belongs to the person using it.
        try:
            guard_cleanup(ipc, token)
        except (OSError, RuntimeError):
            pass


def stop(_signal, _frame):
    raise Interrupted("stopped")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=200)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        runtime = Path(os.environ["XDG_RUNTIME_DIR"])
        with (runtime / "mouse-jiggler.lock").open("w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Interrupted("busy")
            emit(run_round(Hyprland(), args.size))
    except Interrupted as exc:
        emit({"event": "done", "reason": str(exc), **(exc.details or {})})
    except ValueError as exc:
        emit({"event": "error", "reason": str(exc) if str(exc) in ("space", "size", "monitor") else "backend"})
        return 1
    except (OSError, KeyError, RuntimeError, subprocess.SubprocessError):
        emit({"event": "error", "reason": "backend"})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
