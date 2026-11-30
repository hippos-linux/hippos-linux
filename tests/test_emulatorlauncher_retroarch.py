import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'overlays' / 'rootfs' / 'usr' / 'lib' / 'hippos'))

import emulatorlauncher_retroarch as retroarch
from emulatorlauncher_shared import EmulatorNotInstalled


class MissingRetroArchTests(unittest.TestCase):
    def test_missing_binary_is_reported_as_a_missing_emulator(self):
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(retroarch, 'RETROARCH_BIN', Path(root) / 'bin' / 'retroarch'), \
                mock.patch.object(retroarch, 'find_core') as find_core, \
                self.assertRaises(EmulatorNotInstalled) as raised:
            retroarch.launch_libretro(mock.Mock(core='mgba'))
        find_core.assert_not_called()
        self.assertEqual(raised.exception.package, 'retroarch')


if __name__ == '__main__':
    unittest.main()
