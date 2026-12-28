import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'overlays/rootfs/usr/lib/hippos/hippos-brightness'

MONITOR_EDID = '00ffffffffffff0004723603248b7074' * 8
PANEL_EDID = '00ffffffffffff004c839c4100000000' * 8

STUBS = {
    'xrandr': 'cat "$ROOT/xrandr"',
    'i2ctransfer': 'cat "$ROOT/edid-$2" 2>/dev/null',
    'ddcutil': 'echo "ddcutil $*" >> "$ROOT/calls"\n'
               'case "$*" in *getvcp*) cat "$ROOT/vcp" 2>/dev/null ;; esac',
    'brightnessctl': 'echo "brightnessctl $*" >> "$ROOT/calls"\n'
                     'case "$*" in *" get") cat "$ROOT/backlight" 2>/dev/null ;; *" max") echo 200 ;; esac',
    'hippos-settings': 'echo "settings $*" >> "$ROOT/calls"\n[ "$1" = get ] && echo 40; true',
}


def output(name: str, edid: str, *, primary: bool = False, active: bool = True, panel: bool = False) -> str:
    mode = ' 1920x1080+0+0' if active else ''
    rows = ''.join(f'\t\t{edid[i:i + 32]}\n' for i in range(0, len(edid), 32))
    return (f'{name} connected{" primary" if primary else ""}{mode} (normal left inverted right x axis y axis)\n'
            f'\tEDID: \n{rows}'
            + ('\tConnectorType: Panel \n' if panel else '')
            + '   1920x1080     60.00*+\n')


class BrightnessTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / 'bin').mkdir()
        (self.root / 'run').mkdir()
        for name, body in STUBS.items():
            stub = self.root / 'bin' / name
            stub.write_text(f'#!/bin/sh\n{body}\n')
            stub.chmod(0o755)
        self.adapter(16, '0x0c0500')
        self.adapter(13, '0x030000', MONITOR_EDID)
        (self.root / 'vcp').write_text('VCP 10 C 40 80\n')

    def adapter(self, bus: int, pci_class: str, edid: str = ''):
        device = self.root / f'pci{bus}' / f'i2c-{bus}'
        device.mkdir(parents=True)
        (device.parent / 'class').write_text(pci_class + '\n')
        link = self.root / 'i2c-dev' / f'i2c-{bus}'
        link.mkdir(parents=True)
        (link / 'device').symlink_to(device)
        if edid:
            self.edid(bus, edid)

    def edid(self, bus: int, edid: str):
        (self.root / f'edid-{bus}').write_text(' '.join(f'0x{edid[i:i + 2]}' for i in range(0, len(edid), 2)) + '\n')

    def run_script(self, *args: str, screens: str) -> str:
        (self.root / 'xrandr').write_text('Screen 0: current 1920 x 1080\n' + screens)
        env = {**os.environ, 'ROOT': str(self.root), 'PATH': f'{self.root}/bin:{os.environ["PATH"]}',
               'XDG_RUNTIME_DIR': str(self.root / 'run'), 'I2C_SYSFS': str(self.root / 'i2c-dev')}
        return subprocess.run([str(SCRIPT), *args], env=env, capture_output=True, text=True, check=True).stdout.strip()

    def calls(self) -> list[str]:
        path = self.root / 'calls'
        lines = path.read_text().splitlines() if path.exists() else []
        path.unlink(missing_ok=True)
        return lines

    def test_monitor_is_read_and_set_in_its_own_range(self):
        screens = output('DP-1', MONITOR_EDID, primary=True)
        self.assertEqual(self.run_script('get', screens=screens), '50')
        self.calls()
        self.run_script('set', '75', screens=screens)
        self.assertEqual(self.calls(), ['ddcutil --disable-dynamic-sleep --bus 13 --noverify setvcp 10 60'])

    def test_change_is_relative_and_keeps_the_floor(self):
        screens = output('DP-1', MONITOR_EDID, primary=True)
        self.run_script('change', '+10', screens=screens)
        self.assertEqual(self.calls()[-1], 'ddcutil --disable-dynamic-sleep --bus 13 --noverify setvcp 10 48')
        self.run_script('change', '-90', screens=screens)
        self.assertEqual(self.calls()[-1], 'ddcutil --disable-dynamic-sleep --bus 13 --noverify setvcp 10 1')

    def test_built_in_panel_uses_backlight(self):
        (self.root / 'backlight').write_text('100\n')
        self.edid(13, PANEL_EDID)
        for screens in (output('eDP-1', PANEL_EDID, primary=True), output('DP-2', PANEL_EDID, primary=True, panel=True)):
            self.assertEqual(self.run_script('get', screens=screens), '50')
            self.run_script('set', '30', screens=screens)
            calls = self.calls()
            self.assertIn('brightnessctl -q --class=backlight set 30%', calls)
            self.assertIn('settings set display.brightness 30', calls)
            self.assertFalse([call for call in calls if call.startswith('ddcutil')])

    def test_primary_screen_decides(self):
        (self.root / 'backlight').write_text('200\n')
        panel = output('eDP-1', PANEL_EDID)
        self.assertEqual(self.run_script('get', screens=panel + output('DP-1', MONITOR_EDID, primary=True)), '50')
        self.assertEqual(self.run_script('get', screens=output('eDP-1', PANEL_EDID, primary=True)
                                         + output('DP-1', MONITOR_EDID)), '100')
        self.assertEqual(self.run_script('get', screens=output('eDP-1', PANEL_EDID, active=False)
                                         + output('DP-1', MONITOR_EDID)), '50')

    def test_screen_without_ddc_has_no_brightness_and_is_asked_once(self):
        (self.root / 'vcp').unlink()
        screens = output('HDMI-1', MONITOR_EDID, primary=True)
        self.assertEqual(self.run_script('get', screens=screens), '')
        self.assertEqual(self.run_script('get', screens=screens), '')
        self.assertEqual(sum(call.startswith('ddcutil') for call in self.calls()), 1)

    def test_monitor_that_does_not_answer_is_left_alone_and_found_again(self):
        screens = output('DP-1', MONITOR_EDID, primary=True)
        self.run_script('get', screens=screens)
        answer = (self.root / 'vcp').read_text()
        (self.root / 'vcp').unlink()
        self.calls()
        self.run_script('change', '+10', screens=screens)
        self.assertFalse([call for call in self.calls() if 'setvcp' in call])
        (self.root / 'vcp').write_text(answer)
        (self.root / 'edid-13').unlink()
        self.adapter(14, '0x030000', MONITOR_EDID)
        self.assertEqual(self.run_script('get', screens=screens), '50')
        self.assertIn('--bus 14 ', self.calls()[-1])

    def test_unreadable_monitor_is_not_remembered(self):
        screens = output('DP-1', MONITOR_EDID, primary=True)
        (self.root / 'edid-13').unlink()
        self.assertEqual(self.run_script('get', screens=screens), '')
        self.edid(13, MONITOR_EDID)
        self.assertEqual(self.run_script('get', screens=screens), '50')

    def test_boot_restores_backlight_only_and_looks_for_the_monitor_again(self):
        screens = output('DP-1', MONITOR_EDID, primary=True)
        self.run_script('get', screens=screens)
        self.calls()
        self.run_script('boot', screens=screens)
        self.assertEqual(self.calls(), ['settings get display.brightness', 'brightnessctl -q --class=backlight set 40%'])
        self.assertEqual(list((self.root / 'run').iterdir()), [])


if __name__ == '__main__':
    unittest.main()
