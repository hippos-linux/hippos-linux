import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'overlays/rootfs/usr/lib/hippos'))
import emulatorlauncher_shadps4 as shad


class ShadPS4ConfigTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runtime = self.root / 'runtime'
        for patcher in (
            mock.patch.multiple(shad, SHADPS4_RUNTIME_DIR=self.runtime, SHADPS4_BUNDLE_DIR=self.root / 'missing',
                                USERDATA=self.root, SHADPS4_ROM_DIR=self.root / 'roms',
                                SHADPS4_SAVES=self.root / 'saves/shadps4',
                                SHADPS4_PATCHES_DIR=self.root / 'shadPS4/patches'),
            mock.patch.object(shad, '_load_effective_hippos_conf', return_value={}),
            mock.patch.object(shad, '_display_resolution_from_conf', return_value=(1920, 1080)),
            mock.patch.object(shad, '_game_bool', return_value=False),
            mock.patch.object(shad, '_game_value', return_value=''),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def config(self, user_dir='shadPS4'):
        return json.loads((self.runtime / user_dir / 'config.json').read_text())

    def test_writes_the_json_config_shadps4_reads(self):
        shad.write_shadps4_config(mock.Mock())
        config = self.config()
        self.assertTrue(config['GPU']['full_screen'])
        self.assertEqual(config['GPU']['full_screen_mode'], 'Fullscreen (Borderless)')
        self.assertEqual((config['GPU']['window_width'], config['GPU']['window_height']), (1920, 1080))
        self.assertEqual(config['General']['install_dirs'], [{'path': str(self.root / 'roms'), 'enabled': True}])
        self.assertEqual(config['General']['home_dir'], str(self.root / 'saves/shadps4'))
        self.assertFalse((self.runtime / 'shadPS4/config.toml').exists())

    def test_patches_are_shared_with_the_desktop_launcher(self):
        shad.write_shadps4_config(mock.Mock())
        patches = self.runtime / 'shadPS4/patches'
        self.assertEqual(patches.readlink(), self.root / 'shadPS4/patches')
        self.assertTrue((self.root / 'shadPS4/patches').is_dir())
        shad.write_shadps4_config(mock.Mock())
        self.assertEqual(patches.readlink(), self.root / 'shadPS4/patches')

    def test_a_stale_patches_link_is_repointed(self):
        patches = self.runtime / 'shadPS4/patches'
        patches.parent.mkdir(parents=True)
        patches.symlink_to(self.root / 'gone')
        shad.write_shadps4_config(mock.Mock())
        self.assertEqual(patches.readlink(), self.root / 'shadPS4/patches')

    def test_patches_are_shared_from_the_portable_user_folder(self):
        (self.runtime / 'user').mkdir(parents=True)
        shad.write_shadps4_config(mock.Mock())
        self.assertEqual((self.runtime / 'user/patches').readlink(), self.root / 'shadPS4/patches')

    def test_an_empty_runtime_patches_folder_is_replaced(self):
        (self.runtime / 'shadPS4/patches').mkdir(parents=True)
        shad.write_shadps4_config(mock.Mock())
        self.assertTrue((self.runtime / 'shadPS4/patches').is_symlink())

    def test_patches_already_in_the_runtime_folder_are_kept(self):
        own = self.runtime / 'shadPS4/patches/shadPS4'
        own.mkdir(parents=True)
        (own / 'files.json').write_text('{}')
        shad.write_shadps4_config(mock.Mock())
        self.assertFalse((self.runtime / 'shadPS4/patches').is_symlink())
        self.assertTrue((own / 'files.json').exists())

    def test_shared_modules_are_used_until_the_user_picks_others(self):
        modules = self.root / 'bios/shadps4/sys_modules'
        modules.mkdir(parents=True)
        (modules / 'lib.sprx').touch()
        shad.write_shadps4_config(mock.Mock())
        config = self.config()
        self.assertEqual(config['General']['sys_modules_dir'], str(modules))
        config['General']['sys_modules_dir'] = '/custom/modules'
        config['GPU']['present_mode'] = 'Fifo'
        (self.runtime / 'shadPS4/config.json').write_text(json.dumps(config))
        shad.write_shadps4_config(mock.Mock())
        self.assertEqual(self.config()['General']['sys_modules_dir'], '/custom/modules')
        self.assertEqual(self.config()['GPU']['present_mode'], 'Fifo')

    def test_modules_path_from_an_old_toml_config_is_kept(self):
        legacy = self.runtime / 'shadPS4/config.toml'
        legacy.parent.mkdir(parents=True)
        legacy.write_text('[General]\nsysModulesPath = "/old/modules"\n')
        shad.write_shadps4_config(mock.Mock())
        self.assertEqual(self.config()['General']['sys_modules_dir'], '/old/modules')

    def test_portable_user_directory_takes_precedence(self):
        (self.runtime / 'user').mkdir(parents=True)
        shad.write_shadps4_config(mock.Mock())
        self.assertTrue(self.config('user')['GPU']['full_screen'])



class ShadPS4GameEbootTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / 'Game.ps4'

    def add_eboot(self, folder):
        (self.game / folder).mkdir(parents=True)
        (self.game / folder / 'eboot.bin').touch()

    def test_eboot_in_the_game_folder(self):
        self.add_eboot('')
        self.assertEqual(shad._game_eboot(self.game), self.game / 'eboot.bin')

    def test_eboot_in_a_title_id_subfolder_skips_update_and_dlc(self):
        for folder in ('CUSA00001-UPDATE', 'CUSA00001-dlc', 'CUSA00001-mods', 'CUSA00001-patch', 'CUSA00001'):
            self.add_eboot(folder)
        self.assertEqual(shad._game_eboot(self.game), self.game / 'CUSA00001' / 'eboot.bin')

    def test_no_eboot(self):
        self.game.mkdir()
        self.assertIsNone(shad._game_eboot(self.game))

if __name__ == '__main__':
    unittest.main()
