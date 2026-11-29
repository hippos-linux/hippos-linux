import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / 'overlays' / 'rootfs' / 'etc' / 'initramfs-tools'
          / 'scripts' / 'init-bottom' / 'hippos-overlay')

IMAGE = {
    'passwd': 'root:x:0:0:root:/root:/bin/bash\nhippos:x:1000:1000::/userdata:/bin/bash\n_greetd:x:990:990::/:/bin/false\n',
    'shadow': 'root:IMAGE:1::::::\nhippos:IMAGE:1::::::\n_greetd:!:1::::::\n',
    'group': 'root:x:0:\nhippos:x:1000:\n_greetd:x:990:\n',
    'gshadow': 'root:*::\nhippos:!::\n_greetd:!::\n',
}


def _account_functions():
    text = SCRIPT.read_text()
    return re.search(r"^AWK_UNION=.*?^merge_accounts\(\) \{.*?^\}", text, re.S | re.M).group(0)


class MergeAccountsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.lower = self.root / '@rootfs' / 'etc'
        self.upper = self.root / 'upper' / 'etc'
        self.lower.mkdir(parents=True)
        self.upper.mkdir(parents=True)
        for name, content in IMAGE.items():
            (self.lower / name).write_text(content)

    def _merge(self):
        script = (f'BTRFS_MNT={self.root}; ROOT_SUBVOL=@rootfs; UPPER={self.root}/upper\n'
                  f'{_account_functions()}\nmerge_accounts\n')
        subprocess.run(['sh', '-c', script], check=True, capture_output=True)

    def test_changed_password_survives_an_update_without_an_upper_passwd(self):
        (self.upper / 'shadow').write_text('root:CHANGED:1::::::\nhippos:CHANGED:1::::::\n')
        self._merge()
        self.assertEqual((self.upper / 'shadow').read_text(),
                         'root:CHANGED:1::::::\nhippos:CHANGED:1::::::\n_greetd:!:1::::::\n')
        self.assertFalse((self.upper / 'passwd').exists())

    def test_shadow_emptied_by_an_earlier_update_is_removed(self):
        (self.upper / 'shadow').write_text('')
        self._merge()
        self.assertFalse((self.upper / 'shadow').exists())

    def test_user_account_in_the_upper_is_kept(self):
        (self.upper / 'passwd').write_text(IMAGE['passwd'] + 'bob:x:1001:1001::/home/bob:/bin/bash\n')
        (self.upper / 'shadow').write_text(IMAGE['shadow'] + 'bob:BOB:1::::::\n')
        self._merge()
        self.assertIn('bob:x:1001:', (self.upper / 'passwd').read_text())
        self.assertIn('bob:BOB:1', (self.upper / 'shadow').read_text())


if __name__ == '__main__':
    unittest.main()
