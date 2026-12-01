import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / "plugin/bin/jiggle.py"
sys.path.insert(0, str(path.parent))
spec = importlib.util.spec_from_file_location("jiggle", path)
jiggle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jiggle)


def monitor(**kwargs):
    return dict(width=2560, height=1440, x=2048, y=0, scale=1, transform=0, **kwargs)


class GeometryTests(unittest.TestCase):
    def test_square_returns_to_origin_and_uses_four_full_sides(self):
        points = jiggle.square((2400, 400), [monitor()], 200)
        self.assertEqual(points, [(2400, 400), (2600, 400), (2600, 600), (2400, 600), (2400, 400)])

    def test_bottom_right_changes_direction(self):
        points = jiggle.square((4600, 1430), [monitor()], 200)
        self.assertEqual(points[2], (4400, 1230))

    def test_scaled_rotated_negative_origin(self):
        m = dict(width=2560, height=1440, x=-720, y=-500, scale=2, transform=1)
        self.assertEqual(jiggle.monitor_bounds(m), (-720, -500, -1, 779))
        self.assertEqual(jiggle.square((-10, 760), [m], 200)[2], (-210, 560))

    def test_inactive_or_gap_is_rejected(self):
        for monitors in ([monitor(dpmsStatus=False)], [monitor()]):
            with self.assertRaisesRegex(ValueError, "monitor"):
                jiggle.square((1000, 900), monitors, 200)

    def test_oversize_and_non_integer_are_rejected(self):
        for size in (0, -1, 2001, 20.5, True):
            with self.assertRaisesRegex(ValueError, "size"):
                jiggle.square((2400, 400), [monitor()], size)
        with self.assertRaisesRegex(ValueError, "space"):
            jiggle.square((2400, 400), [monitor()], 2000)


