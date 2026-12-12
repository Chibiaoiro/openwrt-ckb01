#!/usr/bin/env python3
"""Unit tests for the build tools in tools/.

Run from the repository root:  python3 -m unittest discover -s tests

Stdlib only. The OpenWrt tree and the CKB01 hardware are replaced by
small synthetic fixtures built in a temporary directory.
"""
import os
import struct
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(REPO, "tools")


def run_tool(name, *args):
    return subprocess.run(
        [sys.executable, os.path.join(TOOLS, name), *args],
        capture_output=True, text=True)


def pad4_len(n):
    return (4 - n % 4) % 4


def parse_board2(data):
    """Decode a board-2.bin blob into {board_name: payload}."""
    if data[:17] != b"QCA-ATH11K-BOARD\0":
        raise AssertionError("bad board-2.bin magic")
    assert data[17:20] == b"\x00" * 3, "magic not padded to 4 bytes"
    entries = {}
    off = 20
    while off < len(data):
        ie_id, length = struct.unpack_from("<II", data, off)
        assert ie_id == 0, "outer IE id != BOARD"
        off += 8
        inner = data[off:off + length]
        off += length + pad4_len(length)
        n_id, n_len = struct.unpack_from("<II", inner, 0)
        assert n_id == 0, "inner IE id != BOARD_NAME"
        name = inner[8:8 + n_len].decode()
        o2 = 8 + n_len + pad4_len(n_len)
        d_id, d_len = struct.unpack_from("<II", inner, o2)
        assert d_id == 1, "inner IE id != BOARD_DATA"
        entries[name] = inner[o2 + 8:o2 + 8 + d_len]
    return entries


BDF_SIZE = 0x20000


def bdf_bytes(fill):
    return bytes([fill]) * BDF_SIZE


class TestMkboard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bdfdir = os.path.join(self.tmp.name, "bdf")
        os.makedirs(self.bdfdir)

    def write(self, name, data):
        with open(os.path.join(self.bdfdir, name), "wb") as f:
            f.write(data)

    def pack(self):
        out = os.path.join(self.tmp.name, "board-2.bin")
        res = run_tool("mkboard.py", self.bdfdir, out)
        self.assertEqual(res.returncode, 0, res.stderr)
        with open(out, "rb") as f:
            return parse_board2(f.read())

    def test_packs_default_and_numbered(self):
        default, b08 = bdf_bytes(0xAA), bdf_bytes(0xBB)
        self.write("bdwlan.bin", default)
        self.write("bdwlan.b08", b08)
        self.write("bdwlan.b99", b"too small")  # must be skipped
        entries = self.pack()
        self.assertEqual(
            entries["bus=ahb,qmi-chip-id=0,qmi-board-id=255"], default)
        # The numeric suffix is preserved verbatim ("08", not "8"):
        # that is the name ath11k matched on the real device.
        self.assertEqual(
            entries["bus=ahb,qmi-chip-id=0,qmi-board-id=08"], b08)
        self.assertEqual(entries["bus=ahb"], default)
        self.assertNotIn("bus=ahb,qmi-chip-id=0,qmi-board-id=99", entries)

    def test_default_only_warns_but_packs(self):
        self.write("bdwlan.bin", bdf_bytes(0x01))
        entries = self.pack()
        self.assertEqual(list(entries), [
            "bus=ahb,qmi-chip-id=0,qmi-board-id=255", "bus=ahb"])

    def test_wrong_size_default_is_rejected(self):
        self.write("bdwlan.bin", b"short")
        res = run_tool("mkboard.py", self.bdfdir,
                       os.path.join(self.tmp.name, "board-2.bin"))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("refusing to pack", res.stderr)

    def test_missing_default_is_rejected(self):
        res = run_tool("mkboard.py", self.bdfdir,
                       os.path.join(self.tmp.name, "board-2.bin"))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("missing", res.stderr)

    def test_usage_error(self):
        self.assertNotEqual(run_tool("mkboard.py").returncode, 0)


# ---------------------------------------------------------------------------
# apply_wifi fixtures (minimal tree matching the strings the tool patches)

OLD_PARTITIONS = ('\t\tpartitions {\n'
                  '\t\t\tcompatible = "qcom,smem-part";\n'
                  '\t\t};')

DTS_FIXTURE = ('#include "ipq8074.dtsi"\n'
               '/ {\n'
               '\tflash {\n'
               + OLD_PARTITIONS + '\n'
               '\t};\n'
               '};\n')

