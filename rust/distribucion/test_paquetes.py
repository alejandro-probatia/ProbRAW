"""Small offline regression tests. No signing material or installed applications."""

import plistlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ensamblar import MANIFEST, VERSION, seal, verify
from macos import minimum_os, plist


class PackageTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.base = Path(workspace.name) / "Prueba ñ"
        self.base.mkdir()
        self.target = self.base / "probraw"
        self.target.write_bytes(b"fixture")
        self.rows = seal(self.base)
        self.manifest = self.base / MANIFEST

    def test_move(self):
        new = self.base.rename(self.base.with_name("Nueva ubicación"))
        self.assertEqual(self.rows, verify(new))

    def test_insert(self):
        (self.base / "extra").write_bytes(b"unexpected")
        with self.assertRaises(RuntimeError):
            verify(self.base)

    def test_change(self):
        self.target.write_bytes(b"altered")
        with self.assertRaises(RuntimeError):
            verify(self.base)

    def test_delete(self):
        self.target.unlink()
        with self.assertRaises(RuntimeError):
            verify(self.base)

    def test_duplicate(self):
        self.manifest.write_bytes(self.manifest.read_bytes() * 2)
        with self.assertRaises(RuntimeError):
            verify(self.base)

    def test_unexpected_content(self):
        for filename in (
            "app.py",
            "libpython3.so",
            "python.exe",
            "example.pfx",
            "example.pem",
            "sample.NEF",
        ):
            with self.subTest(filename=filename):
                f = self.base / filename
                f.write_bytes(b"synthetic fixture")
                with self.assertRaises(RuntimeError):
                    seal(self.base)
                f.unlink()

    def test_outside_tree(self):
        self.manifest.write_bytes(
            self.manifest.read_bytes().replace(b"  probraw", b"  ../probraw")
        )
        with self.assertRaises(RuntimeError):
            verify(self.base)

    def test_macos_metadata(self):
        metadata = plistlib.loads(plistlib.dumps(plist("13.0")))
        self.assertEqual(metadata["CFBundleExecutable"], "probraw-ui")
        self.assertEqual(metadata["CFBundleVersion"], VERSION)
        self.assertEqual(metadata["LSMinimumSystemVersion"], "13.0")
        self.assertTrue(metadata["NSHighResolutionCapable"])

    def test_minimum_from_load_commands(self):
        with patch(
            "macos.output",
            side_effect=["minos 10.15", "minos 13.2.1", "minos 12.0\nminos 13.3"],
        ):
            self.assertEqual(minimum_os([self.target] * 3), "13.3")
        with (
            patch("macos.output", return_value="sdk 14.0"),
            self.assertRaises(RuntimeError),
        ):
            minimum_os([self.target])


if __name__ == "__main__":
    unittest.main()
