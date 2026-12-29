import configparser
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'overlays' / 'rootfs' / 'usr' / 'lib' / 'hippos'))

import emulatorlauncher_mupen64plus as mupen
from emulatorlauncher_shared import LaunchContext
from hippos_es_input import ControllerInfo, ESBinding, ESControllerProfile, ESProfiles


def _profile(name='Pad', without=(), **overrides):
    bindings = {
        'a': ('button', 1, 1), 'b': ('button', 0, 1), 'x': ('button', 3, 1), 'y': ('button', 2, 1),
        'start': ('button', 7, 1), 'select': ('button', 6, 1),
        'pageup': ('button', 4, 1), 'pagedown': ('button', 5, 1),
        'l2': ('axis', 2, 1), 'r2': ('axis', 5, 1),
        'up': ('hat', 0, 1), 'right': ('hat', 0, 2), 'down': ('hat', 0, 4), 'left': ('hat', 0, 8),
        'joystick1left': ('axis', 0, -1), 'joystick1up': ('axis', 1, -1),
        'joystick2left': ('axis', 3, -1), 'joystick2up': ('axis', 4, -1),
    } | overrides
    return ESControllerProfile(name, 'guid', '', {
        key: ESBinding(key, *value) for key, value in bindings.items() if key not in without})


class ControlsTests(unittest.TestCase):
    def test_retropad(self):
        controls = mupen._n64_controls(_profile(), n64_pad=False)
        self.assertEqual(controls['A Button'], 'button(0)')
        self.assertEqual(controls['B Button'], 'button(2)')
        self.assertEqual(controls['Z Trig'], 'axis(2+)')
        self.assertEqual(controls['DPad L'], 'hat(0 Left)')
        self.assertEqual(controls['C Button U'], 'button(3) axis(4-)')
        self.assertEqual(controls['C Button D'], 'axis(4+)')
        self.assertEqual(controls['C Button L'], 'axis(3-)')
        self.assertEqual(controls['C Button R'], 'button(1) axis(3+)')
        self.assertEqual(controls['X Axis'], 'axis(0-,0+)')
        self.assertEqual(controls['Y Axis'], 'axis(1-,1+)')
        self.assertEqual(set(controls), set(mupen.N64_CONTROLS))

    def test_inverted_stick(self):
        controls = mupen._n64_controls(_profile(joystick1up=('axis', 1, 1), joystick2up=('axis', 4, 1)), n64_pad=False)
        self.assertEqual(controls['Y Axis'], 'axis(1+,1-)')
        self.assertEqual(controls['C Button U'], 'button(3) axis(4+)')

    def test_pad_without_stick_steers_with_the_dpad(self):
        without = ('joystick1left', 'joystick1up', 'joystick2left', 'joystick2up')
        controls = mupen._n64_controls(_profile(without=without), n64_pad=False)
        self.assertEqual(controls['X Axis'], 'hat(0 Left Right)')
        self.assertEqual(controls['Y Axis'], 'hat(0 Up Down)')
        self.assertEqual(controls['DPad L'], '')

    def test_pad_without_l2_uses_l_for_z(self):
        controls = mupen._n64_controls(_profile(without=('l2',)), n64_pad=False)
        self.assertEqual(controls['Z Trig'], 'button(4)')
        self.assertEqual(controls['L Trig'], '')

    def test_n64_pad(self):
        controls = mupen._n64_controls(_profile(), n64_pad=True)
        self.assertEqual(controls['B Button'], 'button(1)')
        self.assertEqual(controls['Z Trig'], 'button(6)')
        self.assertEqual(controls['C Button D'], 'axis(2+)')


class ConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = self.root / 'mupen64plus.cfg'
        profiles = ESProfiles((_profile(),), None)
        for name, value in (('CONFIG_FILE', self.config), ('SAVES_DIR', self.root), ('_load_es_input_configs', lambda: profiles)):
            patcher = mock.patch.object(mupen, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _written(self, conf=None, system='n64', rom='Game (USA).z64', players=1, **ctx):
        pads = [ControllerInfo(player=n + 1, index=n + 2, guid='guid', name='Pad') for n in range(players)]
        mupen.write_mupen64plus_config(conf or {}, LaunchContext(
            system=system, rom=self.root / rom, emulator='mupen64plus', core='mupen64plus', controllers=pads, **ctx))
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read(self.config)
        return parser

    def test_saves_are_named_after_the_rom(self):
        self.assertEqual(self._written()['Core']['SaveFilename'], '"Game (USA).z64"')

    def test_state_slot(self):
        self.assertEqual(self._written(state_slot='3')['Core']['CurrentStateSlot'], '3')
        self.assertEqual(self._written()['Core']['CurrentStateSlot'], '0')

    def test_slot_past_the_last_one_uses_a_free_slot_then_the_oldest(self):
        for slot in (0, 1, 2, 9):
            (self.root / f'Game (USA).z64.st{slot}').touch()
        self.assertEqual(self._written(state_slot='10')['Core']['CurrentStateSlot'], '3')
        for slot in range(10):
            state = self.root / f'Game (USA).z64.st{slot}'
            state.touch()
            os.utime(state, (1000 - slot, 1000 - slot))
        self.assertEqual(self._written(state_slot='10')['Core']['CurrentStateSlot'], '9')

    def test_options_apply_per_game(self):
        conf = {'n64.mupen64plus_ratio': '4/3', 'n64["Game (USA).z64"].mupen64plus_ratio': '16/9',
                'n64.internalresolution': '4', 'n64.mupen64plus_TextureEnhancement': '5'}
        written = self._written(conf)
        self.assertEqual(written['Video-GLideN64']['AspectRatio'], '2')
        self.assertEqual(written['Video-GLideN64']['UseNativeResolutionFactor'], '4')
        self.assertEqual(written['Video-GLideN64']['txEnhancementMode'], '8')
        self.assertEqual(written['Video-Glide64mk2']['ghq_enht'], '8')

    def test_players_and_empty_ports(self):
        conf = {'n64.mupen64-sensitivity2': '0.5', 'n64.mupen64-deadzone2': '0.1'}
        written = self._written(conf, players=2)
        self.assertEqual(written['Input-SDL-Control2']['device'], '3')
        self.assertEqual(written['Input-SDL-Control2']['AnalogPeak'], '"65536,65536"')
        self.assertEqual(written['Input-SDL-Control2']['AnalogDeadzone'], '"3277,3277"')
        self.assertEqual(written['Input-SDL-Control3']['plugged'], 'False')

    def test_unusable_tuning_values(self):
        written = self._written({'n64.mupen64-sensitivity1': '0', 'n64.mupen64-deadzone1': 'nan'})
        self.assertEqual(written['Input-SDL-Control1']['AnalogPeak'], '"327680,327680"')
        self.assertEqual(written['Input-SDL-Control1']['AnalogDeadzone'], '"328,328"')

    def test_video_plugin(self):
        ctx = LaunchContext(system='n64', rom=self.root / 'a.z64', emulator='mupen64plus', core='mupen64plus')
        fallback = self.root / 'mupen64plus-video-glide64mk2.so'
        self.assertEqual(mupen._video_plugin({}, ctx, self.root), fallback)
        gliden64 = self.root / 'mupen64plus-video-gliden64.so'
        gliden64.touch()
        self.assertEqual(mupen._video_plugin({}, ctx, self.root), gliden64)
        self.assertEqual(mupen._video_plugin({'n64.mupen64plus_video': 'glide64mk2'}, ctx, self.root), fallback)

    def test_no_controller_falls_back_to_the_keyboard(self):
        self.assertEqual(self._written(players=0)['Input-SDL-Control1']['mode'], '2')

    def test_pak_and_transfer_pak_settings_are_kept(self):
        self.config.write_text('[Input-SDL-Control1]\nplugin = 4\n\n[Transferpak]\nGB-rom-1 = "/roms/red.gb"\n')
        written = self._written()
        self.assertEqual(written['Input-SDL-Control1']['plugin'], '4')
        self.assertEqual(written['Input-SDL-Control2']['plugin'], '2')
        self.assertEqual(written['Transferpak']['GB-rom-1'], '"/roms/red.gb"')

    def test_disks(self):
        disk = self.root / 'Game.ndd'
        disk.touch()
        for rom in ('Game.ndd', 'Game.z64'):
            written = self._written(system='n64dd', rom=rom)
            self.assertEqual(written['64DD']['Disk'], f'"{disk}"')
            self.assertTrue(written['64DD']['IPL-ROM'].endswith('64DD_IPL.bin"'))
        self.assertEqual(self._written(rom='Game.z64')['64DD']['Disk'], '""')


if __name__ == '__main__':
    unittest.main()