CALDATA_OLD = ('\tarcadyan,aw1000|\\\n'
               '\tbuffalo,wxr-5950ax12|\\\n'
               '\tcmcc,rm2-6|\\\n'
               '\tcompex,wpq873|\\\n'
               '\tedgecore,eap102|\\\n'
               '\tedimax,cax1800|\\\n'
               '\tlinksys,mx5300|\\\n'
               '\tnetgear,wax218|\\\n'
               '\tredmi,ax6|\\\n'
               '\txiaomi,ax3600|\\\n'
               '\txiaomi,ax9000|\\\n'
               '\tyuncore,ax880|\\\n'
               '\tzte,mf269)\n'
               '\t\tcaldata_extract "0:art" 0x1000 0x20000\n'
               '\t\t;;\n')

CALDATA_FIXTURE = '#!/bin/sh\ncase "$board" in\n' + CALDATA_OLD + 'esac\n'

MK_OLD = ('\tDEVICE_DTS_CONFIG := config@hk09\n'
          '\tSOC := ipq8072\n'
          '\tDEVICE_PACKAGES := kmod-mhi-pci-generic kmod-mhi-net '
          'kmod-mhi-wwan-ctrl\n'
          'endef\n'
          'TARGET_DEVICES += oppo_ckb01')

MK_FIXTURE = 'define Device/oppo_ckb01\n' + MK_OLD + '\n'


class TestApplyWifi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tree = os.path.join(self.tmp.name, "openwrt")
        files = {
            "target/linux/qualcommax/dts/ipq8072-ckb01.dts": DTS_FIXTURE,
            "target/linux/qualcommax/ipq807x/base-files/etc/hotplug.d/"
            "firmware/11-ath11k-caldata": CALDATA_FIXTURE,
            "target/linux/qualcommax/image/ipq807x.mk": MK_FIXTURE,
        }
        self.paths = {}
        for rel, content in files.items():
            path = os.path.join(self.tree, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.paths[rel] = path
        self.board = os.path.join(self.tmp.name, "board-2.bin")
        with open(self.board, "wb") as f:
            f.write(b"BOARD-V1")
        self.pkg_board = os.path.join(
            self.tree, "package/firmware/ckb01-wifi/files/board-2.bin")

    def snapshot(self):
        snap = {}
        for rel, path in self.paths.items():
            with open(path, encoding="utf-8") as f:
                snap[rel] = f.read()
        if os.path.isfile(self.pkg_board):
            with open(self.pkg_board, "rb") as f:
                snap["pkg_board"] = f.read()
        else:
            snap["pkg_board"] = None
        return snap

    def apply(self, *extra):
        res = run_tool("apply_wifi.py", self.tree, self.board, *extra)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        return res

    def test_applies_all_steps(self):
        self.apply()
        dts = self.snapshot()[
            "target/linux/qualcommax/dts/ipq8072-ckb01.dts"]
        self.assertNotIn('#include "ipq8074.dtsi"', dts)
        self.assertIn('label = "0:ART"', dts)
        self.assertIn("qcom,ath11k-fw-memory-mode = <1>;", dts)
        self.assertIn("oppo,ckb01)", self.snapshot()[
            "target/linux/qualcommax/ipq807x/base-files/etc/hotplug.d/"
            "firmware/11-ath11k-caldata"])
        self.assertIn("ckb01-wifi", self.snapshot()[
            "target/linux/qualcommax/image/ipq807x.mk"])
        self.assertEqual(self.snapshot()["pkg_board"], b"BOARD-V1")

    def test_idempotent_and_refreshes_board(self):
        self.apply()
        before = self.snapshot()
        self.apply()
        self.assertEqual(before, self.snapshot(),
                         "second run must not change anything")
        # A newer board file must replace the packed copy, not be
        # silently ignored because the package already exists.
        with open(self.board, "wb") as f:
            f.write(b"BOARD-V2")
        self.apply()
        after = self.snapshot()
        self.assertEqual(after["pkg_board"], b"BOARD-V2")
        for rel in self.paths:
            self.assertEqual(before[rel], after[rel],
                             f"{rel} changed on board refresh")

    def test_dry_run_changes_nothing(self):
        before = self.snapshot()
        self.apply("--dry-run")
        self.assertEqual(before, self.snapshot())
        self.assertFalse(os.path.exists(
            os.path.join(self.tree, "package/firmware/ckb01-wifi")))

    def test_usage_error(self):
        self.assertNotEqual(run_tool("apply_wifi.py").returncode, 0)


# ---------------------------------------------------------------------------
# mk_initramfs_list: synthetic ELF64-LE fixtures

def make_elf(path, needed=()):
    """Write a minimal ELF64-LE binary with the given DT_NEEDED sonames."""
    strtab = b"\0" + b"".join(n.encode() + b"\0" for n in needed)
    offsets, off = [], 1
    for n in needed:
        offsets.append(off)
        off += len(n) + 1
    dynoff = 64 + 2 * 56                       # ehdr + 2 program headers
    ndyn = len(offsets) + 3                    # NEEDEDs + STRTAB/STRSZ/NULL
    stroff = dynoff + ndyn * 16
    filesz = stroff + len(strtab)
    dyn = b"".join(
        struct.pack("<qQ", tag, val)
        for tag, val in [(1, o) for o in offsets]
        + [(5, 0x400000 + stroff), (10, len(strtab)), (0, 0)])
    ehdr = bytearray(64)
    ehdr[0:4] = b"\x7fELF"
    ehdr[4] = 2                                # ELFCLASS64
    ehdr[5] = 1                                # ELFDATA2LSB
    ehdr[6] = 1                                # EV_CURRENT
    struct.pack_into("<HHI", ehdr, 16, 2, 183, 1)   # EXEC, AARCH64, ver
    struct.pack_into("<Q", ehdr, 24, 0x400000)      # e_entry
    struct.pack_into("<Q", ehdr, 32, 64)            # e_phoff
    struct.pack_into("<HHH", ehdr, 52, 64, 56, 2)   # ehsize/phentsize/phnum
    ph_load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000,
                          filesz, filesz, 0x1000)
    ph_dyn = struct.pack("<IIQQQQQQ", 2, 6, dynoff, 0x400000 + dynoff,
                         0x400000 + dynoff, len(dyn), len(dyn), 8)
    with open(path, "wb") as f:
        f.write(bytes(ehdr) + ph_load + ph_dyn + dyn + strtab)
    assert os.path.getsize(path) == filesz


