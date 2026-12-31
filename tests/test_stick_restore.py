#!/usr/bin/env python3
"""Unit tests for USB-stick settings restore generations.

The boot restore script extracts over a configurable root so these
tests never touch the host /. Stick discovery/mount is skipped by
pointing CKB01_STICK_DIR at a fixture directory.
"""
import hashlib
import io
import os
import subprocess
import tarfile
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESTORE_SCRIPT = os.path.join(REPO, "files", "etc", "init.d", "ckb01-settings")

GENS = (
    "ckb01-settings.tgz",
    "ckb01-settings.tgz.bak",
    "ckb01-settings.tgz.bak2",
    "ckb01-settings.tgz.new",
)


def make_archive(path, marker):
    """Write a minimal settings archive whose network config is `marker`."""
    buf_files = {
        "etc/config/network": f"marker={marker}\n".encode(),
        "etc/passwd": b"root:x:0:0:root:/root:/bin/ash\n",
        "etc/shadow": b"root:x:0:0:99999:7:::\n",
        "etc/ckb01-release": b"test-release\n",
    }
    with tarfile.open(path, "w:gz") as tar:
        for name, data in buf_files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    with open(path, "rb") as f:
        digest = hashlib.md5(f.read()).hexdigest()
    with open(path + ".md5", "w", encoding="ascii") as f:
        f.write(digest + "\n")
    return digest


def sourced_restore_script():
    with open(RESTORE_SCRIPT, encoding="utf-8") as f:
        lines = f.read().splitlines()
    # Drop the rc.common shebang so the functions can be sourced.
    return "\n".join(lines[1:]) + "\n"


class TestStickRestore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.stick = os.path.join(self.tmp.name, "stick")
        self.root = os.path.join(self.tmp.name, "root")
        os.makedirs(self.stick)
        os.makedirs(self.root)
        self.logf = "/tmp/ckb01-settings.log"
        self.sourcef = "/tmp/ckb01-settings.source"
        for path in (self.logf, self.sourcef):
            try:
                os.remove(path)
            except FileNotFoundError:
                pass

    def restore(self):
        script = sourced_restore_script() + "restore_from_stick\n"
        env = os.environ.copy()
        env["CKB01_STICK_DIR"] = self.stick
        env["CKB01_RESTORE_ROOT"] = self.root
        return subprocess.run(
            ["sh", "-c", script],
            capture_output=True, text=True, env=env)

    def restored_marker(self):
        path = os.path.join(self.root, "etc", "config", "network")
        if not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as f:
            return f.read().strip()

    def log_text(self):
        if not os.path.isfile(self.logf):
            return ""
        with open(self.logf, encoding="utf-8") as f:
            return f.read()

    def test_main_archive_is_preferred(self):
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz"), "main")
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz.bak"), "bak")
        res = self.restore()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.restored_marker(), "marker=main")
        self.assertIn("archive ckb01-settings.tgz;", self.log_text())

    def test_interrupted_rotation_restores_bak(self):
        # Power loss after ckb01-save renamed main -> .bak, before
        # promoting .new -> main. A verified .new may also remain;
        # restore follows the same order as the modem path, so .bak
        # (the last completed generation) is used.
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz.bak"), "bak")
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz.bak2"), "bak2")
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz.new"), "new")
        res = self.restore()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.restored_marker(), "marker=bak")
        log = self.log_text()
        self.assertIn("archive ckb01-settings.tgz.bak;", log)
        with open(self.sourcef, encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), "stick")

    def test_md5_mismatch_skips_to_next_generation(self):
        main = os.path.join(self.stick, "ckb01-settings.tgz")
        make_archive(main, "main")
        with open(main + ".md5", "w", encoding="ascii") as f:
            f.write("0" * 32 + "\n")
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz.bak"), "bak")
        res = self.restore()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.restored_marker(), "marker=bak")
        log = self.log_text()
        self.assertIn("md5 mismatch", log)
        self.assertIn("ckb01-settings.tgz unusable", log)
        self.assertIn("archive ckb01-settings.tgz.bak;", log)

    def test_failed_check_tgz_skips_to_next_generation(self):
        bad = os.path.join(self.stick, "ckb01-settings.tgz")
        with tarfile.open(bad, "w:gz") as tar:
            data = b"not-a-settings-archive\n"
            info = tarfile.TarInfo("etc/hostname")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        with open(bad, "rb") as f:
            digest = hashlib.md5(f.read()).hexdigest()
        with open(bad + ".md5", "w", encoding="ascii") as f:
            f.write(digest + "\n")
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz.bak"), "bak")
        res = self.restore()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.restored_marker(), "marker=bak")
        self.assertIn("missing required entry", self.log_text())

    def test_missing_sidecar_is_accepted(self):
        path = os.path.join(self.stick, "ckb01-settings.tgz")
        make_archive(path, "legacy")
        os.remove(path + ".md5")
        res = self.restore()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.restored_marker(), "marker=legacy")

    def test_only_new_candidate_is_restored(self):
        make_archive(os.path.join(self.stick, "ckb01-settings.tgz.new"), "new")
        res = self.restore()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.restored_marker(), "marker=new")
        self.assertIn("archive ckb01-settings.tgz.new;", self.log_text())

    def test_no_usable_archive_fails(self):
        res = self.restore()
        self.assertNotEqual(res.returncode, 0)
        self.assertIsNone(self.restored_marker())
        self.assertIn("no usable settings archive on boot stick", self.log_text())


if __name__ == "__main__":
    unittest.main()
