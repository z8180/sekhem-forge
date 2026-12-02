import io, os, sys, tarfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import vault


class T(unittest.TestCase):
    def test_roundtrip_and_rejections(self):
        vault.selftest()

    def test_path_traversal_archive_refused(self):
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode='w:gz') as t:
            i = tarfile.TarInfo('../evil.txt'); i.size = 1
            t.addfile(i, io.BytesIO(b'x'))
        import tempfile
        with self.assertRaises(ValueError):
            vault.unpack(b.getvalue(), tempfile.mkdtemp())

    def test_not_a_vault(self):
        with self.assertRaises(ValueError):
            vault.unseal(b'hello' * 20, 'p')


if __name__ == '__main__':
    unittest.main()