class TestMkInitramfsList(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.rootfs = os.path.join(self.tmp.name, "rootfs")
        os.makedirs(os.path.join(self.rootfs, "bin"))
        os.makedirs(os.path.join(self.rootfs, "lib"))
        make_elf(os.path.join(self.rootfs, "bin/busybox"),
                 needed=["libc.so", "libgcc_s.so.1"])
        make_elf(os.path.join(self.rootfs, "lib/libc.so"))
        make_elf(os.path.join(self.rootfs, "lib/libgcc_s.so.1"))
        self.squashfs = os.path.join(self.tmp.name, "rootfs.squashfs")
        with open(self.squashfs, "wb") as f:
            f.write(b"hsqs")
        self.init = os.path.join(self.tmp.name, "init")
        with open(self.init, "w") as f:
            f.write("#!/bin/sh\n")

    def run_list(self):
        return run_tool("mk_initramfs_list.py", self.rootfs,
                        self.squashfs, self.init)

    def test_closure_and_loader(self):
        with open(os.path.join(self.rootfs, "lib/ld-musl-aarch64.so.1"),
                  "wb") as f:
            f.write(b"")
        res = self.run_list()
        self.assertEqual(res.returncode, 0, res.stderr)
        # The tool runs on Linux in production; normalize separators
        # so the test also passes on Windows hosts.
        lines = res.stdout.replace("\\", "/").splitlines()
        self.assertTrue(any(l.startswith("file /lib/libc.so ")
                            for l in lines))
        self.assertTrue(any(l.startswith("file /lib/libgcc_s.so.1 ")
                            for l in lines))
        self.assertTrue(any(l.startswith(
            "slink /lib/ld-musl-aarch64.so.1 libc.so") for l in lines))
        self.assertTrue(any("file /rootfs.squashfs" in l for l in lines))

    def test_loader_name_derived_from_rootfs(self):
        with open(os.path.join(self.rootfs, "lib/ld-musl-riscv64.so.1"),
                  "wb") as f:
            f.write(b"")
        res = self.run_list()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("slink /lib/ld-musl-riscv64.so.1 libc.so",
                      res.stdout)

    def test_missing_loader_fails(self):
        res = self.run_list()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("ld-musl", res.stderr)

    def test_unresolved_library_fails(self):
        make_elf(os.path.join(self.rootfs, "bin/busybox"),
                 needed=["libnope.so.1"])
        with open(os.path.join(self.rootfs, "lib/ld-musl-aarch64.so.1"),
                  "wb") as f:
            f.write(b"")
        res = self.run_list()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("unresolved", res.stderr)

    def test_usage_error(self):
        self.assertNotEqual(run_tool("mk_initramfs_list.py").returncode, 0)


if __name__ == "__main__":
    unittest.main()
