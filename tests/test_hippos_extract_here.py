import importlib.machinery
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / 'overlays' / 'rootfs' / 'usr' / 'lib' / 'hippos'


def _load():
    loader = importlib.machinery.SourceFileLoader('hippos_extract_here', str(LIB / 'hippos-extract-here'))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = module
    loader.exec_module(module)
    return module


extract = _load()


class CommandTests(unittest.TestCase):
    def test_7z_never_prompts_and_extracts_next_to_archive(self):
        command = extract.extract_command(Path('/userdata/Downloads/game.7z'))
        self.assertEqual(command[:2], ['7z', 'x'])
        self.assertIn('-p', command)
        self.assertIn('-aou', command)
        self.assertIn('-o/userdata/Downloads', command)

    def test_password_is_passed_to_7z(self):
        self.assertIn('-psecret', extract.extract_command(Path('/a/b.zip'), 'secret'))

    def test_compressed_tarballs_use_tar(self):
        for name in ('x.tar.gz', 'x.TGZ', 'x.tar.zst', 'x.tar.xz'):
            self.assertEqual(extract.extract_command(Path('/d') / name)[:2], ['tar', '-xf'])

    def test_last_percent(self):
        self.assertEqual(extract.last_percent(b'  3% 1\x08\x08\x08 47% 2 - file'), 47)
        self.assertIsNone(extract.last_percent(b'\x08\x08'))

    def test_error_summary_keeps_error_lines(self):
        stderr = 'noise\nERROR: There is not enough space on the disk : big.iso\nmore noise\n'
        self.assertIn('not enough space', extract.error_summary(stderr))


@unittest.skipUnless(shutil.which('7z'), '7z not installed')
class ExtractionTests(unittest.TestCase):
    def run_extraction(self, archive, password=''):
        done = threading.Event()
        result = {}

        def on_done(code, stderr):
            result.update(code=code, stderr=stderr)
            done.set()

        extract.Extraction(archive, lambda _p: None, on_done).start(password)
        self.assertTrue(done.wait(30))
        return result

    def test_extracts_and_keeps_existing_files(self):
        folder = Path(tempfile.mkdtemp())
        (folder / 'a.txt').write_text('new')
        subprocess.run(['7z', 'a', str(folder / 'x.7z'), str(folder / 'a.txt')], check=True,
                       stdout=subprocess.DEVNULL)
        (folder / 'a.txt').write_text('mine')
        self.assertEqual(self.run_extraction(folder / 'x.7z')['code'], 0)
        self.assertEqual((folder / 'a.txt').read_text(), 'mine')
        self.assertEqual(len(list(folder.glob('a*.txt'))), 2)

    def test_encrypted_archive_reports_wrong_password_instead_of_prompting(self):
        folder = Path(tempfile.mkdtemp())
        (folder / 'a.txt').write_text('x')
        subprocess.run(['7z', 'a', '-pkey', '-mhe=on', str(folder / 'x.7z'), str(folder / 'a.txt')],
                       check=True, stdout=subprocess.DEVNULL)
        (folder / 'a.txt').unlink()
        result = self.run_extraction(folder / 'x.7z')
        self.assertNotEqual(result['code'], 0)
        self.assertIn(extract.WRONG_PASSWORD, result['stderr'])
        self.assertEqual(self.run_extraction(folder / 'x.7z', 'key')['code'], 0)
        self.assertTrue((folder / 'a.txt').exists())


if __name__ == '__main__':
    unittest.main()
