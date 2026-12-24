import contextlib
import io
import pathlib
import shutil
import tempfile
import unittest

from verify_debug_references import DEFAULT_REFERENCES, ROOT, verify


class VerifyDebugReferencesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apk = ROOT / 'build/app/outputs/flutter-apk/app-debug.apk'
        if not cls.apk.is_file():
            raise RuntimeError('Primero ejecuta flutter build apk --debug --no-pub')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='rasp-verify-test-')
        self.reference_dir = pathlib.Path(self.temp.name) / 'references'
        shutil.copytree(DEFAULT_REFERENCES, self.reference_dir)
        self.addCleanup(self.temp.cleanup)

    def check(self, apk):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return verify(apk, self.reference_dir)

    def test_actual_apk_and_reference_match(self):
        self.assertTrue(self.check(self.apk))

    def test_outdated_or_missing_reference_is_rejected(self):
        reference = self.reference_dir / 'f07_reference.h'
        reference.write_bytes(reference.read_bytes() + b'// changed\n')
        self.assertFalse(self.check(self.apk))
        reference.unlink()
        self.assertFalse(self.check(self.apk))

    def test_missing_or_invalid_apk_is_rejected(self):
        self.assertFalse(self.check(pathlib.Path(self.temp.name) / 'missing.apk'))
        invalid = pathlib.Path(self.temp.name) / 'invalid.apk'
        invalid.write_bytes(b'not an apk')
        self.assertFalse(self.check(invalid))

    def test_release_reference_matches_release_apk_but_not_debug(self):
        release = ROOT / 'build/app/outputs/flutter-apk/app-release.apk'
        if not release.is_file():
            raise RuntimeError('Primero ejecuta flutter build apk --release --no-pub')
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertTrue(verify(release, DEFAULT_REFERENCES / 'release', 'release'))
            self.assertFalse(verify(self.apk, DEFAULT_REFERENCES / 'release', 'release'))
            self.assertFalse(verify(release, DEFAULT_REFERENCES, 'debug'))


if __name__ == '__main__':
    unittest.main()
