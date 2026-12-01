import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'overlays/rootfs/usr/lib/hippos'))
import emulatorlauncher_xenia as xenia


class XeniaCanaryTests(unittest.TestCase):
    def test_native_config_migrates_settings_and_uses_vulkan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / 'old'
            old.mkdir()
            (old / 'xenia-canary.config.toml').write_text('[GPU]\ngpu = "d3d12"\n[General]\ncustom = true\n')
            with mock.patch.multiple(xenia, XENIA_RUNTIME_DIR=old, XENIA_CONFIG_DIR=root / 'config',
                                     XENIA_LEGACY_CONFIG=old / 'xenia-canary.config.toml',
                                     XENIA_BUNDLE_DIR=root / 'missing', XENIA_CACHE_DIR=root / 'cache',
                                     XENIA_SAVES_DIR=root / 'saves'), \
                 mock.patch.object(xenia, '_load_effective_hippos_conf', return_value={}), \
                 mock.patch.object(xenia, '_game_bool', side_effect=lambda c, x, k, d: d), \
                 mock.patch.object(xenia, '_game_int', side_effect=lambda c, x, k, d: d), \
                 mock.patch.object(xenia, '_game_value', side_effect=lambda c, x, k, d: d):
                xenia._write_xenia_config(SimpleNamespace(rom=Path('game.iso')))
                cfg = xenia._read_toml(root / 'config/xenia-canary.config.toml')
                self.assertEqual(cfg['GPU']['gpu'], 'vulkan')
                self.assertTrue(cfg['General']['custom'])
                self.assertEqual(cfg['Storage']['content_root'], str(root / 'saves'))

    def test_dispatch_keeps_windows_working_until_native_package_is_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'xenia-canary'
            binary.touch()
            with mock.patch.object(xenia, '_require_emulator_bin', return_value=binary), \
                 mock.patch.object(xenia, 'launch_xenia_native', return_value=10), \
                 mock.patch.object(xenia, 'launch_xenia_legacy', return_value=20):
                self.assertEqual(xenia.launch_xenia(mock.Mock()), 20)
                (binary.parent / 'xenia-canary.bin').touch()
                self.assertEqual(xenia.launch_xenia(mock.Mock()), 10)

    def test_package_wrapper_accepts_existing_windows_launcher_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wrapper = root / 'xenia-canary'
            wrapper.write_text((Path(__file__).resolve().parent.parent / 'packages/emulators/xenia-canary/launch-native.sh').read_text())
            wrapper.chmod(0o755)
            binary = root / 'xenia-canary.bin'
            binary.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            binary.chmod(0o755)
            result = subprocess.run([str(wrapper), 'z:/userdata/game name.iso'],
                                    env={**os.environ, 'XENIA_HOME': '/userdata/old runtime'},
                                    text=True, capture_output=True, check=True)
            self.assertEqual(result.stdout.splitlines(),
                             ['--gpu=vulkan', '/userdata/game name.iso', '--storage_root=/userdata/old runtime'])

    def test_native_launch_uses_linux_paths_and_sdl_mapping(self):
        ctx = SimpleNamespace(rom=Path('/userdata/roms/xbox360/test.iso'), controllers=[])
        with mock.patch.object(xenia, '_require_emulator_bin', return_value=Path('/opt/xenia-canary')), \
             mock.patch.object(xenia, '_write_xenia_config', return_value=(Path('/old'), Path('/config'))), \
             mock.patch.object(xenia, '_load_effective_hippos_conf', return_value={}), \
             mock.patch.object(xenia, '_build_game_env', return_value={}), \
             mock.patch.object(xenia, 'generate_sdl_game_controller_config', return_value='mapping'), \
             mock.patch.object(xenia, '_run_game_command', return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(xenia.launch_xenia_native(ctx), 0)
            args = run.call_args
            self.assertEqual(args.args[1], ['/opt/xenia-canary', '--storage_root=/config', str(ctx.rom)])
            self.assertEqual(args.args[2]['SDL_GAMECONTROLLERCONFIG'], 'mapping')
            self.assertNotIn('WINEPREFIX', args.args[2])


if __name__ == '__main__':
    unittest.main()
