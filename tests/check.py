"""Offline checks using disposable directories and key material, no device required."""

import os
import secrets
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import opera as m


class Tests(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(m.slots("4, 1-2,01"), ["01", "02", "04"])
        self.assertEqual(m.package("04"), "com.opera.browser.clone04")
        for value in ["0", "-3", "100", "3-2", "all", "4,", "1;echo"]:
            with self.assertRaises(ValueError):
                m.slots(value)

    def test_names(self):
        import json
        with tempfile.TemporaryDirectory(dir=m.WORK) as temp:
            with patch.object(m, "REG", Path(temp) / "instances.json"):
                reg = {"instances": {}}
                m.set_name(reg, "06", "Work")
                m.remember(reg, "06", 99, "106", 12345)
                saved = json.loads(m.REG.read_text())
                self.assertEqual(m.display(saved, "06"), "Opera 06  |  Work")
                self.assertEqual(saved["instances"]["06"]["package"], m.package("06"))
                m.set_name(saved, "06", "-")
                self.assertEqual(m.display(saved, "06"), "Opera 06")
        with patch.object(m, "adb", return_value="mCurrentFocus=Window{abc u0 com.opera.browser.clone06/com.opera.Opera}"):
            self.assertEqual(m.read_focus({"06"}), "06")
            self.assertIsNone(m.read_focus({"04"}))
        self.assertEqual(m.one_slot("6", {"06"}), "06")
        with self.assertRaises(ValueError):
            m.one_slot("7", {"06"})

    def test_input(self):
        with self.assertRaises(ValueError):
            m.source(Path("example.apkm"))
        with self.assertRaises(Exception):
            m.manifest(bytes(88), "04")
        for apk in m.CACHE.glob("*.apk"):
            code, version, _ = m.source(apk)
            with zipfile.ZipFile(apk) as z:
                raw = z.read("AndroidManifest.xml")
                for slot in ["01", "04", "99"]:
                    xml = m.manifest(raw, slot)
                    self.assertIn(
                        (m.package(slot) + ".FileProvider").encode("utf-16le"), xml
                    )
                    self.assertIn(("Opera " + slot).encode("utf-16le"), xml)

    def test_builds(self):
        builds = list(m.BUILDS.glob("Opera-*.apk"))
        if not builds:
            self.skipTest("No local builds")
        for apk in builds:
            _, slot, _, code = apk.stem.split("-")
            m.verify(apk, slot, int(code), m.registry()["signer"])
            with self.assertRaises(ValueError):
                m.source(apk)

    def test_restore(self):
        with tempfile.TemporaryDirectory(dir=m.WORK.resolve()) as folder:
            try:
                os.chdir(folder)
                m.WORK.mkdir()
                m.init()
                key = m.registry()["signer"]
                password = secrets.token_hex(18)
                archive = m.backup(password).resolve()
                with self.assertRaises(ValueError):
                    m.init()
                with self.assertRaises(ValueError):
                    m.restore(archive, password)
                dest = Path(folder) / "restore"
                dest.mkdir()
                os.chdir(dest)
                m.WORK.mkdir()
                with self.assertRaises(RuntimeError):
                    m.restore(archive, "badpassword")
                m.restore(archive, password)
                self.assertEqual(key, m.registry()["signer"])
                m.PASS.rename("moved.local")
                with self.assertRaises(ValueError):
                    m.registry()
            finally:
                os.chdir(m.ROOT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
