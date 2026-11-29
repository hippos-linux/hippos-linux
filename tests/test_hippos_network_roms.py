import importlib.machinery
import importlib.util
import re
import subprocess
import sys
import unittest
from pathlib import Path

HIPPOS_LIB = Path(__file__).resolve().parent.parent / 'overlays' / 'rootfs' / 'usr' / 'lib' / 'hippos'
sys.path.insert(0, str(HIPPOS_LIB))


def _load(name: str, file_name: str):
    loader = importlib.machinery.SourceFileLoader(name, str(HIPPOS_LIB / file_name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = module
    loader.exec_module(module)
    return module


sm = _load('hippos_storage_manager_network', 'hippos-storage-manager')
discover = _load('hippos_network_roms_discover', 'hippos-network-roms-discover')


def _bash_cifs_mount(source: str) -> tuple[str, str]:
    script = (HIPPOS_LIB / 'mount-network-roms').read_text()
    unc = re.search(r'^\s*(unc=.*)$', script, re.M).group(1)
    label = re.search(r'^\s*(label=.*tr .*)$', script, re.M).group(1)
    out = subprocess.run(
        ['bash', '-c', f'source_name="$1"; share_path="${{source_name#cifs://}}"; {unc}; {label}; '
                       'printf "%s\\n%s\\n" "${unc}" "/media/${label}"', '_', source],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    return out[0], out[1]


class NetworkShareNameTests(unittest.TestCase):
    def test_share_name_with_spaces_stays_one_config_field(self):
        source = sm.normalize_network_source('smb://nas/Retro Games')
        self.assertEqual(source, 'cifs://nas/Retro%20Games')
        self.assertEqual(sm.network_share(source), source)
        self.assertEqual(sm.network_options(source), [])

    def test_already_encoded_and_windows_style_addresses_match(self):
        for address in ('smb://nas/Retro%20Games', r'\\nas\Retro Games', 'cifs://nas/Retro Games'):
            self.assertEqual(sm.normalize_network_source(address), 'cifs://nas/Retro%20Games')

    def test_discovered_share_keeps_its_real_name(self):
        uri = discover.cifs_uri('nas', 'Jeux & ROMs')
        self.assertEqual(uri, 'cifs://nas/Jeux%20%26%20ROMs')
        candidate = discover.Candidate(uri, 'Jeux & ROMs', 'smbclient')
        self.assertEqual((candidate.host, candidate.smb_share), ('nas', 'Jeux & ROMs'))

    def test_mount_script_mounts_the_real_share_where_the_ui_looks(self):
        source = 'cifs://nas/Jeux%20%26%20ROMs'
        unc, mount_point = _bash_cifs_mount(source)
        self.assertEqual(unc, '//nas/Jeux & ROMs')
        self.assertEqual(mount_point, str(sm.network_mount_path(source)))

    def test_percent_sign_that_is_not_an_escape_is_kept(self):
        self.assertEqual(_bash_cifs_mount('cifs://nas/100%Fun')[0], '//nas/100%Fun')


if __name__ == '__main__':
    unittest.main()
