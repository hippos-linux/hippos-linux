import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / 'overlays' / 'rootfs' / 'usr' / 'lib' / 'hippos'
sys.path.insert(0, str(LIB))

from hippos_tar import extract_tar


def _tar(path, entries):
    with tarfile.open(path, 'w:gz') as tf:
        for name, kind, value in entries:
            info = tarfile.TarInfo(name)
            if kind == 'file':
                info.size = len(value)
                info.mode = 0o755
                tf.addfile(info, io.BytesIO(value))
            elif kind == 'dir':
                info.type = tarfile.DIRTYPE
                tf.addfile(info)
            elif kind == 'hardlink':
                info.type = tarfile.LNKTYPE
                info.linkname = value
                tf.addfile(info)
            elif kind == 'symlink':
                info.type = tarfile.SYMTYPE
                info.linkname = value
                tf.addfile(info)


class ExtractTarTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.archive = self.tmp / 'archive.tar.gz'
        self.dest = self.tmp / 'out' / 'dest'
        self.dest.mkdir(parents=True)

    def test_strips_leading_components(self):
        _tar(self.archive, [('repo-abc/', 'dir', None), ('repo-abc/bin/game', 'file', b'x')])
        extract_tar(self.archive, self.dest, strip=1)
        self.assertEqual((self.dest / 'bin' / 'game').read_bytes(), b'x')
        self.assertTrue((self.dest / 'bin' / 'game').stat().st_mode & 0o100)

    def test_dot_prefixed_archive_strips_like_a_plain_one(self):
        _tar(self.archive, [('./', 'dir', None), ('./repo-abc/bin/game', 'file', b'x')])
        extract_tar(self.archive, self.dest, strip=1)
        self.assertEqual((self.dest / 'bin' / 'game').read_bytes(), b'x')

    def test_link_out_of_the_subdir_is_refused(self):
        _tar(self.archive, [('repo/other/secret', 'file', b's'), ('repo/sub/evil', 'symlink', '../other/secret')])
        with self.assertRaises(tarfile.FilterError):
            extract_tar(self.archive, self.dest, strip=1, subdir='sub')

    def test_keeps_only_the_subdir(self):
        _tar(self.archive, [('repo-abc/cht/nes/a.cht', 'file', b'a'), ('repo-abc/other/b', 'file', b'b')])
        extract_tar(self.archive, self.dest, strip=1, subdir='cht')
        self.assertEqual(sorted(p.name for p in self.dest.rglob('*')), ['a.cht', 'nes'])

    def test_hardlinks_follow_the_stripped_names(self):
        _tar(self.archive, [('pkg/a', 'file', b'data'), ('pkg/b', 'hardlink', 'pkg/a')])
        extract_tar(self.archive, self.dest, strip=1)
        self.assertEqual((self.dest / 'b').read_bytes(), b'data')

    def test_hardlink_to_a_file_outside_the_subdir_gets_its_content(self):
        _tar(self.archive, [('repo/lib/tool', 'file', b'data'), ('repo/cht/tool', 'hardlink', 'repo/lib/tool')])
        self.assertTrue(extract_tar(self.archive, self.dest, strip=1, subdir='cht'))
        self.assertEqual((self.dest / 'tool').read_bytes(), b'data')

    def test_reports_whether_the_subdir_is_in_the_archive(self):
        _tar(self.archive, [('repo/empty/', 'dir', None), ('repo/other/b', 'file', b'b')])
        self.assertTrue(extract_tar(self.archive, self.dest, strip=1, subdir='empty'))
        self.assertFalse(extract_tar(self.archive, self.dest, strip=1, subdir='missing'))

    def test_file_named_like_the_subdir_is_not_the_subdir(self):
        _tar(self.archive, [('repo/cht', 'file', b'not a folder')])
        self.assertFalse(extract_tar(self.archive, self.dest, strip=1, subdir='cht'))

    def test_parent_traversal_is_refused(self):
        _tar(self.archive, [('pkg/ok', 'file', b'x'), ('pkg/../../escaped', 'file', b'x')])
        with self.assertRaises(tarfile.FilterError):
            extract_tar(self.archive, self.dest, strip=1)
        self.assertFalse((self.tmp / 'escaped').exists())
        self.assertFalse((self.tmp / 'out' / 'escaped').exists())

    def test_symlink_out_of_the_destination_is_refused(self):
        _tar(self.archive, [('pkg/link', 'symlink', '/etc')])
        with self.assertRaises(tarfile.FilterError):
            extract_tar(self.archive, self.dest, strip=1)
        self.assertFalse((self.dest / 'link').is_symlink())

    def test_symlink_inside_the_destination_is_kept(self):
        _tar(self.archive, [('pkg/real', 'file', b'x'), ('pkg/alias', 'symlink', 'real')])
        extract_tar(self.archive, self.dest, strip=1)
        self.assertEqual((self.dest / 'alias').read_bytes(), b'x')


if __name__ == '__main__':
    unittest.main()