class RoundTests(unittest.TestCase):
    class Clock:
        value = 0

        def now(self):
            return self.value

        def sleep(self, seconds):
            self.value += seconds

    class FakeIPC:
        def begin_input(self):
            pass

        def end_input(self):
            pass

        def cursor_hidden(self):
            return False

        def position(self):
            return (2400, 400)

        def monitors(self):
            return [monitor()]

        def lua(self, code):
            return "ok"

    def test_locked_session_never_registers_or_moves(self):
        with patch.object(jiggle, "guard_setup") as setup:
            with self.assertRaisesRegex(jiggle.Interrupted, "locked"):
                jiggle.run_round(self.FakeIPC(), 200, locked=lambda: True)
            setup.assert_not_called()

    def test_input_interrupt_cleans_hook_without_restoring_cursor(self):
        calls = []

        def move(ipc, token, expected, target):
            calls.append(target)
            if len(calls) == 3:
                raise jiggle.Interrupted("input")
            return target

        with patch.object(jiggle, "move_guarded", side_effect=move), patch.object(jiggle, "guard_cleanup") as clean:
            with self.assertRaisesRegex(jiggle.Interrupted, "input"):
                jiggle.run_round(self.FakeIPC(), 200, locked=lambda: False, sleep=lambda _: None)
            self.assertEqual(len(calls), 3)
            self.assertNotIn((2400, 400), calls)
            clean.assert_called_once()

    def test_complete_round_reports_verified_corners(self):
        clock = self.Clock()
        with patch.object(jiggle, "move_guarded", side_effect=lambda ipc, token, expected, target: target):
            with contextlib.redirect_stdout(io.StringIO()):
                result = jiggle.run_round(self.FakeIPC(), 200, locked=lambda: False, sleep=clock.sleep, clock=clock.now)
        self.assertEqual(result["end"], (2400, 400))
        self.assertEqual(result["corners"], [(2600, 400), (2600, 600), (2400, 600), (2400, 400)])

    def test_hidden_cursor_streams_only_verified_monitor_relative_positions(self):
        clock = self.Clock()
        ipc = self.FakeIPC()
        ipc.cursor_hidden = lambda: True
        verified = []

        def move(ipc, token, expected, target):
            verified.append(target)
            return target

        with patch.object(jiggle, "move_guarded", side_effect=move), patch.object(jiggle, "emit") as output:
            result = jiggle.run_round(ipc, 200, locked=lambda: False, sleep=clock.sleep, clock=clock.now)
        events = [call.args[0] for call in output.call_args_list]
        self.assertTrue(events[0]["hidden"])
        self.assertEqual(events[0]["position"], [352, 400])
        points = [event["position"] for event in events if event["event"] == "position"]
        self.assertEqual(points, [[x - 2048, y] for x, y in verified])
        self.assertTrue(result["hidden"])

    def test_visible_cursor_does_not_request_a_marker(self):
        clock = self.Clock()
        with patch.object(jiggle, "move_guarded", side_effect=lambda ipc, token, expected, target: target), patch.object(jiggle, "emit") as output:
            jiggle.run_round(self.FakeIPC(), 200, locked=lambda: False, sleep=clock.sleep, clock=clock.now)
        events = [call.args[0] for call in output.call_args_list]
        self.assertFalse(events[0]["hidden"])
        self.assertNotIn("position", [event["event"] for event in events])

    def test_input_reason_is_preserved(self):
        for reason in ("keyboard", "pointer"):
            ipc = self.FakeIPC()
            ipc.lua = lambda code: reason
            with self.assertRaisesRegex(jiggle.Interrupted, reason):
                jiggle.move_guarded(ipc, "token", (2400, 400), (2410, 400))

    def test_guard_sends_relative_input_and_reads_actual_position(self):
        ipc = self.FakeIPC()
        ipc.lua = unittest.mock.Mock(side_effect=["ok", "2410.00000000,395.00000000"])
        ipc.input_motion = unittest.mock.Mock()
        result = jiggle.move_guarded(ipc, "token", (2400, 400), (2410, 395))
        ipc.input_motion.assert_called_once_with((10, -5))
        self.assertEqual(result, (2410, 395))
        self.assertTrue(all("hl.dispatch" not in call.args[0] for call in ipc.lua.call_args_list))

    def test_movement_race_reports_actual_position_without_another_motion(self):
        ipc = self.FakeIPC()
        ipc.lua = unittest.mock.Mock(side_effect=["ok", "pointer|2450|450"])
        ipc.input_motion = unittest.mock.Mock()
        with self.assertRaises(jiggle.Interrupted) as error:
            jiggle.move_guarded(ipc, "token", (2400, 400), (2410, 400))
        self.assertEqual(error.exception.details, {"phase": "after", "interruptedAt": [2450, 450]})
        ipc.input_motion.assert_called_once_with((10, 0))

    def test_input_device_is_closed_even_if_setup_fails(self):
        ipc = self.FakeIPC()
        ipc.begin_input = unittest.mock.Mock(side_effect=RuntimeError("virtual_pointer_unavailable"))
        ipc.end_input = unittest.mock.Mock()
        with patch.object(jiggle, "guard_cleanup") as clean:
            with self.assertRaisesRegex(RuntimeError, "virtual_pointer_unavailable"):
                jiggle.run_round(ipc, 200, locked=lambda: False)
            ipc.end_input.assert_called_once()
            clean.assert_called_once()

    def test_slow_compositor_does_not_stretch_each_side(self):
        clock = self.Clock()

        def move(ipc, token, expected, target):
            clock.sleep(0.04)
            return target

        with patch.object(jiggle, "move_guarded", side_effect=move), contextlib.redirect_stdout(io.StringIO()):
            result = jiggle.run_round(self.FakeIPC(), 200, locked=lambda: False, sleep=clock.sleep, clock=clock.now)
        self.assertLess(result["seconds"], 4.2)
        self.assertEqual(len(result["corners"]), 4)

    def test_lock_during_round_stops_without_restoring(self):
        clock = self.Clock()
        calls = []

        def move(ipc, token, expected, target):
            calls.append(target)
            return target

        with patch.object(jiggle, "move_guarded", side_effect=move), patch.object(jiggle, "guard_cleanup") as clean:
            with self.assertRaisesRegex(jiggle.Interrupted, "locked"):
                jiggle.run_round(self.FakeIPC(), 200, locked=lambda: clock.now() >= 0.5,
                                 sleep=clock.sleep, clock=clock.now)
            self.assertTrue(calls)
            self.assertNotIn((2400, 400), calls)
            clean.assert_called_once()


if __name__ == "__main__":
    unittest.main()
