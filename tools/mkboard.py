#!/usr/bin/env python3
"""Pack the stock bdwlan.* BDF files into an ath11k board-2.bin container.

Usage: mkboard.py <dir-with-bdwlan-files> <output-file>

board-2.bin format (drivers/net/wireless/ath/ath11k/{core.c,hw.h}):
  "QCA-ATH11K-BOARD\0" padded to 4 bytes (20 bytes total)
  repeat:
    le32 id = 0 (ATH11K_BD_IE_BOARD)
    le32 len = inner length (name IE + data IE, padded)
    inner:
      le32 id = 0 (BOARD_NAME), le32 len, name bytes, pad to 4
      le32 id = 1 (BOARD_DATA), le32 len, bdf bytes, pad to 4

BDF files: https://github.com/oldcat618/ckb01 (ckb01-ipq8074.7z)
Format/packing approach: https://dangofactory.net (linux/ckb01.git)
"""
import glob
import os
import struct
import sys

MAGIC = b"QCA-ATH11K-BOARD\0"
IE_BOARD = 0
IE_BOARD_NAME = 0
IE_BOARD_DATA = 1
BDF_SIZE = 0x20000  # 128 KiB


def pad4(b):
    return b + b"\x00" * ((4 - len(b) % 4) % 4)


def ie(ie_id, payload):
    return struct.pack("<II", ie_id, len(payload)) + pad4(payload)


def board_entry(name, data):
    inner = ie(IE_BOARD_NAME, name.encode()) + ie(IE_BOARD_DATA, data)
    return ie(IE_BOARD, inner)


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def main():
    if len(sys.argv) != 3:
        print("usage: mkboard.py <dir-with-bdwlan-files> <output-file>",
              file=sys.stderr)
        return 2
    bdfdir, out_path = sys.argv[1], sys.argv[2]

    entries = []
    for p in sorted(glob.glob(os.path.join(bdfdir, "bdwlan.b*"))):
        suffix = os.path.basename(p).split(".b")[-1]
        if not suffix.isdigit():
            continue
        data = read_bytes(p)
        if len(data) != BDF_SIZE:
            print("skip %s (size %d)" % (p, len(data)), file=sys.stderr)
            continue
        entries.append(("bus=ahb,qmi-chip-id=0,qmi-board-id=%s" % suffix, data))
    if not entries:
        print("warning: no numbered bdwlan.b* BDF files found; "
              "packing the default BDF only", file=sys.stderr)

    # The stock DTS says qcom,board-id = <0x08 0x00> and there is no
    # bdwlan.b08, so the vendor default bdwlan.bin is the BDF this device
    # uses. Mainline ath11k asks for qmi-board-id=255, so bind that name
    # (and the bus fallback) to bdwlan.bin as well.
    default_path = os.path.join(bdfdir, "bdwlan.bin")
    if not os.path.exists(default_path):
        print("mkboard: missing %s" % default_path, file=sys.stderr)
        return 1
    default = read_bytes(default_path)
    if len(default) != BDF_SIZE:
        # Numbered entries are size-checked above; the default BDF is
        # the one actually used on this device, so a wrong-sized one
        # must fail loudly instead of being packed silently.
        print("mkboard: %s has size %d, expected %d; refusing to pack it"
              % (default_path, len(default), BDF_SIZE), file=sys.stderr)
        return 1
    entries.insert(0, ("bus=ahb,qmi-chip-id=0,qmi-board-id=255", default))
    entries.append(("bus=ahb", default))

    blob = MAGIC + b"\x00" * ((4 - len(MAGIC) % 4) % 4)
    for name, data in entries:
        blob += board_entry(name, data)

    with open(out_path, "wb") as f:
        f.write(blob)
    print("board-2.bin  %d bytes  entries=%d" % (len(blob), len(entries)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
