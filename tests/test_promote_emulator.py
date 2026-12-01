import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'build/promote-emulator.py'
API = 'https://hippos-linux.org/api/update/'


class PromoteEmulatorTests(unittest.TestCase):
    def test_only_selected_emulator_changes_and_dev_payloads_are_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stable = {'version': '0.7.5', 'channel': 'stable', 'payloads': {
                'rootfs': {'url': API + 'rootfs/amd64-generic/0.7.5'},
                'emulators': {'xenia-canary': {'version': 'old', 'url': API + 'emulator/amd64/xenia-canary/old'},
                              'other': {'version': '1', 'url': API + 'emulator/amd64/other/1'}}}}
            dev = {'version': '0.7.6', 'payloads': {'emulators': {
                'xenia-canary': {'version': 'native', 'url': API + 'emulator-dev/amd64/xenia-canary/native'},
                'other': {'version': '2', 'url': API + 'emulator-dev/amd64/other/2'}},
                'emulator_builds': {'xenia-canary': [{'version': 'future', 'min_os': '0.8.0',
                    'url': API + 'emulator-dev/amd64/xenia-canary/future'}]}}}
            for name, value in [('stable', stable), ('dev', dev)]:
                (root / name).write_text(json.dumps(value))
            subprocess.run([sys.executable, str(SCRIPT), str(root / 'stable'), str(root / 'dev'),
                            'xenia-canary', str(root / 'out'), str(root / 'copies')], check=True)
            result = json.loads((root / 'out').read_text())
            self.assertEqual(result['version'], '0.7.5')
            self.assertEqual(result['payloads']['rootfs'], stable['payloads']['rootfs'])
            self.assertEqual(result['payloads']['emulators']['other'], stable['payloads']['emulators']['other'])
            self.assertEqual(result['payloads']['emulators']['xenia-canary']['url'], API + 'emulator/amd64/xenia-canary/native')
            self.assertEqual(len((root / 'copies').read_text().splitlines()), 2)
            self.assertEqual(result['payloads']['emulator_builds']['xenia-canary'][0]['min_os'], '0.8.0')


if __name__ == '__main__':
    unittest.main()
