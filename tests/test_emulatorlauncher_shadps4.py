import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'overlays/rootfs/usr/lib/hippos'))
import emulatorlauncher_shadps4 as shad


class ShadPS4ConfigTests(unittest.TestCase):
    def test_runtime_config_fullscreen_and_shared_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / 'runtime'
            bios = root / 'bios/shadps4/sys_modules'
            bios.mkdir(parents=True)
            (bios / 'lib.sprx').touch()
            legacy = root / 'old/user/config.toml'
            legacy.parent.mkdir(parents=True)
            legacy.write_text('[General]\nuserName = "old"\n')
            with mock.patch.multiple(shad, SHADPS4_RUNTIME_DIR=runtime, SHADPS4_BUNDLE_DIR=root / 'missing',
                                    SHADPS4_TOML=legacy, USERDATA=root, SHADPS4_SAVES=root / 'saves',
                                    SHADPS4_ROM_DIR=root / 'roms'), \
                 mock.patch.object(shad, '_load_effective_hippos_conf', return_value={}), \
                 mock.patch.object(shad, '_display_resolution_from_conf', return_value=(1920, 1080)), \
                 mock.patch.object(shad, '_game_bool', return_value=False), \
                 mock.patch.object(shad, '_game_value', return_value=''):
                shad.write_shadps4_config(mock.Mock())
                config = shad._read_toml(runtime / 'shadPS4/config.toml')
                self.assertTrue(config['GPU']['Fullscreen'])
                self.assertEqual(config['General']['sysModulesPath'], str(bios))
                config['General']['sysModulesPath'] = '/custom/modules'
                shad._write_toml(runtime / 'shadPS4/config.toml', config)
                shad.write_shadps4_config(mock.Mock())
                self.assertEqual(shad._read_toml(runtime / 'shadPS4/config.toml')['General']['sysModulesPath'], '/custom/modules')

    def test_portable_user_directory_takes_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / 'runtime'
            (runtime / 'user').mkdir(parents=True)
            with mock.patch.multiple(shad, SHADPS4_RUNTIME_DIR=runtime, SHADPS4_BUNDLE_DIR=root / 'missing',
                                    SHADPS4_TOML=root / 'old.toml', USERDATA=root, SHADPS4_SAVES=root / 'saves',
                                    SHADPS4_ROM_DIR=root / 'roms'), \
                 mock.patch.object(shad, '_load_effective_hippos_conf', return_value={}), \
                 mock.patch.object(shad, '_display_resolution_from_conf', return_value=None), \
                 mock.patch.object(shad, '_game_bool', return_value=False), \
                 mock.patch.object(shad, '_game_value', return_value=''):
                shad.write_shadps4_config(mock.Mock())
                self.assertTrue(shad._read_toml(runtime / 'user/config.toml')['GPU']['Fullscreen'])


if __name__ == '__main__':
    unittest.main()
