import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'overlays' / 'rootfs' / 'usr' / 'lib' / 'hippos'))

import hippos_hotkeys_daemon as daemon  # noqa: E402
from evdev import InputEvent, ecodes  # noqa: E402

POWER = ecodes.KEY_POWER


class FakeDevice:
    def __init__(self):
        self.queue = []

    def read(self):
        events, self.queue = self.queue, []
        return events


class PowerKeyTests(unittest.TestCase):
    def setUp(self):
        self.offset = 5.0
        patcher = mock.patch.object(daemon, 'sleep_offset', lambda: self.offset)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.hotkeys = object.__new__(daemon.HotkeyDaemon)
        self.hotkeys.context = {'keys': {}}
        self.hotkeys.common_keys = {'power': 'sleep', 'power_long': 'poweroff'}
        self.hotkeys.sleep_offset = self.offset
        self.hotkeys.resumed_at = None
        self.hotkeys.uinput = mock.Mock()
        self.hotkeys.devices = {}
        self.ran = []
        self.hotkeys._run_command = lambda action, command: self.ran.append(command)
        self.state = self.add_device('power', grabbed=True)

    def add_device(self, path, grabbed):
        state = daemon.DeviceState(FakeDevice(), {}, {POWER: 'power'}, grabbed=grabbed)
        self.hotkeys.devices[path] = state
        return state

    def key(self, value, at, path='power'):
        self.hotkeys.devices[path].device.queue.append(InputEvent(int(at), int((at % 1) * 1e6), ecodes.EV_KEY, POWER, value))
        self.hotkeys._handle_device(path)

    def test_short_press_runs_the_action_on_release(self):
        self.key(1, 100.0)
        self.key(0, 100.4)
        self.assertEqual(self.ran, ['sleep'])

    def test_holding_fires_the_long_action_once(self):
        self.key(1, 100.0)
        self.hotkeys._fire_long_presses(100.0 + daemon.LONG_PRESS_SECONDS)
        self.hotkeys._fire_long_presses(100.0 + daemon.LONG_PRESS_SECONDS + 1)
        self.key(0, 105.0)
        self.assertEqual(self.ran, ['poweroff'])

    def test_a_long_release_read_before_the_timer_still_counts_as_long(self):
        self.key(1, 100.0)
        self.key(0, 100.0 + daemon.LONG_PRESS_SECONDS + 0.1)
        self.hotkeys._fire_long_presses(110.0)
        self.assertEqual(self.ran, ['poweroff'])

    def test_a_release_without_a_press_does_nothing(self):
        self.key(0, 100.0)
        self.assertEqual(self.ran, [])

    def test_the_press_that_woke_the_system_is_ignored_even_after_an_empty_pass(self):
        self.offset += 60
        with mock.patch.object(daemon.time, 'time', return_value=200.0):
            self.hotkeys._check_resume()
        self.hotkeys._check_resume()
        self.key(1, 200.3)
        self.key(0, 200.5)
        self.assertEqual(self.ran, [])
        self.key(1, 210.0)
        self.key(0, 210.2)
        self.assertEqual(self.ran, ['sleep'])

    def test_a_hold_from_before_sleep_is_dropped_on_resume(self):
        self.key(1, 100.0)
        self.offset += 60
        self.hotkeys._check_resume()
        self.hotkeys._fire_long_presses(200.0)
        self.assertEqual(self.ran, [])

    def test_a_removed_device_takes_its_hold_with_it(self):
        self.key(1, 100.0)
        self.hotkeys.devices.pop('power')
        self.hotkeys._fire_long_presses(200.0)
        self.assertEqual(self.ran, [])

    def test_an_ungrabbed_power_key_is_left_to_logind(self):
        self.add_device('loose', grabbed=False)
        self.key(1, 100.0, path='loose')
        self.key(0, 100.2, path='loose')
        self.assertEqual(self.ran, [])

    def test_actions_without_a_long_variant_run_short_however_long_held(self):
        self.hotkeys.common_keys = {'power': 'sleep'}
        self.key(1, 100.0)
        self.hotkeys._fire_long_presses(200.0)
        self.key(0, 200.0)
        self.assertEqual(self.ran, ['sleep'])


if __name__ == '__main__':
    unittest.main()
