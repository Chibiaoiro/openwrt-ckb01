#!/usr/bin/env python3
"""Port CKB01 to the qosmio 6.6 NSS tree (~/openwrt-nss).

Idempotent.  Run inside the build VM:  python3 apply_nss.py [--dry-run]

Steps
  1. target/linux/qualcommax/files/arch/arm64/boot/dts/qcom/ipq8072-ckb01.dts
     (canonical copy in ~/ckb01/dts/ipq8072-ckb01-nss.dts)
     - fixed 11 partitions (0:ART) instead of qcom,smem-part
     - includes ipq8074-nss.dtsi
     - qca-ssdk switch + qcom,nss-dp ports (6.6 binding, not the 6.18 DSA one)
  2. target/linux/qualcommax/image/ipq807x.mk: Device/oppo_ckb01
  3. .../ipq807x/base-files/etc/hotplug.d/firmware/11-ath11k-caldata
     - oppo,ckb01: caldata_extract "0:ART" 0x1000 0x20000
  4. package/firmware/ckb01-wifi (board-2.bin -> ath11k/IPQ8074/hw2.0/)
  5. target/linux/qualcommax/config-6.6: pin the symbols added by the qca
     skb_recycler patch (0981-1).  Without them kconfig stops on a new prompt
     during syncconfig and target/linux fails with "Error 1".
"""
import os
import shutil
import sys

TREE = os.path.expanduser("~/openwrt-nss")
DTS_SRC = os.path.expanduser("~/ckb01/dts/ipq8072-ckb01-nss.dts")
PKG_MK = os.path.expanduser("~/ckb01/wifi/ckb01-wifi.Makefile")
BOARD = os.path.expanduser("~/ckb01/wifi/board-oppo_ckb01.ipq8074")
DRY = "--dry-run" in sys.argv

DTS_DST = os.path.join(TREE, "target/linux/qualcommax/files/arch/arm64/boot/dts/qcom/ipq8072-ckb01.dts")
IPQ807X_MK = os.path.join(TREE, "target/linux/qualcommax/image/ipq807x.mk")
CALDATA = os.path.join(TREE, "target/linux/qualcommax/ipq807x/base-files/etc/hotplug.d/firmware/11-ath11k-caldata")
PKG_DIR = os.path.join(TREE, "package/firmware/ckb01-wifi")

DEVICE_BLOCK = """
define Device/oppo_ckb01
\t$(call Device/FitImage)
\tDEVICE_VENDOR := OPPO
\tDEVICE_MODEL := CKB01
\tDEVICE_ALT0_VENDOR := Softbank
\tDEVICE_ALT0_MODEL := AirTerminal 5
\tDEVICE_DTS_CONFIG := config@hk09
\tSOC := ipq8072
\tDEVICE_PACKAGES := kmod-mhi-pci-generic kmod-mhi-net kmod-mhi-wwan-ctrl \\
\t\tath11k-firmware-ipq8074 kmod-ath11k-ahb ckb01-wifi
endef
TARGET_DEVICES += oppo_ckb01
"""


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    if DRY:
        print("  [dry-run] would write", p)
        return
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def step_dts():
    if not os.path.exists(DTS_SRC):
        raise SystemExit("missing canonical dts: " + DTS_SRC)
    if DRY:
        print("  [dry-run] would install", DTS_DST)
        return
    shutil.copyfile(DTS_SRC, DTS_DST)
    print("  dts: installed ipq8072-ckb01.dts")


def step_device():
    s = read(IPQ807X_MK)
    if "Device/oppo_ckb01" in s:
        print("  device: already present")
        return
    write(IPQ807X_MK, s.rstrip("\n") + "\n" + DEVICE_BLOCK)
    print("  device: added oppo_ckb01")


def step_caldata():
    s = read(CALDATA)
    if "oppo,ckb01" in s:
        print("  caldata: already patched")
        return
    anchor = "\tarcadyan,aw1000|\\\n"
    if anchor not in s:
        raise SystemExit("caldata: anchor not found")
    new = ("\toppo,ckb01)\n"
           "\t\t# vendor read_caldata_to_fs.sh (ap-hk* branch): ART+0x1000, 128 KiB\n"
           "\t\tcaldata_extract \"0:ART\" 0x1000 0x20000\n"
           "\t\t;;\n") + anchor
    write(CALDATA, s.replace(anchor, new, 1))
    print("  caldata: oppo,ckb01 -> 0:ART 0x1000 0x20000")


def step_package():
    if os.path.exists(os.path.join(PKG_DIR, "Makefile")):
        print("  ckb01-wifi: already present")
        return
    if DRY:
        print("  [dry-run] would create", PKG_DIR)
        return
    os.makedirs(os.path.join(PKG_DIR, "files"), exist_ok=True)
    shutil.copyfile(PKG_MK, os.path.join(PKG_DIR, "Makefile"))
    shutil.copyfile(BOARD, os.path.join(PKG_DIR, "files", "board-2.bin"))
    print("  ckb01-wifi: created")


KCONFIG_TAIL = """
# qca skb_recycler patch (0981-1) adds these; pin them so kconfig does not
# stop on a new prompt during syncconfig.
# CONFIG_SKB_RECYCLER is not set
# CONFIG_ALLOC_SKB_PAGE_FRAG_DISABLE is not set

# ...and its header uses skb->active_extensions, which only exists when the
# hidden SKB_EXTENSIONS bool is enabled.  That symbol has no prompt, so it
# cannot be set directly; select it through BRIDGE_NETFILTER, which is a
# normal option for a bridge/router and also what bridged firewalling needs.
CONFIG_BRIDGE_NETFILTER=y
"""


def step_kconfig():
    p = os.path.join(TREE, "target/linux/qualcommax/config-6.6")
    s = read(p)
    if "CONFIG_BRIDGE_NETFILTER=y" in s and "ALLOC_SKB_PAGE_FRAG_DISABLE" in s:
        print("  config-6.6: already pinned")
        return
    write(p, s.rstrip("\n") + "\n" + KCONFIG_TAIL)
    print("  config-6.6: pinned SKB_RECYCLER / ALLOC_SKB_PAGE_FRAG_DISABLE / BRIDGE_NETFILTER")


def main():
    if not os.path.isdir(TREE):
        raise SystemExit("no tree at " + TREE)
    print("porting CKB01 to", TREE, "(dry-run)" if DRY else "")
    step_dts()
    step_device()
    step_caldata()
    step_package()
    step_kconfig()
    print("done")


if __name__ == "__main__":
    main()
